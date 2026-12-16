"""Stratified project estimates. Keep retries, failures and common draws paired."""

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from ..analysis import percentile
from ..comparison import paired
from ..rewire.dialogue import DEADLINE, TURNS
from ..rewire.report import observation, seconds
from .export import REJECT, export, load
from .study import ARMS, SOURCE

METHODS = (*ARMS, *SOURCE)
TIMES = (
    "active_ms",
    "grade_ms",
    "model_ms",
    "prep_ms",
    "tool_ms",
    "measured_solver_ms",
    "rank_ms",
    "transfer_ms",
)


def summary(rows):
    passed = [r for r in rows if r["outcome"] == "pass"]
    n = len(passed)
    times = [seconds(r) for r in rows]
    metrics = (
        "input",
        "output",
        "visible",
        "cached",
        "calls",
        "edits",
        "reasoning",
        "truncations",
        "rejections",
        "prompt_bytes",
        "answer_bytes",
        "diagnostic_bytes",
        "solver_queries",
        "transferred",
        "public_pass",
        "inputs",
        "missed",
        "regressed",
        "trials",
        *("fail_" + s for s in REJECT),
    )
    return dict(
        passed=n,
        n=len(rows),
        outcomes=Counter(r["outcome"] for r in rows),
        **{k: sum(r[k] or 0 for r in rows) for k in metrics},
        by_family=Counter(r["family"] for r in passed),
        by_seed=Counter(r["seed"] for r in passed),
        tasks=len({r["task"] for r in passed}),
        uncovered_passes=sum(not r["covered"] for r in passed),
        wrong_with_regression=sum(bool(r["regressed"]) for r in rows),
        rank_ties=sum(r["ties"] > 1 for r in rows),
        selected=sum(bool(r["selected"]) for r in rows),
        accepted_by_call=[sum(r["calls"] <= i for r in passed) for i in range(TURNS + 1)],
        accepted_by_time={s: sum(seconds(r) <= s for r in passed) for s in (2, 5, 10, 20, 45, 90)},
        totals_seconds={k: round(sum(r[k] for r in rows) / 1000, 4) for k in TIMES},
        median_seconds=round(statistics.median(times), 4),
        p95_seconds=round(percentile(times, 0.95), 4),
        median_success=round(statistics.median(map(seconds, passed)), 4) if n else None,
        tokens_per_pass=round(sum(r["input"] + r["output"] for r in rows) / n, 3) if n else None,
        seconds_per_pass=round(sum(times) / n, 4) if n else None,
        charged_mean=round((sum(map(seconds, passed)) + DEADLINE * (len(rows) - n)) / len(rows), 4),
    )


def contrasts(rows, *, repeats=10000):
    groups = defaultdict(list)
    projects = {}
    for r in rows:
        groups[r["app"], r["arm"]].append(observation(r))
        projects[r["app"]] = r["family"]
    means = {
        k: tuple(statistics.mean(v) for v in zip(*records, strict=True))
        for k, records in groups.items()
    }
    out = {}
    for arm in METHODS:
        if arm == "guided":
            continue
        pools = defaultdict(list)
        for app, f in sorted(projects.items()):
            pools[f].append((means[app, "guided"], means[app, arm]))
        out[arm] = paired(pools, repeats=repeats, seed=560921)
    return out


def decision(pairs):
    p = pairs["rust"]
    lead, lower, _ = p["points"]
    tokens = p["tokens_per_pass_ratio"][0]
    elapsed = p["seconds_per_pass_ratio"][0]
    primary = (
        lead >= 5
        and lower > 0
        and tokens is not None
        and tokens <= 1
        and elapsed is not None
        and elapsed <= 1
    )
    return dict(
        advance=primary,
        implementation=primary and all(pairs[k]["points"][1] > 0 for k in ("dynamic", "python")),
    )


def transitions(rows):
    out = {}
    table = {(r["task"], r["arm"], r["seed"]): r for r in rows}
    for arm in METHODS:
        if arm == "guided":
            continue
        pairs = [
            (a, table[a["task"], arm, 0 if arm == "first" else a["seed"]])
            for a in rows
            if a["arm"] == "guided"
        ]
        out[arm] = dict(
            gained=sum(a["outcome"] == "pass" and b["outcome"] != "pass" for a, b in pairs),
            lost=sum(a["outcome"] != "pass" and b["outcome"] == "pass" for a, b in pairs),
            shared=sum(a["outcome"] == b["outcome"] == "pass" for a, b in pairs),
            identical=sum(
                bool(a["selected"]) and a["candidate"] == b["candidate"] for a, b in pairs
            ),
        )
    return out


def compare(path, *, repeats=10000):
    rows = load(path)
    views = {k: [r for r in rows if r["arm"] == k] for k in METHODS}
    live = [r for r in rows if r["physically_sampled"]]
    result = contrasts(rows, repeats=repeats)
    capacity = {}
    for arm in ("guided", "dynamic"):
        unique = {r["task"]: r for r in views[arm]}
        capacity[arm] = {
            k: sum(r[k] for r in unique.values()) for k in ("options", "covered", "first_correct")
        }
    return dict(
        attempts=len(live),
        decisions=len(rows) - len(live),
        physical={
            k: sum(r[k] for r in live) for k in ("calls", "input", "output", "visible", "cached")
        },
        arms={k: summary(v) for k, v in views.items()},
        capacity=capacity,
        versus=result,
        transition=transitions(rows),
        decision=decision(result),
        money=None,
        wall_kwh=None,
        labor=None,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data", type=Path)
    cli.add_argument("--trial", type=Path)
    args = cli.parse_args()
    sessions = export(args.trial, args.data) if args.trial else None
    print(json.dumps({**compare(args.data), "sessions": sessions}, indent=2, allow_nan=False))
