"""Reproduce the 046 signature migration comparison and independently check all outputs."""

import argparse
import csv
import itertools
import json
import random
import re
import statistics
import tempfile
from collections import Counter
from pathlib import Path

from axiom.core import digest
from axiom.modular import Engine
from axiom.module_relation import Relation
from axiom.modules import resolve
from axiom.retire import TIMEOUT, publish, retire
from eval.analysis import percentile

from .assembly import check_native
from .default_cases import API, CASES, ENTRY, LAYOUTS, NEW, OLD, OTHER
from .default_controls import STRATEGIES

WORK = (
    "proposals",
    "abstract",
    "differences",
    "examples",
    "old_calls",
    "probes",
    "boundaries",
    "shapes",
    "inconclusive",
    "examined",
    "trials",
)
ADMISSION = "2a0c34544b7e84f5d75c02485e04d3f80d4b1af281fb944e0aeeaf2a68d04097"


def preflight():
    keys = [
        [
            c.name,
            layout,
            resolve(c.document(layout)).snapshot,
            resolve(c.reference(layout)).snapshot,
        ]
        for c, layout in itertools.product(CASES, LAYOUTS)
    ]
    if digest("046-admission", keys) != ADMISSION:
        raise ValueError("case changed")


def schedule():
    jobs = list(itertools.product(CASES, LAYOUTS, STRATEGIES))
    random.Random(460511).shuffle(jobs)
    return jobs


def reviewed(c, layout, replacements):
    """Use a separate check on the permitted projection before accepting an output."""
    if set(replacements) != {c.destination}:
        raise ValueError("wrong bindings")
    value = replacements[c.destination]
    if (
        set(value) != {"signature", "let", "body"}
        or value["signature"].split() != c.head(c.name).split()
        or len(value["let"]) != 1
    ):
        raise ValueError("signature or call change")
    result, fn, *args = value["let"][0]
    if (
        result in c.names
        or result != value["body"]
        or fn not in c.library(layout)
        or not 1 <= len(args) - len(c.names) <= 2
        or any(args.count(k) != 1 for k in c.names)
    ):
        raise ValueError("call outside grant")
    for arg in args:
        if arg not in c.names and not re.fullmatch(r"true|false|0|-?[1-9][0-9]*", arg):
            raise ValueError("unexpected literal")
    return dict(
        format=1,
        entry=ENTRY,
        bindings={**c.library(layout), **c.clients(c.destination), **replacements},
    )


def attempt(c, layout, method):
    doc = c.document(layout)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "migration.axm"
        job = STRATEGIES[method](doc, OLD, API, NEW, "defaults/" + method, TIMEOUT)
        result = publish(job, path)
        ok = result["status"] == "proved"
        if result["status"] == "inconsistent" or doc != c.document(layout):
            raise RuntimeError((c.name, layout, method, result))
        if path.exists() != ok or bool(result.get("saved")) != ok or ("adapters" in result) != ok:
            raise RuntimeError("partial migration")
        if ok:
            data = json.loads(path.read_bytes())
            if (
                data != reviewed(c, layout, result["adapters"])
                or resolve(data).snapshot != result["snapshot"]
                or result["verified"] != len(data["bindings"])
            ):
                raise RuntimeError("invalid publication")
    stats = result["search"].get(c.old_name, {})
    return dict(
        case=c.name,
        layout=layout,
        method=method,
        status=result["status"],
        code=result.get("code", ""),
        resource=result.get("resource", ""),
        phase=result.get("phase", ""),
        before=result["before"],
        after=result.get("snapshot"),
        adapters=result.get("adapters"),
        ms=result["ms"],
        queries=result["solver_calls"],
        **{k: stats.get(k, 0) for k in WORK},
    )


def validate(rows):
    for (c, layout, m), r in zip(schedule(), rows, strict=True):
        if (r["case"], r["layout"], r["method"]) != (c.name, layout, m):
            raise ValueError("altered schedule")
        if (
            r["before"] != resolve(c.document(layout)).snapshot
            or not 0 < r["ms"] < 120000
            or any(type(r[k]) is not int or r[k] < 0 for k in (*WORK, "queries"))
            or r["examined"] > 24576
            or r["proposals"] > 48
            or r["examples"] > 24
            or r["probes"] > 256
            or (m not in ("edges", "boundary") and r["probes"])
            or (m not in ("edges", "mined") and r["examined"])
        ):
            raise ValueError("snapshot or work")
        if r["status"] == "proved":
            if (
                r["code"]
                or r["ms"] >= TIMEOUT
                or not r["proposals"]
                or not r["queries"]
                or r["after"] != resolve(reviewed(c, layout, r["adapters"])).snapshot
            ):
                raise ValueError("invalid solution")
        elif (
            r["status"] not in ("refuted", "unknown", "unsupported")
            or not r["code"]
            or r["after"] is not None
            or r["adapters"] is not None
        ):
            raise ValueError("invalid failure")


