"""Bounded product proof experiment with separate correctness and timing checks."""

import argparse
import csv
import itertools
import json
import math
import random
import statistics
import tempfile
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

from axiom import verify as engine
from axiom.core import Fault, digest
from axiom.evaluate import run
from axiom.native import build
from axiom.verify import verify
from eval.analysis import percentile
from eval.sandbox import execute as isolated

from .assembly import wire
from .product_cases import CASES
from .product_follow import FRESH

METHODS = ("direct", "named", "ranges")
TIMEOUT = 500


@dataclass(frozen=True)
class Matrix:
    cases: tuple
    methods: tuple
    seed: int


ORIGINAL = Matrix(CASES, METHODS, 470503)
FOLLOW = Matrix(FRESH, ("named", "combined", "corners"), 480503)
REPLAY = Matrix(CASES, ("corners",), 480503)
STUDIES = {"047": ORIGINAL, "048": FOLLOW, "replay": REPLAY}


def schedule(matrix):
    jobs = list(itertools.product(matrix.cases, matrix.methods))
    random.Random(matrix.seed).shuffle(jobs)
    return jobs


def attempt(c, m):
    d = c.definition()
    with ExitStack() as stack:
        if m not in METHODS and m not in FOLLOW.methods:
            raise ValueError("method")
        if m in ("direct", "named"):
            stack.enter_context(patch.object(engine, "product_guard", lambda *a: None))
        if m in ("direct", "ranges"):
            stack.enter_context(patch.object(engine, "named_product", lambda goal: goal.condition))
        if m in ("ranges", "combined"):
            stack.enter_context(patch.object(engine, "extreme_products", lambda *a: None))
        result = verify(d, TIMEOUT)
    if result["status"] == "refuted":
        values = tuple(result["witness"][n] for n in d.names)
        try:
            run(d, values)
        except Fault as e:
            if not e.at.startswith("body") or e.code != "overflow" or not result.get("replayed"):
                raise
        else:
            raise ValueError("unreplayed overflow")
    return dict(
        case=c.name,
        group=c.group,
        method=m,
        definition=d.identity,
        expected="proved" if c.limits() else "refuted",
        status=result["status"],
        reason=result.get("code", ""),
        calls=result["solver_calls"],
        ms=result["ms"],
        witness=json.dumps(result.get("witness"), sort_keys=True, separators=(",", ":")),
        ranges=sum(g.get("method") == "product_bounds" for g in result["obligations"]),
        extremes=sum(bool(g.get("checked_extremes")) for g in result["obligations"]),
        found=sum(g.get("method") == "product_extreme" for g in result["obligations"]),
    )


def validate(matrix, rows):
    for (c, m), r in zip(schedule(matrix), rows, strict=True):
        d = c.definition()
        if (
            r["case"] != c.name
            or r["group"] != c.group
            or r["method"] != m
            or r["definition"] != d.identity
            or r["expected"] != ("proved" if c.limits() else "refuted")
            or int(r["calls"]) < 1
            or not 0 <= int(r.get("found", 0)) <= int(r.get("extremes", 0)) <= int(m == "corners")
            or (int(r.get("found", 0)) and r["status"] != "refuted")
            or (m == "corners" and not {"found", "extremes"} <= r.keys())
            or not 0 <= float(r["ms"]) < math.inf
            or int(r["ranges"]) not in (0, 1)
            or (
                int(r["ranges"])
                and (m not in ("ranges", "combined", "corners") or r["status"] != "proved")
            )
        ):
            raise ValueError("altered row")
        if r["status"] == "unknown":
            if r["reason"] not in ("timeout", "solver_unknown"):
                raise ValueError("unknown reason")
        elif r["status"] != r["expected"]:
            raise ValueError(("wrong decision", r))
        w = json.loads(r["witness"])
        if r["status"] == "refuted":
            args = tuple(w[k] for k in d.names)
            if set(w) != set(d.names) or r["reason"] != "overflow":
                raise ValueError("invalid witness")
            try:
                run(d, args)
            except Fault as e:
                if not e.at.startswith("body") or e.code != "overflow":
                    raise
            else:
                raise ValueError("bad witness")
        elif w is not None:
            raise ValueError("extraneous witness")


