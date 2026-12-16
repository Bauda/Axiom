"""Replay all questions, compare legal inputs and require complete native evidence."""

import argparse
import csv
import json
import random
import statistics
from collections import Counter
from pathlib import Path

from axiom.call_expr import read
from axiom.components import render
from axiom.compose import Search, amended
from axiom.core import digest
from axiom.modules import execute, resolve
from axiom.wiring import connect
from eval.analysis import percentile

from .assembly import check_native, scope
from .assembly_cases import CASES
from .assembly_partial import PARTIAL
from .wiring import METHODS, MODES, SIZES, jobs, public

CASES_BY_ID = {c.name: c for c in CASES + PARTIAL}


def validate(t, n, method, row):
    signature = (row["case"], row["mode"], row["labels"], row["method"])
    task = [t["module"], {"examples": t["examples"][:n]}, t["target"]]
    if signature != (t["case"], t["mode"], n, method) or row["task"] != digest(
        "examples-task", task
    ):
        raise ValueError("changed task")
    if row["status"] not in ("unknown", "suggested") or not 0 <= row["ms"] < 120000:
        raise ValueError("attempt")
    if (
        (row["status"] == "suggested") != bool(row["options"])
        or len(row["options"]) > 6
        or bool(row["options"]) != bool(row["decision"])
        or min(row["examined"], row["queries"]) < 0
    ):
        raise ValueError("outcome")


def rebuild(t, examples, option, native):
    doc, name, expr = t["module"], t["target"], option["expression"]
    if native:
        checked = connect(doc, name, expr, {"examples": examples})
        if checked["status"] != "proved" or checked["snapshot"] != option["snapshot"]:
            raise ValueError("new proof failed")
        replacement = checked["replacement"]
    else:
        task = Search(doc, name, 6000, "hybrid")
        replacement = render(task.goal, read(expr, task.goal, task.module, task.excluded))
    if not scope(doc["bindings"][name], replacement, "hybrid"):
        raise ValueError("scope")
    m = resolve(amended(doc, name, replacement))
    if m.snapshot != option["snapshot"]:
        raise ValueError("snapshot")
    return m


def grade(case, mode, m, native):
    expected = case.table()
    outputs = [(xs, execute(m, xs)) for xs, _ in expected]
    mismatches = sum(
        type(y) is not type(z) or y != z for (_, y), (_, z) in zip(expected, outputs, strict=True)
    )
    actual = check_native(m, outputs) if native else digest("component-table", outputs)
    return dict(
        case=case.name,
        mode=mode,
        snapshot=m.snapshot,
        inputs=len(outputs),
        mistakes=mismatches,
        oracle=digest("component-table", expected),
        outputs=actual,
    )


def follow(node, choices, labelled, depth=0):
    if len(choices) == 1:
        if node != {"choice": choices[0][0]}:
            raise ValueError("incorrect leaf")
        return [depth]
    xs = tuple(node["args"])
    if xs in labelled:
        raise ValueError("question already answered")
    parts = {}
    for i, program in choices:
        y = execute(program, xs)
        parts.setdefault((type(y), y), []).append((i, program))
    if len(parts) < 2 or len(parts) != len(node["branches"]):
        raise ValueError("unnecessary or incomplete question")
    depths = []
    for edge in node["branches"]:
        y = edge["result"]
        depths.extend(follow(edge["then"], parts.pop((type(y), y)), labelled | {xs}, depth + 1))
    return depths


def audit(rows, native):
    results, programs, scores = {}, {}, []
    for (t, n, method), row in zip(jobs(public()), rows, strict=True):
        validate(t, n, method, row)
        examples = t["examples"][:n]
        path, scores_here = [], []
        for i, option in enumerate(row["options"], 1):
            if option["choice"] != i:
                raise ValueError("rank")
            key = t["case"], t["mode"], option["expression"]
            if key not in programs:
                m = rebuild(t, examples, option, native)
                if m.snapshot not in results:
                    results[m.snapshot] = grade(CASES_BY_ID[t["case"]], t["mode"], m, native)
                    if native and len(results) % 25 == 0:
                        print(len(results), flush=True)
                programs[key] = m
            m = programs[key]
            if m.snapshot != option["snapshot"]:
                raise ValueError("changed expression")
            for args, y in examples:
                if execute(m, tuple(args), t["target"]) != y:
                    raise ValueError("example")
            path.append((i, m))
            scores_here.append(results[m.snapshot]["mistakes"] == 0)
        depths = []
        if path:
            d = row["decision"]
            depths = follow(d["tree"], path, {tuple(x) for x, _ in examples})
            if (
                len(depths) != len(path)
                or sum(depths) != d["sum_depth"]
                or max(depths) != d["max_depth"]
            ):
                raise ValueError("decision tree")
        scores.append(
            dict(
                **row,
                first=int(any(scores_here[:1])),
                coverage=int(any(scores_here)),
                depths=depths,
            )
        )
    return list(results.values()), scores


