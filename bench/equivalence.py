"""Comparison of bounded expansion with paired caller reasoning over verified modules."""

import argparse
import csv
import itertools
import json
import math
import random
import statistics
import time
from collections import Counter
from pathlib import Path

from axiom.core import digest
from axiom.modular import Engine
from axiom.module_relation import CALLS, NODES, TIMEOUT, _checked
from axiom.modules import execute
from eval.analysis import percentile

from .equiv_cases import CASES, DEPTHS, MODES, graph, oracle

METHODS = ("inline", "callers")
WORK = ("expanded", "nodes", "hits", "identical", "congruence", "queries", "replays", "lifted")


def tasks():
    work = list(itertools.product(CASES, MODES, DEPTHS))
    random.Random(420407).shuffle(work)
    return work


def prepare(c, kind, depth):
    pair = [graph(c, kind, depth, r) for r in (False, True)]
    labels = [oracle(c, kind, depth, r) for r in (False, True)]
    if (labels[0] != labels[1]) != (kind == "changed"):
        raise ValueError("inconsistent expectations")
    return pair, labels


def evidence(c, kind, depth, pair, labels):
    return dict(
        case=c.label,
        kind=kind,
        depth=depth,
        before=pair[0].snapshot,
        after=pair[1].snapshot,
        tables=digest("checked-module-change", labels),
    )


def check_witness(r, pair, labels):
    field = pair[0].units[pair[0].entry].signature.names[0]
    index = r["witness"][field]
    if not (
        type(index) is int and 0 <= index <= 11 and r["code"] == "behavior_change" and r["replayed"]
    ):
        raise ValueError("invalid witness")
    for module, truth, side in zip(pair, labels, ("before", "after"), strict=True):
        expected = truth[index][1]
        actual = execute(module, (index,))
        if type(actual) is not type(expected) or actual != expected or actual != r[side]:
            raise ValueError("witness mismatch")
    if r["before"] == r["after"]:
        raise ValueError("equal behavior")
    return index


def collect(native):
    if native:
        from .assembly import check_native
    for i, (c, kind, depth) in enumerate(tasks()):
        pair, labels = prepare(c, kind, depth)
        base = evidence(c, kind, depth, pair, labels)
        if native:
            for j, (m, table) in enumerate(zip(pair, labels, strict=True)):
                key = check_native(m, table)
                yield dict(**base, side=j, inputs=len(table), match=key)
        else:
            start = time.monotonic()
            proofs = [Engine().verify(m) for m in pair]
            verify_ms = round((time.monotonic() - start) * 1000, 3)
            if any(p["status"] != "proved" for p in proofs):
                raise ValueError(("unverified pair", c.label, kind, depth))
            for method in METHODS[:: 1 if i % 2 == 0 else -1]:
                r = _checked(*pair, method=method, timeout_ms=TIMEOUT)
                witness = check_witness(r, pair, labels) if r["status"] == "refuted" else ""
                yield dict(
                    **base,
                    method=method,
                    verification_ms=verify_ms,
                    verification_queries=sum(p["solver_calls"] for p in proofs),
                    status=r["status"],
                    code=r.get("code", ""),
                    witness=witness,
                    ms=r["ms"],
                    calls=r["solver_calls"],
                    **r["work"],
                )
        print(i + 1, 108, c.label, kind, depth, flush=True)