def collect(path):
    with path.open("x", encoding="ascii", newline="\n") as f:
        rows = []
        for i, (c, layout, m) in enumerate(schedule(), 1):
            rows.append(attempt(c, layout, m))
            if i % 10 == 0:
                print(i, flush=True)
        json.dump(rows, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    validate(rows)


def versions(runs):
    for rows in runs:
        validate(rows)
    for c, layout in itertools.product(CASES, LAYOUTS):
        yield c, layout, OLD, c.document(layout)
        candidates = {
            r["after"]: r["adapters"]
            for rows in runs
            for r in rows
            if r["case"] == c.name and r["layout"] == layout and r["after"]
        }
        for snapshot in sorted(candidates):
            yield c, layout, NEW, reviewed(c, layout, candidates[snapshot])


def evidence(runs, execute):
    cache = {}
    for c, layout, prefix, doc in versions(runs):
        graph = resolve(doc)
        if execute:
            if Engine().verify(graph)["status"] != "proved":
                raise ValueError("proof failed")
            if prefix == OLD:
                original = graph
            else:
                relation = Relation(original, graph, 12000, "callers")
                for name in graph.order:
                    old = c.old_name if name == c.destination else name
                    if relation.run(old, name)["status"] != "proved":
                        raise ValueError("equivalence failed")
        if execute or c.name not in cache:
            tests = c.tables(prefix)
            cache[c.name] = [(len(t), digest("component-table", t)) for t in tests.values()]
        names = [prefix + "." + c.name, ENTRY, OTHER]
        for name, (n, expected) in zip(names, cache[c.name], strict=True):
            if execute and check_native(resolve({**doc, "entry": name}), tests[name]) != expected:
                raise RuntimeError((c.name, layout, name))
            yield dict(
                case=c.name,
                layout=layout,
                package=prefix,
                snapshot=graph.snapshot,
                entry=name,
                inputs=str(n),
                match=expected,
            )


def native(runs, path):
    with path.open("x", encoding="ascii", newline="") as stream:
        writer = None
        for i, r in enumerate(evidence(runs, True), 1):
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=r, lineterminator="\n")
                writer.writeheader()
            writer.writerow(r)
            if i % 15 == 0:
                stream.flush()
                print(i, r["case"], flush=True)


def summary(rows):
    times = [r["ms"] for r in rows]
    return dict(
        completed=sum(r["status"] == "proved" for r in rows),
        reasons=Counter(r["code"] or "proved" for r in rows),
        failures=[r["case"] + "/" + r["layout"] for r in rows if r["status"] != "proved"],
        seconds=round(sum(times) / 1000, 3),
        median_ms=statistics.median(times),
        p95_ms=percentile(times, 0.95),
        **{k: sum(r[k] for r in rows) for k in ("queries", *WORK)},
    )


def pair(rows, a, b):
    data = {(r["case"], r["layout"], r["method"]): r for r in rows}
    pairs = []
    lost = []
    gained = []
    for c in CASES:
        v = [0, 0.0, 0.0, 0, 0]
        for layout in LAYOUTS:
            x, y = data[c.name, layout, a], data[c.name, layout, b]
            difference = int(x["status"] == "proved") - int(y["status"] == "proved")
            if difference:
                (gained if difference > 0 else lost).append(c.name + "/" + layout)
            v[0] += difference
            v[1] += x["ms"]
            v[2] += y["ms"]
            v[3] += x["proposals"]
            v[4] += y["proposals"]
        pairs.append(v)

    def evaluate(units):
        d, t, u, p, q = map(sum, zip(*units, strict=True))
        return 100 * d / (len(CASES) * len(LAYOUTS)), t / u, p / q if q else float("inf")

    rng = random.Random(460513)
    samples = zip(*(evaluate(rng.choices(pairs, k=len(pairs))) for _ in range(10000)), strict=True)
    intervals = {
        label: [round(v, 5) for v in (point, percentile(dist, 0.025), percentile(dist, 0.975))]
        for label, point, dist in zip(
            ("points", "time", "proposals"), evaluate(pairs), samples, strict=True
        )
    }
    return dict(**intervals, lost=lost, gained=gained)


def report(runs, records):
    if list(evidence(runs, False)) != records:
        raise ValueError("execution record mismatch")
    return dict(
        native=len(records),
        snapshots=len({r["snapshot"] for r in records}),
        inputs=sum(int(r["inputs"]) for r in records),
        status_changes=sum(a["status"] != b["status"] for a, b in zip(*runs, strict=True)),
        changed=sum(a["after"] != b["after"] for a, b in zip(*runs, strict=True)),
        results=[
            {m: summary([r for r in rows if r["method"] == m]) for m in STRATEGIES} for rows in runs
        ],
        paired=[
            {a + "/" + b: pair(rows, a, b) for b, a in itertools.combinations(STRATEGIES, 2)}
            for rows in runs
        ],
    )


def replay(path):
    """Check the shipped path against the selected trial, including failures."""
    rows = json.loads(path.read_bytes())
    validate(rows)
    after = []
    for (case, layout, method), row in zip(schedule(), rows, strict=True):
        if method != "boundary":
            continue
        outcome = retire(case.document(layout), OLD, API, NEW, defaults=True)
        if (row["status"], row["code"], row["after"]) != (
            outcome["status"],
            outcome.get("code", ""),
            outcome.get("snapshot"),
        ):
            raise ValueError(f"{case.name}/{layout} changed")
        after.append(row["after"])
    return dict(
        replayed=len(after),
        completed=sum(k is not None for k in after),
        digest=digest("046-replay", after),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("op", choices=("collect", "native", "report", "replay"))
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    preflight()
    if args.op == "replay":
        if len(args.paths) != 1:
            parser.error("supply one capture")
        print(json.dumps(replay(args.paths[0])))
        return
    if args.op == "collect":
        if len(args.paths) != 1:
            parser.error("supply one new output path")
        collect(args.paths[0])
        return
    if len(args.paths) != 3:
        parser.error("supply two search files and a native table")
    runs = [json.loads(p.read_bytes()) for p in args.paths[:2]]
    if args.op == "native":
        native(runs, args.paths[-1])
        return
    with args.paths[-1].open(encoding="ascii", newline="") as f:
        print(json.dumps(report(runs, list(csv.DictReader(f))), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
