"""Replay and native validation for module composition. These are developer fixtures."""

import argparse
import csv
import json
import random
import statistics
import tempfile
from collections import Counter
from pathlib import Path

from axiom.compose import STRATEGIES, amended, compose
from axiom.core import digest
from axiom.modular import Engine
from axiom.module_native import build_module
from axiom.modules import execute, resolve
from axiom.parse import parse
from axiom.synthesis import solve
from eval.analysis import percentile
from eval.sandbox import execute as isolated

from .assembly_cases import CASES, CONDITIONS, TARGET

METHODS = (*STRATEGIES, "scalar")


def schedule():
    jobs = [(c, mode, m) for c in CASES for mode in CONDITIONS for m in STRATEGIES]
    jobs.extend((c, "plain", "scalar") for c in CASES)
    random.Random(320403).shuffle(jobs)
    return jobs


def attempt(c, mode, method):
    doc = c.draft(mode)
    if method == "scalar":
        result = solve(parse(doc["bindings"][TARGET]), timeout_ms=6000)
        candidate = result.get("source")
    else:
        result = compose(doc, TARGET, strategy=method)
        candidate = result.get("replacement")
    if result["status"] == "inconsistent":
        raise RuntimeError((c.name, mode, method, result))
    return dict(
        case=c.name,
        mode=mode,
        method=method,
        status=result["status"],
        reason=result.get("code", ""),
        resource=result.get("resource", ""),
        ms=result["ms"],
        queries=result["solver_calls"],
        work=result.get("search", {}),
        candidate=candidate,
    )


def collect(path):
    if path.exists():
        raise ValueError("use a new path")
    records = []
    for i, job in enumerate(schedule(), 1):
        records.append(attempt(*job))
        if i % 12 == 0:
            print(i, flush=True)
    with path.open("x", encoding="ascii", newline="\n") as f:
        json.dump(records, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")


def validate(rows):
    for (c, mode, method), row in zip(schedule(), rows, strict=True):
        if (row["case"], row["mode"], row["method"]) != (c.name, mode, method):
            raise ValueError("changed schedule")
        if row["status"] not in ("proved", "refuted", "unsupported", "unknown"):
            raise ValueError("invalid result")
        if (
            (row["status"] == "proved") != (row["candidate"] is not None)
            or not 0 <= row["ms"] < 120000
            or row["queries"] < 0
        ):
            raise ValueError("malformed evidence")


def wire(args):
    return (" ".join(str(x).lower() for x in args) + "\n").encode()


def check_native(module, table):
    raw = bytearray()
    expected = bytearray()
    for xs, y in table:
        answer = execute(module, xs)
        if type(y) is not type(answer) or y != answer:
            raise RuntimeError("interpreter disagrees")
        raw.extend(wire(xs))
        expected.extend(wire((y,)))
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        build_module(module, path)
        run = isolated(path, "native", bytes(raw), argv=("--batch",))
        if run.status != "ok" or run.stdout != expected:
            raise RuntimeError("native disagrees")
    return digest("component-table", table)


def scope(goal, candidate, method):
    d = parse(goal)
    if method == "scalar":
        return isinstance(candidate, str) and parse(candidate).interface == d.interface
    if (
        set(candidate) != {"signature", "let", "body"}
        or parse(candidate["signature"] + " body ?") != d
    ):
        return False
    names = set(d.names)
    if len(candidate["let"]) > 5:
        return False
    for local, fn, *args in candidate["let"]:
        if not fn.startswith(("lib.", "alt.", "aux.")) or not set(args) <= names:
            return False
        names.add(local)
    return candidate["body"] in names


def successful(rows):
    for (c, mode, method), row in zip(schedule(), rows, strict=True):
        candidate = row["candidate"]
        if candidate is None:
            continue
        base = c.draft(mode)
        if not scope(base["bindings"][TARGET], candidate, method):
            raise ValueError("outside requested implementation")
        program = resolve(amended(base, TARGET, candidate))
        yield c, program


def native(rows, path):
    if path.exists():
        raise ValueError("use a fresh path")
    seen = set()
    results = []
    for c, m in successful(rows):
        if m.snapshot not in seen:
            seen.add(m.snapshot)
            table = c.table()
            results.append(
                dict(
                    case=c.name,
                    snapshot=m.snapshot,
                    inputs=len(table),
                    outputs=check_native(m, table),
                )
            )
    for c in CASES:
        doc = c.draft("plain")
        bad = parse(doc["bindings"][TARGET]).put("false" if c.ret == "bool" else "0")
        program = resolve(amended(doc, TARGET, bad.source()))
        proof = Engine().verify(program)
        if proof["status"] != "refuted" or proof["binding"] != TARGET:
            raise RuntimeError("mutation survived")
    with path.open("x", encoding="ascii", newline="") as f:
        out = csv.DictWriter(f, fieldnames=results[0], lineterminator="\n")
        out.writeheader()
        out.writerows(results)
    print("mutations rejected", len(CASES))


def compare(rows, a, b):
    pairs = []
    for c in CASES:

        def count(method, name=c.name):
            return sum(
                r["case"] == name and r["method"] == method and r["status"] == "proved"
                for r in rows
            )

        pairs.append((count(a) - count(b)) * 25)
    rng = random.Random(320411)
    samples = [statistics.mean(rng.choices(pairs, k=len(pairs))) for _ in range(10000)]
    return [
        round(x, 3)
        for x in (statistics.mean(pairs), percentile(samples, 0.025), percentile(samples, 0.975))
    ]


def summary(rows, path=None):
    validate(rows)
    results = {}
    for method in METHODS:
        selected = [r for r in rows if r["method"] == method]
        passed = [r for r in selected if r["status"] == "proved"]
        times = [r["ms"] for r in selected]
        fields = (
            "examined",
            "abstract",
            "concrete",
            "retained",
            "proposals",
            "merged",
            "evaluations",
        )
        results[method] = dict(
            passed=len(passed),
            attempted=len(selected),
            by_mode=dict(Counter(r["mode"] for r in passed)),
            failures=dict(Counter(r["reason"] for r in selected if r["reason"])),
            median=round(statistics.median(times), 3),
            p95=round(percentile(times, 0.95), 3),
            total_ms=round(sum(times), 3),
            queries=sum(r["queries"] for r in selected),
            **{k: sum(r["work"].get(k, 0) for r in selected) for k in fields},
        )
    results["adaptive_minus"] = {
        m: compare(rows, "adaptive", m) for m in STRATEGIES if m != "adaptive"
    }
    if path:
        with path.open(encoding="ascii") as f:
            grades = list(csv.DictReader(f))
        unique = {m.snapshot: c for c, m in successful(rows)}
        if [r["snapshot"] for r in grades] != list(unique):
            raise ValueError("native coverage")
        for r, c in zip(grades, unique.values(), strict=True):
            table = c.table()
            if (
                r["case"] != c.name
                or len(table) != int(r["inputs"])
                or digest("component-table", table) != r["outputs"]
            ):
                raise ValueError("native table")
        results["native"] = dict(modules=len(unique), cases=sum(int(r["inputs"]) for r in grades))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("collect", "native", "report"))
    parser.add_argument("data", type=Path)
    parser.add_argument("grades", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "collect":
        collect(args.data)
    rows = json.loads(args.data.read_bytes())
    validate(rows)
    if args.action == "native":
        if not args.grades:
            parser.error("provide a fresh file for grades")
        native(rows, args.grades)
    print(json.dumps(summary(rows, args.grades), indent=2))


if __name__ == "__main__":
    main()
