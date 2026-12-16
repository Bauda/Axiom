"""Reproduce signature migration comparison and independently check all outputs."""

import argparse
import csv
import itertools
import json
import random
import re
import statistics
import tempfile
from collections import Counter
from dataclasses import dataclass, replace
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


@dataclass(frozen=True)
class Study:
    label: str
    cases: tuple
    methods: dict
    seed: int
    resampling: int
    digest: str
    work: tuple = WORK


INITIAL = Study("046", CASES, STRATEGIES, 460511, 460513, ADMISSION)


def windows():
    from .window_cases import CASES as fresh
    from .window_controls import METHODS

    return Study(
        "051",
        fresh,
        METHODS,
        510607,
        510611,
        "d65969c6aca8e86f4edea8e84a4dcb65925a2de13d2f040de9ee7b5b56b4788b",
        (*WORK, "probe_queries", "probe_unknown", "restarted"),
    )


def shortcuts():
    from .shortcuts import METHODS

    return replace(windows(), methods=METHODS, seed=520701, resampling=520709)


def probes():
    from .probe_admission import ADMISSION as frozen
    from .probe_cases import CASES as new
    from .shortcuts import METHODS

    return Study("055", new, METHODS, 550809, 550811, frozen, windows().work)


def confirm(study):
    """Run the 055 choice on an older inventory without sampling or changing admissions."""
    selected = probes()
    return replace(
        study,
        methods={"direct": selected.methods["direct"]},
        seed=selected.seed,
        work=selected.work,
    )


def prior():
    """Recheck the 051 quality leader on all earlier tasks with the original identity."""
    study = windows()
    return Study(
        "046",
        CASES,
        {"fallback": study.methods["fallback"]},
        study.seed,
        study.resampling,
        ADMISSION,
        study.work,
    )


def preflight(study=INITIAL):
    keys = [
        [
            c.name,
            layout,
            resolve(c.document(layout)).snapshot,
            resolve(c.reference(layout)).snapshot,
        ]
        for c, layout in itertools.product(study.cases, LAYOUTS)
    ]
    if digest(study.label + "-admission", keys) != study.digest:
        raise ValueError("case changed")


def schedule(study=INITIAL):
    jobs = list(itertools.product(study.cases, LAYOUTS, study.methods))
    random.Random(study.seed).shuffle(jobs)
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


def attempt(c, layout, method, study=INITIAL):
    doc = c.document(layout)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "migration.axm"
        job = study.methods[method](doc, OLD, API, NEW, "defaults/" + method, TIMEOUT)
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
        **{k: stats.get(k, 0) for k in study.work},
    )