def native(matrix, check):
    for c in matrix.cases:
        if not c.limits():
            continue
        d = c.definition()
        inputs = bytearray()
        outputs = bytearray()
        n = 0
        for xs in c.tests():
            expected = c.oracle(*xs)
            inputs.extend(wire(xs))
            outputs.extend(wire((expected,)))
            if check and run(d, xs) != expected:
                raise ValueError("interpreter disagreement")
            n += 1
        if check:
            with tempfile.TemporaryDirectory() as work:
                for mode in ("guarded", "simplify"):
                    filename = Path(work) / mode
                    build(d, filename, 3, policy=mode)
                    data = isolated(filename, "native", bytes(inputs), argv=("--batch",))
                    if data.status != "ok" or data.stdout != outputs:
                        raise ValueError(("wrong code", c.name, mode))
        yield dict(
            case=c.name,
            definition=d.identity,
            rows=str(n),
            checked="interpreter guarded simplify",
            table=digest("product-batch", [inputs.decode(), outputs.decode()]),
        )


def summaries(matrix, rows):
    result = {}
    for m in matrix.methods:
        data = [r for r in rows if r["method"] == m]
        times = [float(r["ms"]) for r in data]
        result[m] = dict(
            correct=sum(r["status"] == r["expected"] for r in data),
            outcomes=Counter(r["status"] for r in data),
            timeouts=[r["case"] for r in data if r["reason"] == "timeout"],
            calls=sum(int(r["calls"]) for r in data),
            seconds=round(sum(times) / 1000, 3),
            median_ms=statistics.median(times),
            p95_ms=percentile(times, 0.95),
            guarded=sum(int(r["ranges"]) for r in data),
            extremes=sum(int(r.get("extremes", 0)) for r in data),
            found=sum(int(r.get("found", 0)) for r in data),
        )
    return result


def compare(matrix, rows, a, b):
    data = {(r["case"], r["method"]): r for r in rows}
    groups = {}
    lost = []
    for c in matrix.cases:
        x, y = data[c.name, a], data[c.name, b]
        v = groups.setdefault(c.group, [0, 0.0, 0.0])
        diff = int(x["status"] == x["expected"]) - int(y["status"] == y["expected"])
        if diff < 0:
            lost.append(c.name)
        v[0] += diff
        v[1] += float(x["ms"])
        v[2] += float(y["ms"])
    units = list(groups.values())

    def evaluate(parts):
        d, u, v = (sum(item) for item in zip(*parts, strict=True))
        return 100 * d / len(matrix.cases), u / v

    rng = random.Random(matrix.seed + 6)
    samples = list(
        zip(*(evaluate(rng.choices(units, k=len(units))) for _ in range(10000)), strict=True)
    )

    def interval(x, values):
        return [round(q, 4) for q in (x, percentile(values, 0.025), percentile(values, 0.975))]

    points, ratio = evaluate(units)
    return dict(
        points=interval(points, samples[0]), time_ratio=interval(ratio, samples[1]), lost=lost
    )


def load(path):
    with path.open(encoding="ascii", newline="") as stream:
        return list(csv.DictReader(stream))


def report(matrix, paths):
    *runs, executions = map(load, paths)
    if executions != list(native(matrix, False)):
        raise ValueError("different validation data")
    result = dict(
        inputs=sum(int(r["rows"]) for r in executions), programs=len(executions), hosts=[]
    )
    for rows in runs:
        validate(matrix, rows)
        result["hosts"].append(
            dict(
                results=summaries(matrix, rows),
                comparisons={
                    a + "/" + b: compare(matrix, rows, a, b)
                    for b, a in itertools.combinations(matrix.methods, 2)
                },
            )
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=STUDIES, default="047")
    cmd = parser.add_subparsers(dest="action", required=True)
    for name in ("collect", "native"):
        cmd.add_parser(name).add_argument("out", type=Path)
    cmd.add_parser("report").add_argument("paths", type=Path, nargs=3)
    args = parser.parse_args()
    matrix = STUDIES[args.study]
    if args.action == "report":
        print(json.dumps(report(matrix, args.paths), indent=2))
        return
    if args.out.exists():
        raise ValueError("new path required")
    if args.action == "collect":
        rows = [attempt(c, m) for c, m in schedule(matrix)]
        validate(matrix, rows)
        print(json.dumps(summaries(matrix, rows)))
    else:
        rows = list(native(matrix, True))
        print(len(rows), sum(int(r["rows"]) for r in rows))
    with args.out.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
