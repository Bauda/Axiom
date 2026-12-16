"""Evaluate five fixed strategies for complete, behavior-preserving API migrations."""

import argparse
import copy
import csv
import itertools
import json
import random
import statistics
import tempfile
from collections import Counter
from pathlib import Path

from axiom.core import digest
from axiom.modular import Engine
from axiom.module_relation import Relation
from axiom.modules import resolve
from axiom.retire import METHODS, TIMEOUT, retire
from eval.analysis import percentile

from .assembly import check_native
from .retire_cases import CASES, DESTINATION, ENTRY, LAYOUTS, LEGACY, LIBRARY

WORK = (
    "examined",
    "merged",
    "retained",
    "evaluations",
    "proposals",
    "examples",
    "rounds",
    "concrete",
    "differences",
    "abstract",
)


def schedule():
    jobs = list(itertools.product(CASES, LAYOUTS, METHODS))
    random.Random(430429).shuffle(jobs)
    return jobs


def reviewed(c, layout, replacements):
    """Reconstruct independently of the compiler's namespace traversal and output writer."""
    expected = copy.deepcopy(c.document(layout))
    items = expected["bindings"]
    if set(replacements) != {"compat." + f.name for f in (c.first, c.second)}:
        raise ValueError("wrong number of adapters")
    for e in (c.first, c.second):
        source = items.pop("retired." + e.name)
        replacement = replacements["compat." + e.name]
        old = source if isinstance(source, str) else source["signature"]
        if set(replacement) != {"signature", "let", "body"} or (
            replacement["signature"].split() != old.split(" body ")[0].split()
        ):
            raise ValueError("signature change")
        available = {x.split(":")[0]: 0 for x in c.params.split()}
        used = set()
        for local, target, *args in replacement["let"]:
            if (
                not target.startswith("current.")
                or target not in items
                or len(args) > 3
                or not set(args) <= available.keys()
                or local in available
            ):
                raise ValueError("adapter outside scope")
            available[local] = 1 + sum(available[x] for x in args)
            used.update(args)
        body = replacement["body"]
        outputs = {k for k, v in available.items() if v and k not in used}
        if outputs != {body} or not 1 <= available[body] <= 5:
            raise ValueError("missing or excessive call")
    if c.helper:
        del items["retired.private.impl"]
    for key in ("screen.preview", "history.export"):
        for call in items[key]["let"]:
            if not call[1].startswith("retired."):
                raise ValueError("unexpected client")
            call[1] = "compat." + call[1].split(".")[1]
    items.update(replacements)
    return expected


def attempt(c, layout, method):
    doc = c.document(layout)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "out.axm"
        r = retire(doc, LEGACY, LIBRARY, DESTINATION, path, method=method)
        if r["status"] == "inconsistent":
            raise RuntimeError((c.name, layout, method, r))
        success = r["status"] == "proved"
        if (
            path.exists() != success
            or bool(r.get("saved")) != success
            or (not success and "adapters" in r)
        ):
            raise RuntimeError("partial migration")
        if success:
            data = json.loads(path.read_bytes())
            if (
                data != reviewed(c, layout, r["adapters"])
                or resolve(data).snapshot != r["snapshot"]
                or r["verified"] != len(data["bindings"])
            ):
                raise RuntimeError("publication mismatch")
        if doc != c.document(layout):
            raise RuntimeError("input changed")
    return dict(
        case=c.name,
        layout=layout,
        method=method,
        status=r["status"],
        code=r.get("code", ""),
        resource=r.get("resource", ""),
        before=r["before"],
        after=r.get("snapshot"),
        adapters=r.get("adapters"),
        answers=len(r["search"]),
        ms=r["ms"],
        queries=r["solver_calls"],
        **{k: sum(s.get(k, 0) for s in r["search"].values()) for k in WORK},
    )


