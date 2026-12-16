"""Reproduce the 061 comparisons from count tables, with no model or compiler setup."""

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from bench.relative import read
from eval.analysis import percentile
from eval.comparison import paired

from .grade import history
from .prepare import SETS, requests
from .study import BUDGET_NS, EXPECTED_TOKENS, METHODS

INTS = (
    "options",
    "position",
    "passed",
    "cases",
    "eligible",
    "input",
    "scored",
    "prep_ns",
    "score_ns",
    "wall_ns",
)


def validate(rows, known):
    for r in rows:
        mask = known[r["study"], r["task"]]["answers"]
        pos = r["position"]
        first = r["method"] == "first"
        if (
            min(r[k] for k in INTS) < 0
            or not r["prep_ns"]
            or not r["cases"]
            or r["eligible"] != int(r["prep_ns"] + r["wall_ns"] <= BUDGET_NS)
            or r["eligible"] != int(pos > 0)
            or pos > len(mask)
            or len(mask) != r["options"]
            or r["passed"] != int(pos > 0 and mask[pos - 1] == "1")
            or r["score_ns"] > r["wall_ns"]
            or (
                first
                and (
                    pos != r["eligible"]
                    or any(r[k] for k in ("input", "scored", "score_ns", "wall_ns"))
                )
            )
            or (not first and not min(r["input"], r["scored"], r["score_ns"]))
        ):
            raise ValueError("invalid outcome or charge")
    lookup = {(r["study"], r["task"], r["method"]): r for r in rows}
    keys = [(s, t["name"], t["app"], m) for s, t in requests() for m in METHODS]
    if [(r["study"], r["task"], r["app"], r["method"]) for r in rows] != keys:
        raise ValueError("incomplete or duplicated views")
    for s, t in known:
        ordered = [lookup[s, t, m] for m in METHODS]
        if (
            len({r["cases"] for r in ordered}) != 1
            or not ordered[0]["prep_ns"] < ordered[1]["prep_ns"] < ordered[2]["prep_ns"]
        ):
            raise ValueError("preparation differs")
        for a, b in ((1, 3), (2, 4)):
            if any(ordered[a][k] != ordered[b][k] for k in INTS if k not in ("position", "passed")):
                raise ValueError("paired views must have identical charges")
    for field in ("input", "scored"):
        if (
            sum(r[field] for r in rows if r["method"] in ("guard", "impact"))
            != EXPECTED_TOKENS[field]
        ):
            raise ValueError("unexpected token total")


def row_cost(r):
    return r["passed"], r["input"] + r["scored"], (r["prep_ns"] + r["wall_ns"]) / 1e9


def summary(rows):
    n = len(rows)
    ok, units, seconds = zip(*(row_cost(r) for r in rows), strict=True)
    total = sum(ok)

    def timer(field):
        return round(sum(r[field] for r in rows) / 1e9, 6)

    return dict(
        passed=total,
        attempts=n,
        failed_budget=n - sum(r["eligible"] for r in rows),
        input=sum(r["input"] for r in rows),
        scored=sum(r["scored"] for r in rows),
        generated=0,
        prep=timer("prep_ns"),
        score=timer("score_ns"),
        wall=timer("wall_ns"),
        total_s=round(sum(seconds), 6),
        median_s=round(statistics.median(seconds), 6),
        p95_s=round(percentile(seconds, 0.95), 6),
        seconds_per_pass=round(sum(seconds) / total, 6) if total else None,
        tokens_per_pass=round(sum(units) / total, 3) if total else None,
        positions=dict(sorted(Counter(r["position"] for r in rows).items())),
        by_set={s: sum(r["passed"] for r in rows if r["study"] == s) for s in SETS},
    )


def compare(rows, a, b):
    apps = defaultdict(list)
    for r in rows:
        apps[r["study"], r["app"], r["method"]].append(row_cost(r))
    groups = {s: [] for s in SETS}
    for s, app, m in apps:
        if m != a:
            continue

        def means(v, s=s, app=app):
            items = apps[s, app, v]
            if len(items) != 4:
                raise ValueError("need four tasks per application")
            return tuple(map(statistics.mean, zip(*items, strict=True)))

        groups[s].append((means(a), means(b)))
    if any(len(g) != 10 for g in groups.values()):
        raise ValueError("need ten applications per study")
    result = paired(groups, seed=610417)
    # paired() counts applications by net direction. Report the task discordances too.
    x, y = ([r["passed"] for r in rows if r["method"] == m] for m in (a, b))
    return dict(
        points=result["points"],
        tokens=result["tokens_per_pass_ratio"],
        seconds=result["seconds_per_pass_ratio"],
        gains=sum(i > j for i, j in zip(x, y, strict=True)),
        losses=sum(i < j for i, j in zip(x, y, strict=True)),
        apps_up=result["a_only"],
        apps_down=result["b_only"],
    )


def report(path):
    rows = read(path)
    for r in rows:
        for k in INTS:
            r[k] = int(r[k])
    validate(rows, history())
    results = {m: summary([r for r in rows if r["method"] == m]) for m in METHODS}
    comparisons = {m + " vs first": compare(rows, m, "first") for m in METHODS[1:]}
    for a, b in (
        ("impact_prior", "guard_prior"),
        ("impact", "guard"),
        ("impact_prior", "impact"),
        ("guard_prior", "guard"),
    ):
        comparisons[f"{a} vs {b}"] = compare(rows, a, b)
    a, b = results["impact_prior"], results["first"]
    gate = (
        a["passed"] >= b["passed"] + 6
        and comparisons["impact_prior vs first"]["points"][1] > 0
        and all(a["by_set"][s] >= b["by_set"][s] for s in SETS)
        and statistics.median(row_cost(r)[2] for r in rows if r["method"] == "impact_prior") < 5
    )
    return dict(gate=gate, methods=results, paired=comparisons)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("counts", type=Path)
    print(json.dumps(report(p.parse_args().counts), indent=2))
