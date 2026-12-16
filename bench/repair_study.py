"""Re-evaluate suggestion coverage on the public policy set. No model or hidden tasks."""

import argparse
import csv
import json
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.flow import parse_flow
from axiom.policy_examples import suggestions
from eval.policies.materials import PUBLIC, encode
from eval.policies.meter import meter

STRATEGIES = ("plain", "current", "shape", "narrow", "paths", "ground")


def tasks():
    return json.loads(PUBLIC.read_bytes())


def suggest(case, strategy):
    if strategy not in (*STRATEGIES, "words", "relations"):
        raise ValueError("unrecognized search")
    flow = parse_flow(case["program"])
    examples = encode(case["examples"])
    start = time.monotonic()
    with meter() as info:
        report = suggestions(
            flow,
            examples,
            variant="current" if strategy == "plain" else strategy,
            specialize=strategy != "plain",
        )
    elapsed = round((time.monotonic() - start) * 1000, 3)
    level = report["search"]["stopped"]
    if level in ("timeout", "solver_unknown"):
        raise ValueError((case["name"], strategy, level))
    return dict(
        task=case["name"],
        method=strategy,
        ms=elapsed,
        **info,
        stop=level,
        count=report["search"].get("examined", 0),
        truncated=report["search"].get("truncated", 0),
        choices=[{k: c[k] for k in ("rule", "when", "id")} for c in report["choices"]],
    )


def collect(path, strategies):
    if path.exists():
        raise FileExistsError(path)
    cases = tasks()
    rows = []
    for j, c in enumerate(cases):
        for i in range(len(strategies)):
            method = strategies[(i + j) % len(strategies)]
            rows.append(suggest(c, method))
        print(j + 1, len(cases), flush=True)
    data = dict(version=VERSION, tasks=digest("repair-tasks", cases), methods=strategies, rows=rows)
    with path.open("xb") as f:
        f.write(encode(dict(data, key=digest("repair-choices", data))) + b"\n")


def validate(data):
    cases = tasks()
    key = data.pop("key")
    if (
        digest("repair-choices", data) != key
        or data["version"] != VERSION
        or data["tasks"] != digest("repair-tasks", cases)
    ):
        raise ValueError("source changed")
    methods = data["methods"]
    if not methods or len(set(methods)) != len(methods) or not set(methods) <= set(STRATEGIES):
        raise ValueError("methods")
    lookup = {}
    expected = {(c["name"], m) for c in cases for m in methods}
    for r in data["rows"]:
        pair = (r["task"], r["method"])
        options = r["choices"]
        if (
            pair not in expected
            or len(options) > 6
            or len({o["id"] for o in options}) != len(options)
        ):
            raise ValueError("repeated or invalid menu")
        lookup[pair] = r
        expected.remove(pair)
    if expected:
        raise ValueError("incomplete menus")
    return key, methods, lookup


def grades(data):
    # The generation process never imports the admission oracle or target changes.
    from axiom.flow_cli import edit
    from axiom.guard_search import fits
    from axiom.policy_examples import read_examples
    from eval.policies.engine import tested
    from eval.policies.grading import prepare
    from eval.policies.prompts import ASSISTANCE, CASES
    from eval.policies.study import ADMISSION

    key, methods, lookup = validate(data)
    with ADMISSION.open() as f:
        approved = {r["task"]: r for r in csv.DictReader(f)}
    for j, t in enumerate(CASES):
        flow, raw, target, old = prepare(t, approved[t.name])
        _, history = read_examples(flow, encode(t.public["examples"]))
        cache = {}
        for m in methods:
            r = lookup[t.name, m]
            options = r["choices"]
            if m == "current":
                prior = ASSISTANCE[t.name]["report"]["choices"]
                if [o["id"] for o in options] != [o["id"] for o in prior]:
                    raise ValueError(("020 changed", t.name))
            hits = []
            regressions = []
            missed = []
            for pos, choice in enumerate(options, 1):
                candidate = edit(flow, choice["rule"], "when", choice["when"])
                if candidate.identity != choice["id"] or not fits(candidate, history):
                    raise ValueError("replay")
                # Identical typed candidates on the same task share a native grade only.
                # Generation work and solver costs are always charged to each condition.
                if candidate.identity not in cache:
                    grade = tested(candidate, "axiom", raw, target, previous=old)
                    if grade["outcome"] not in ("pass", "wrong") or "regressions" not in grade:
                        raise ValueError((t.name, m, pos, grade["outcome"]))
                    cache[candidate.identity] = grade
                grade = cache[candidate.identity]
                if grade["outcome"] == "pass":
                    hits.append(pos)
                regressions.append(grade["regressions"])
                missed.append(grade["missed"])
            yield dict(
                seal=key,
                app=t.public["app"],
                task=t.name,
                method=m,
                options=len(options),
                first=hits[0] if hits else 0,
                correct=len(hits),
                regressed=regressions[0] if regressions else "",
                missed=missed[0] if missed else "",
                **{k: r[k] for k in ("ms", "solver_ms", "queries", "stop", "count", "truncated")},
            )
        print(j + 1, len(CASES), flush=True)