def save(path, items):
    with path.open("x", encoding="ascii", newline="") as out:
        for i, row in enumerate(items):
            if not i:
                writer = csv.DictWriter(out, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            out.flush()


def read(path):
    with path.open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def validate(rows, native):
    if len(rows) != 216 or len(native) != 216:
        raise ValueError("incomplete study")
    for i, (c, kind, depth) in enumerate(tasks()):
        pair, labels = prepare(c, kind, depth)
        fixed = evidence(c, kind, depth, pair, labels)
        independent = native[2 * i : 2 * i + 2]
        tested = rows[2 * i : 2 * i + 2]
        for r in independent + tested:
            if any(r[k] != str(v) for k, v in fixed.items()):
                raise ValueError("case mismatch")
        for j, r in enumerate(independent):
            if (
                int(r["side"]) != j
                or int(r["inputs"]) != 12
                or r["match"] != digest("component-table", labels[j])
            ):
                raise ValueError("invalid native results")
        if any(tested[0][k] != tested[1][k] for k in ("verification_ms", "verification_queries")):
            raise ValueError("different source verification")
        for method, r in zip(METHODS[:: 1 if i % 2 == 0 else -1], tested, strict=True):
            if (
                r["method"] != method
                or not 0 <= float(r["ms"]) < math.inf
                or not 0 < float(r["verification_ms"]) < math.inf
                or min(int(r[k]) for k in (*WORK, "calls", "verification_queries")) < 0
                or int(r["expanded"]) > CALLS
                or int(r["nodes"]) > NODES
            ):
                raise ValueError("invalid measurement")
            if (
                r["status"] == "unknown"
                and r["code"] in ("timeout", "solver_unknown", "limit")
                and not r["witness"]
            ):
                continue
            if kind == "changed":
                x = int(r["witness"])
                if (
                    r["status"] != "refuted"
                    or r["code"] != "behavior_change"
                    or not 0 <= x < 12
                    or labels[0][x][1] == labels[1][x][1]
                ):
                    raise ValueError("missed change or incorrect witness")
            elif r["status"] != "proved" or r["code"] or r["witness"]:
                raise ValueError("incorrectly reported difference")


def resolved(r):
    return int(r["status"] in ("proved", "refuted"))


def summary(rows):
    times = [float(r["ms"]) for r in rows]
    return dict(
        n=len(rows),
        decided=sum(map(resolved, rows)),
        outcomes=Counter(r["code"] or "proved" for r in rows),
        seconds=round(sum(times) / 1000, 3),
        median=round(statistics.median(times), 2),
        p95=round(percentile(times, 0.95), 2),
        **{k: sum(int(r[k]) for r in rows) for k in (*WORK, "calls")},
    )


def report(rows, native):
    validate(rows, native)
    data = {(r["case"], r["kind"], int(r["depth"]), r["method"]): r for r in rows}
    pairs = [
        [
            resolved(data[c.label, k, d, "callers"]) - resolved(data[c.label, k, d, "inline"])
            for k, d in itertools.product(MODES, DEPTHS)
        ]
        for c in CASES
    ]
    diffs = [sum(x) * 100 / len(x) for x in pairs]
    rng = random.Random(420419)
    resamples = [statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(10000)]
    return dict(
        native=sum(int(r["inputs"]) for r in native),
        programs=len(native),
        gains=sum(x.count(1) for x in pairs),
        losses=sum(x.count(-1) for x in pairs),
        points=[
            round(x, 3)
            for x in (
                statistics.mean(diffs),
                percentile(resamples, 0.025),
                percentile(resamples, 0.975),
            )
        ],
        verification_s=round(sum(float(r["verification_ms"]) for r in rows[::2]) / 1000, 3),
        verification_queries=sum(int(r["verification_queries"]) for r in rows[::2]),
        methods={
            m: {
                str(d): summary(
                    [r for r in rows if r["method"] == m and (d == "all" or int(r["depth"]) == d)]
                )
                for d in ("all", *DEPTHS)
            }
            for m in METHODS
        },
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("op", choices=("compare", "native", "report"))
    cli.add_argument("path", type=Path)
    cli.add_argument("executions", type=Path, nargs="?")
    args = cli.parse_args()
    if args.op == "report":
        if args.executions is None:
            cli.error("include the native results")
        print(json.dumps(report(read(args.path), read(args.executions)), indent=2))
    else:
        if args.executions is not None:
            cli.error("one output path expected")
        save(args.path, collect(args.op == "native"))