def validate(rows, study=INITIAL):
    for (c, layout, m), r in zip(schedule(study), rows, strict=True):
        if (r["case"], r["layout"], r["method"]) != (c.name, layout, m):
            raise ValueError("altered schedule")
        if (
            r["before"] != resolve(c.document(layout)).snapshot
            or not 0 < r["ms"] < 120000
            or any(type(r[k]) is not int or r[k] < 0 for k in (*study.work, "queries"))
            or r["examined"] > 24576
            or r["proposals"] > 48
            or r["examples"] > 24
            or r["probes"] > 256
            or (m in ("fit", "quantified", "mined") and r["probes"])
            or r.get("restarted", 0) > int(m in ("fallback", "early", "default", "direct"))
            or r.get("probe_queries", 0)
            > {"adjacent": 4, "missing": 1, "default": 4, "direct": 4}.get(m, 0)
            or r.get("probe_queries", 0) > r["queries"]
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


def collect(path, study=INITIAL):
    with path.open("x", encoding="ascii", newline="\n") as f:
        rows = []
        for i, (c, layout, m) in enumerate(schedule(study), 1):
            rows.append(attempt(c, layout, m, study))
            if i % 10 == 0:
                print(i, flush=True)
        json.dump(rows, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    validate(rows, study)


def versions(runs, study=INITIAL):
    for rows in runs:
        validate(rows, study)
    for c, layout in itertools.product(study.cases, LAYOUTS):
        yield c, layout, OLD, c.document(layout)
        candidates = {
            r["after"]: r["adapters"]
            for rows in runs
            for r in rows
            if r["case"] == c.name and r["layout"] == layout and r["after"]
        }
        for snapshot in sorted(candidates):
            yield c, layout, NEW, reviewed(c, layout, candidates[snapshot])


def evidence(runs, execute, study=INITIAL):
    cache = {}
    for c, layout, prefix, doc in versions(runs, study):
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


def native(runs, path, study=INITIAL):
    with path.open("x", encoding="ascii", newline="") as stream:
        writer = None
        for i, r in enumerate(evidence(runs, True, study), 1):
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=r, lineterminator="\n")
                writer.writeheader()
            writer.writerow(r)
            if i % 15 == 0:
                stream.flush()
                print(i, r["case"], flush=True)


def summary(rows, study=INITIAL):
    times = [r["ms"] for r in rows]
    return dict(
        completed=sum(r["status"] == "proved" for r in rows),
        reasons=Counter(r["code"] or "proved" for r in rows),
        failures=[r["case"] + "/" + r["layout"] for r in rows if r["status"] != "proved"],
        seconds=round(sum(times) / 1000, 3),
        median_ms=statistics.median(times),
        p95_ms=percentile(times, 0.95),
        **{k: sum(r[k] for r in rows) for k in ("queries", *study.work)},
    )


def pair(rows, a, b, study=INITIAL):
    data = {(r["case"], r["layout"], r["method"]): r for r in rows}
    pairs = []
    lost = []
    gained = []
    for c in study.cases:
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
        return 100 * d / (len(study.cases) * len(LAYOUTS)), t / u, p / q if q else float("inf")

    rng = random.Random(study.resampling)
    samples = zip(*(evaluate(rng.choices(pairs, k=len(pairs))) for _ in range(10000)), strict=True)
    intervals = {
        label: [round(v, 5) for v in (point, percentile(dist, 0.025), percentile(dist, 0.975))]
        for label, point, dist in zip(
            ("points", "time", "proposals"), evaluate(pairs), samples, strict=True
        )
    }
    return dict(**intervals, lost=lost, gained=gained)


def report(runs, records, study=INITIAL):
    if list(evidence(runs, False, study)) != records:
        raise ValueError("execution record mismatch")
    result = dict(
        native=len(records),
        snapshots=len({r["snapshot"] for r in records}),
        inputs=sum(int(r["inputs"]) for r in records),
        status_changes=sum(a["status"] != b["status"] for a, b in zip(*runs, strict=True)),
        changed=sum(a["after"] != b["after"] for a, b in zip(*runs, strict=True)),
        results=[
            {m: summary([r for r in rows if r["method"] == m], study) for m in study.methods}
            for rows in runs
        ],
        paired=[
            {
                a + "/" + b: pair(rows, a, b, study)
                for b, a in itertools.combinations(study.methods, 2)
            }
            for rows in runs
        ],
    )
    if study.label == "055":
        from .probe_results import findings

        result.update(findings(runs, result, study))
    elif set(study.methods) == {"early", "direct", "default", "fallback"}:
        from .shortcuts import decision

        result["without_archive"] = [
            {
                m: summary([r for r in rows if r["method"] == m and r["case"] != "archive"], study)
                for m in study.methods
            }
            for rows in runs
        ]
        result["follow_up"] = decision(result["results"])
    return result


def compare_settings(case, layout, recorded, actual):
    """Diagnose a different snapshot. A changed identity always remains visible."""
    from axiom.modules import execute

    old, new = (resolve(reviewed(case, layout, value["adapters"])) for value in (recorded, actual))
    if old.snapshot != recorded["after"] or new.snapshot != actual["snapshot"]:
        raise ValueError("unreproducible change")
    if set(old.order) != set(new.order):
        raise ValueError("changed bindings")
    for item in (old, new):
        if Engine().verify(item)["status"] != "proved":
            raise ValueError("unverified change")
    relation = Relation(old, new, 12000, "callers")
    for name in old.order:
        if relation.run(name, name)["status"] != "proved":
            raise ValueError("different results")
    checks = 0
    for name, tests in case.tables(NEW).items():
        for xs, y in tests:
            v = execute(new, xs, name)
            if type(v) is not type(y) or v != y:
                raise ValueError("oracle mismatch")
            checks += 1
    return dict(
        case=case.name, layout=layout, recorded=old.snapshot, actual=new.snapshot, checks=checks
    )


def replay(path, study=INITIAL, *, diagnose=False):
    """Check the shipped path against the selected trial, including failures."""
    rows = json.loads(path.read_bytes())
    validate(rows, study)
    after = []
    differences = []
    current = study.label == "055" or set(study.methods) == {"direct"}
    selected = "direct" if current else "boundary" if study is INITIAL else "fallback"
    for (case, layout, method), row in zip(schedule(study), rows, strict=True):
        if method != selected:
            continue
        if current:
            outcome = retire(case.document(layout), OLD, API, NEW, defaults=True)
            if outcome.get("strategy") != "defaults/direct":
                raise ValueError("unexpected strategy")
        else:
            # Keep dev31 and dev32 strategies available for historical replays.
            job = study.methods[method](
                case.document(layout), OLD, API, NEW, "defaults/" + method, TIMEOUT
            )
            outcome = publish(job, None)
        if (row["status"], row["code"]) != (outcome["status"], outcome.get("code", "")):
            raise ValueError(f"{case.name}/{layout} outcome changed")
        if row["after"] != outcome.get("snapshot"):
            if not diagnose or row["status"] != "proved":
                raise ValueError(f"{case.name}/{layout} identity changed")
            differences.append(compare_settings(case, layout, row, outcome))
        after.append(outcome.get("snapshot"))
    return dict(
        **(dict(identical=not differences, differences=differences) if diagnose else {}),
        replayed=len(after),
        completed=sum(k is not None for k in after),
        digest=digest(study.label + "-replay", after),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--study",
        choices=("046", "051", "051-prior", "052", "055", "055-046", "055-051"),
        default="046",
    )
    parser.add_argument("op", choices=("collect", "native", "report", "replay", "diagnose"))
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    study = {
        "046": INITIAL,
        "051": windows(),
        "051-prior": prior(),
        "052": shortcuts(),
        "055": probes(),
        "055-046": confirm(INITIAL),
        "055-051": confirm(windows()),
    }[args.study]
    preflight(study)
    if args.op in ("replay", "diagnose"):
        if len(args.paths) != 1:
            parser.error("supply one capture")
        print(json.dumps(replay(args.paths[0], study, diagnose=args.op == "diagnose")))
        return
    if args.op == "collect":
        if len(args.paths) != 1:
            parser.error("supply one new output path")
        collect(args.paths[0], study)
        return
    if len(args.paths) != 3:
        parser.error("supply two search files and a native table")
    runs = [json.loads(p.read_bytes()) for p in args.paths[:2]]
    if args.op == "native":
        native(runs, args.paths[-1], study)
        return
    with args.paths[-1].open(encoding="ascii", newline="") as f:
        print(json.dumps(report(runs, list(csv.DictReader(f)), study), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