def score(source, output):
    if output.exists():
        raise FileExistsError(output)
    rows = list(grades(json.loads(source.read_bytes())))
    with output.open("x", encoding="ascii", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(rows, reference="current"):
    from eval.comparison import paired

    required = {t["name"]: t["app"] for t in tasks()}
    view = defaultdict(dict)
    if not rows or len({r["seal"] for r in rows}) != 1 or len(bytes.fromhex(rows[0]["seal"])) != 32:
        raise ValueError("missing seal")
    for r in rows:
        t, m = r["task"], r["method"]
        n, first, hits = (int(r[k]) for k in ("options", "first", "correct"))
        if (
            m not in STRATEGIES
            or t in view[m]
            or r["app"] != required.get(t)
            or not 0 <= first <= n <= 6
            or not 0 <= hits <= n
            or bool(hits) != bool(first)
            or hits > 1
        ):
            raise ValueError("invalid ranking")
        if n and ((int(r["regressed"]) + int(r["missed"]) == 0) != (first == 1)):
            raise ValueError("first option grade")
        view[m][t] = r
    result = {}
    for m, table in view.items():
        if set(table) != set(required):
            raise ValueError("incomplete grades")
        group = list(table.values())
        item = dict(
            tasks=len(group),
            options=sum(int(r["options"]) for r in group),
            available=sum(int(r["options"]) > 0 for r in group),
            first=sum(int(r["first"]) == 1 for r in group),
            capacity=sum(int(r["first"]) > 0 for r in group),
            queries=sum(int(r["queries"]) for r in group),
            solver_s=sum(float(r["solver_ms"]) for r in group) / 1000,
            total_s=sum(float(r["ms"]) for r in group) / 1000,
            median_ms=statistics.median(float(r["ms"]) for r in group),
            p95_ms=sorted(float(r["ms"]) for r in group)[37],
            regressions=sum(int(r["regressed"] or 0) for r in group),
            missed=sum(int(r["missed"] or 0) for r in group),
            stops=dict(Counter(r["stop"] for r in group)),
        )
        if reference in view and m != reference:
            for metric, indicator in (("first", lambda x: x == 1), ("capacity", lambda x: x > 0)):
                effects = defaultdict(list)
                for t, r in table.items():
                    a = indicator(int(r["first"]))
                    b = indicator(int(view[reference][t]["first"]))
                    effects[r["app"]].append(a - b)
                pairs = [((statistics.mean(d), 0, 0), (0, 0, 0)) for d in effects.values()]
                item[metric + "_effects"] = dict(
                    reference=reference,
                    points=paired({"all": pairs})["points"],
                    gains=sum(d == 1 for e in effects.values() for d in e),
                    losses=sum(d == -1 for e in effects.values() for d in e),
                )
        result[m] = item
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    p = sub.add_parser("propose")
    p.add_argument("menus", type=Path)
    p.add_argument("--methods", nargs="+", choices=STRATEGIES, default=STRATEGIES)
    p = sub.add_parser("grade")
    p.add_argument("menus", type=Path)
    p.add_argument("csv", type=Path)
    p = sub.add_parser("report")
    p.add_argument("csv", type=Path)
    p.add_argument("--reference", choices=STRATEGIES, default="current")
    args = parser.parse_args()
    if args.op == "propose":
        if len(set(args.methods)) != len(args.methods):
            parser.error("repeated methods")
        collect(args.menus, args.methods)
        return
    if args.op == "grade":
        score(args.menus, args.csv)
    with args.csv.open(encoding="ascii") as f:
        print(
            json.dumps(
                report(list(csv.DictReader(f)), getattr(args, "reference", "current")), indent=2
            )
        )


if __name__ == "__main__":
    main()