def compare(rows, treatment, control, key):
    groups = []
    for case in CASES_BY_ID:
        chosen = [r for r in rows if r["case"] == case]
        a, b = [sum(r[key] for r in chosen if r["method"] == m) for m in (treatment, control)]
        groups.append(a - b)
    rng = random.Random(340427)
    totals = [sum(rng.choices(groups, k=len(groups))) for _ in range(10000)]
    return [
        round(100 * x / (len(groups) * 6), 3)
        for x in (sum(groups), percentile(totals, 0.025), percentile(totals, 0.975))
    ]


def counts(rows):
    return dict(
        n=len(rows), first=sum(r["first"] for r in rows), coverage=sum(r["coverage"] for r in rows)
    )


def perfect_answers(rows, grades):
    """Diagnostic only. A complete answer path can still leave an incorrect program."""
    correct = {g["snapshot"] for g in grades if not g["mistakes"]}
    counts = Counter()
    for r in rows:
        if not r["decision"]:
            counts["absent"] += 1
            continue
        node = r["decision"]["tree"]
        while "choice" not in node:
            counts["questions"] += 1
            y = CASES_BY_ID[r["case"]].oracle(*node["args"])
            if y is None:
                raise ValueError("outside admitted domain")
            branch = [b for b in node["branches"] if b["result"] == y]
            if not branch:
                counts["absent"] += 1
                break
            node = branch[0]["then"]
        else:
            passed = r["options"][node["choice"] - 1]["snapshot"] in correct
            if int(passed) != r["coverage"]:
                raise ValueError("missed correct option")
            counts["correct" if passed else "wrong"] += 1
    return counts


def summary(rows, grades):
    out = {}
    for method in METHODS:
        selected = [r for r in rows if r["method"] == method]
        times = [r["ms"] for r in selected]
        depths = [d for r in selected for d in r["depths"]]
        ambiguous = [r for r in selected if len(r["depths"]) > 1]
        out[method] = dict(
            **counts(selected),
            oracle_diagnostic=perfect_answers(selected, grades),
            by_labels={n: counts([r for r in selected if r["labels"] == n]) for n in SIZES},
            by_catalog={m: counts([r for r in selected if r["mode"] == m]) for m in MODES},
            menu_sizes=Counter(len(r["options"]) for r in selected),
            stop=Counter(r["stop"] or r["reason"] for r in selected),
            choices=len(depths),
            total_depth=sum(depths),
            max_depth=max(depths, default=0),
            ambiguous=len(ambiguous),
            ambiguous_mean=round(
                statistics.mean(statistics.mean(r["depths"]) for r in ambiguous), 3
            )
            if ambiguous
            else None,
            total_ms=round(sum(times), 3),
            median_ms=round(statistics.median(times), 3),
            p95_ms=round(percentile(times, 0.95), 3),
            queries=sum(r["queries"] for r in selected),
            examined=sum(r["examined"] for r in selected),
        )
    for a, b in (("mixed", "labels"), ("mixed", "seeds"), ("seeds", "labels")):
        out[a + "-" + b] = {key: compare(rows, a, b, key) for key in ("first", "coverage")}
    out["native"] = dict(
        modules=len(grades),
        inputs=sum(g["inputs"] for g in grades),
        fully_correct=sum(g["mistakes"] == 0 for g in grades),
    )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("menus", type=Path)
    parser.add_argument("grades", type=Path)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    if args.collect and args.grades.exists():
        raise ValueError("use a new path")
    grades, scores = audit(json.loads(args.menus.read_bytes()), args.collect)
    if args.collect:
        with args.grades.open("x", encoding="ascii", newline="") as stream:
            out = csv.DictWriter(stream, fieldnames=list(grades[0]), lineterminator="\n")
            out.writeheader()
            out.writerows(grades)
    with args.grades.open(encoding="ascii", newline="") as stream:
        if list(csv.DictReader(stream)) != [{k: str(v) for k, v in g.items()} for g in grades]:
            raise ValueError("insufficient or changed native evidence")
    print(json.dumps(summary(scores, grades), indent=2))


if __name__ == "__main__":
    main()