def collect(path):
    if path.exists():
        raise ValueError("use a new path")
    results = []
    for j, (c, layout, m) in enumerate(schedule(), 1):
        results.append(attempt(c, layout, m))
        if j % 10 == 0:
            print(j, flush=True)
    with path.open("x", encoding="ascii", newline="\n") as f:
        json.dump(results, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")


def validate(rows):
    if len(rows) != 200:
        raise ValueError("incomplete study")
    for (c, layout, m), r in zip(schedule(), rows, strict=True):
        if (r["case"], r["layout"], r["method"]) != (c.name, layout, m):
            raise ValueError("wrong schedule")
        if r["before"] != resolve(c.document(layout)).snapshot:
            raise ValueError("original snapshot mismatch")
        if not (
            0 < r["ms"] < 120000
            and 0 <= r["answers"] <= 2
            and all(type(r[k]) is int and r[k] >= 0 for k in ("queries", *WORK))
        ):
            raise ValueError("bad counters")
        if any(
            r[k] > bound * r["answers"]
            for k, bound in (
                ("examined", 24576),
                ("evaluations", 65536),
                ("proposals", 48),
                ("examples", 24),
            )
        ):
            raise ValueError("excessive work")
        if r["status"] == "proved":
            if r["code"] or r["ms"] >= TIMEOUT or r["answers"] != 2 or r["queries"] <= 0:
                raise ValueError("invalid proof record")
            if r["after"] != resolve(reviewed(c, layout, r["adapters"])).snapshot:
                raise ValueError("candidate snapshot mismatch")
        elif (
            r["status"] not in ("unknown", "refuted", "unsupported")
            or not r["code"]
            or r["after"] is not None
            or r["adapters"] is not None
        ):
            raise ValueError("invalid failure")


def versions(runs):
    # The union covers every distinct original and published graph on both hosts.
    for rows in runs:
        validate(rows)
    for c, layout in itertools.product(CASES, LAYOUTS):
        yield c, layout, LEGACY, c.document(layout)
        candidates = {}
        for rows in runs:
            for r in rows:
                if r["case"] == c.name and r["layout"] == layout and r["after"]:
                    candidates[r["after"]] = r["adapters"]
        for snapshot in sorted(candidates):
            yield c, layout, DESTINATION, reviewed(c, layout, candidates[snapshot])


def evidence(runs, execute):
    cache = {}
    for c, layout, package, doc in versions(runs):
        graph = resolve(doc)
        if execute:
            if Engine().verify(graph)["status"] != "proved":
                raise ValueError("verification not reproduced")
            if package == LEGACY:
                before = graph
            else:
                relation = Relation(before, graph, 12000, "callers")
                for name in graph.order:
                    old = name.replace("compat.", "retired.")
                    if relation.run(old, name)["status"] != "proved":
                        raise ValueError("equivalence not reproduced")
        if execute or c.name not in cache:
            tests = c.tables(package)
            cache[c.name] = [(len(t), digest("component-table", t)) for t in tests.values()]
        names = [
            package + "." + c.first.name,
            package + "." + c.second.name,
            ENTRY,
            "history.export",
        ]
        for name, (n, expected) in zip(names, cache[c.name], strict=True):
            if execute:
                selected = resolve({**doc, "entry": name})
                if check_native(selected, tests[name]) != expected:
                    raise RuntimeError((c.name, layout, package, name))
            yield dict(
                case=c.name,
                layout=layout,
                package=package,
                snapshot=graph.snapshot,
                entry=name,
                inputs=str(n),
                match=expected,
            )


def native(runs, path):
    if path.exists():
        raise ValueError("use a new path")
    results = []
    for i, r in enumerate(evidence(runs, True), 1):
        results.append(r)
        if i % 16 == 0:
            print(i, r["case"], flush=True)
    with path.open("x", encoding="ascii", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


def summary(rows):
    elapsed = [r["ms"] for r in rows]
    return {
        "completed": sum(r["status"] == "proved" for r in rows),
        "reasons": Counter(r["code"] or "proved" for r in rows),
        "seconds": round(sum(elapsed) / 1000, 3),
        "median_ms": round(statistics.median(elapsed), 3),
        "p95_ms": round(percentile(elapsed, 0.95), 3),
        **{k: sum(r[k] for r in rows) for k in ("queries", *WORK)},
    }


def pairs(rows, a, b):
    success = {(r["case"], r["layout"], r["method"]): int(r["status"] == "proved") for r in rows}
    diffs = [sum(success[c.name, k, a] - success[c.name, k, b] for k in LAYOUTS) for c in CASES]
    rng = random.Random(430441)
    points = 100 / (len(CASES) * len(LAYOUTS))
    samples = [sum(rng.choices(diffs, k=len(diffs))) * points for _ in range(10000)]
    return [sum(diffs) * points, percentile(samples, 0.025), percentile(samples, 0.975)]


def report(runs, executions):
    if list(evidence(runs, False)) != executions:
        raise ValueError("execution record mismatch")
    results = [
        {m: summary([r for r in rows if r["method"] == m]) for m in METHODS} for rows in runs
    ]

    def order(m):
        return (
            -min(r[m]["completed"] for r in results),
            sum(r[m]["examined"] for r in results),
            sum(r[m]["queries"] for r in results),
        )

    selected = min(METHODS, key=order)
    return dict(
        native=len(executions),
        snapshots=len({r["snapshot"] for r in executions}),
        inputs=sum(int(r["inputs"]) for r in executions),
        different=sum(
            (a["status"], a["after"]) != (b["status"], b["after"])
            for a, b in zip(*runs, strict=True)
        ),
        selected=selected,
        results=results,
        paired=[{m: pairs(rows, selected, m) for m in METHODS if m != selected} for rows in runs],
    )


def replay(rows):
    validate(rows)
    completed = []
    for (c, layout, method), expected in zip(schedule(), rows, strict=True):
        if method != "adaptive":
            continue
        result = attempt(c, layout, method)
        if result["after"] is None or result["after"] != expected["after"]:
            raise ValueError(f"{c.name}/{layout} did not reproduce")
        completed.append(result["after"])
    return dict(reproduced=len(completed), snapshots=digest("043-replay", completed))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("op", choices=("collect", "native", "report", "replay"))
    cli.add_argument("paths", type=Path, nargs="+")
    options = cli.parse_args()
    if options.op == "collect":
        if len(options.paths) != 1:
            cli.error("one output path required")
        collect(options.paths[0])
    elif options.op == "replay":
        if len(options.paths) != 1:
            cli.error("one search run required")
        print(json.dumps(replay(json.loads(options.paths[0].read_bytes()))))
    else:
        if len(options.paths) != 3:
            cli.error("two search runs and one execution table required")
        runs = [json.loads(p.read_bytes()) for p in options.paths[:2]]
        out = options.paths[-1]
        if options.op == "native":
            native(runs, out)
        else:
            with out.open(encoding="ascii", newline="") as stream:
                print(json.dumps(report(runs, list(csv.DictReader(stream))), indent=2))
