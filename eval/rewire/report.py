"""Reduce sealed attempts to public evidence and paired application estimates."""

import argparse
import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from ..analysis import percentile
from ..comparison import paired
from ..ledger import get
from ..session_report import session
from .dialogue import ARMS, ASSISTED, DEADLINE, TURNS
from .grade import read
from .run import sealed
from .study import inventory, schedule

PAIRS = (
    ("questions", "python"),
    ("questions", "menu"),
    ("quick", "questions"),
    ("menu", "python"),
    ("calls", "python"),
    ("menu", "calls"),
    ("questions", "rust"),
    ("quick", "python"),
)


def ms(x):
    return round(x * 1000, 3)


def reduce_one(record, events, grade, menu, capacity):
    job = record["job"]
    edits = [e["result"] for e in events if e["request"]["type"] == "check"]
    calls = [e["result"] for e in events if e["request"]["type"] == "model"]
    decisions = [e for e in events if e["request"].get("kind") == "question"]
    offered = job["arm"] in ASSISTED
    auto = not calls and offered
    correct = {r["choice"] for r in capacity if r["stage"] == "pass"}
    failed = Counter(e["stage"] for e in edits if e["stage"] != "passed")
    usage = [c["usage"] for c in calls]
    stages = {"compile", "runtime", "verify", "example", "format"}
    if set(failed) - stages:
        raise ValueError("unrecognized failure")
    if len(capacity) != len(menu["options"]) or any(
        c["profile"] not in ("reason", "sample")
        for c in (e["request"] for e in events if e["request"]["type"] == "model")
    ):
        raise ValueError("incorrect coverage")
    return dict(
        **{k: job[k] for k in ("id", "task", "app", "family", "arm", "seed")},
        outcome=grade["stage"],
        inputs=grade["inputs"],
        missed=grade["missed"],
        regressed=grade["regressed"],
        calls=len(calls),
        edits=len(edits),
        questions=len(decisions),
        reasoning_flags=sum(c["reasoning_present"] for c in calls),
        question_reasoning=sum(e["result"]["reasoning_present"] for e in decisions),
        question_generated=sum(e["result"]["usage"]["completion_tokens"] for e in decisions),
        question_invalid=sum(
            len(e["result"]["output"].strip()) != 1
            or json.dumps(e["result"]["output"].strip()) not in e["request"]["grammar"]
            for e in decisions
        ),
        automatic=int(auto),
        declined=sum(e["result"]["output"].strip() == "0" for e in decisions),
        selected=record["final"]["selected"] or 0,
        options=len(capacity),
        first=int(1 in correct),
        covered=int(bool(correct)),
        solved_outside=int(grade["stage"] == "pass" and not correct),
        public_pass=int(record["final"]["stage"] == "passed"),
        **{"fail_" + s: failed[s] for s in sorted(stages)},
        input=sum(u["prompt_tokens"] for u in usage),
        output=sum(u["completion_tokens"] for u in usage),
        visible=sum(c["visible_tokens"] for c in calls),
        cached=sum(u["prompt_tokens_details"]["cached_tokens"] for u in usage),
        truncations=sum(c["stop"] == "length" for c in calls),
        rejected_replies=sum("rejection" in c for c in calls),
        solver_queries=sum(e.get("solver_calls", 0) for e in edits)
        + (menu["solver"] if offered else 0),
        model_ms=ms(sum(r["seconds"] for r in calls)),
        tool_ms=ms(sum(r["wall"] for r in edits)),
        prep_ms=ms(record["prepare"]),
        active_ms=ms(record["elapsed"]),
        grade_ms=ms(grade["seconds"]),
        transfer_ms=ms(grade["transfer"]) if grade["transfer"] is not None else "",
    )


def export(root, path):
    attempts = sealed(root)
    _, menus = inventory()
    cap = {r["task"]: r["answers"] for r in get(root / "capacity.json", "capacity")}
    data = []
    for record, events in attempts:
        k = record["job"]["task"]
        data.append(reduce_one(record, events, read(root, record), menus[k], cap[k]))
    with path.open("x", encoding="ascii", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(data)
    return [session(d) for d in sorted(root.glob("session-*"))]


def load(path):
    tasks, menus = inventory()
    with path.open(encoding="ascii", newline="") as stream:
        data = list(csv.DictReader(stream))
    coverage = {}
    for job, r in zip(schedule(tasks, menus), data, strict=True):
        if any(str(job[k]) != r[k] for k in ("id", "task", "app", "family", "arm", "seed")):
            raise ValueError("changed schedule")
        for k in r.keys() - {"id", "task", "app", "family", "arm", "outcome"}:
            if k in ("missed", "regressed", "transfer_ms") and r[k] == "":
                r[k] = None
            else:
                r[k] = float(r[k]) if k.endswith("_ms") else int(r[k])
                if not 0 <= r[k] < math.inf:
                    raise ValueError("invalid meter")
        k = r["task"]
        menu = menus[k]
        outcome = r["outcome"]
        info = (r["options"], r["first"], r["covered"])
        evaluated = outcome in ("pass", "wrong")
        if (
            r["calls"] > TURNS
            or r["edits"] > TURNS
            or r["questions"] > r["calls"]
            or r["question_reasoning"] > min(r["questions"], r["reasoning_flags"])
            or r["question_generated"] > r["output"]
            or r["question_invalid"] + r["declined"] > r["questions"]
            or r["cached"] > r["input"]
            or r["model_ms"] + r["tool_ms"] > r["active_ms"] + 0.01
            or info != coverage.setdefault(k, info)
            or r["options"] != len(menu["options"])
            or not r["first"] <= r["covered"] <= min(1, r["options"])
            or r["selected"] > r["options"]
            or r["prep_ms"] != (ms(menu["seconds"]) if r["arm"] in ASSISTED else 0)
            or sum(r[c] for c in r if c.startswith("fail_")) + r["public_pass"] != r["edits"]
            or r["solved_outside"] != int(outcome == "pass" and not r["covered"])
            or outcome
            not in (
                "compile",
                "runtime",
                "format",
                "verify",
                "example",
                "pass",
                "wrong",
                "deadline",
                "declined",
            )
            or (
                evaluated
                and (
                    not r["public_pass"]
                    or not r["inputs"]
                    or (r["missed"] + r["regressed"] == 0) != (outcome == "pass")
                )
            )
            or (outcome == "pass" and seconds(r) > DEADLINE + 0.001)
            or (r["calls"] == 0 and (r["arm"] not in ("questions", "quick") or r["options"] != 1))
        ):
            raise ValueError(("invalid attempt", job["id"]))
    return data


def seconds(row):
    return sum(row[k] for k in ("prep_ms", "active_ms", "grade_ms")) / 1000


def observation(r):
    return int(r["outcome"] == "pass"), r["input"] + r["output"], seconds(r)


def describe(rows):
    passed = [r for r in rows if r["outcome"] == "pass"]
    times = [seconds(r) for r in rows]
    n = len(passed)
    fields = (
        "input",
        "output",
        "visible",
        "cached",
        "truncations",
        "rejected_replies",
        "calls",
        "edits",
        "questions",
        "reasoning_flags",
        "question_reasoning",
        "question_generated",
        "question_invalid",
        "declined",
        "automatic",
        "public_pass",
        "solver_queries",
        "inputs",
        "missed",
        "regressed",
        "solved_outside",
        "fail_verify",
        "fail_format",
        "fail_runtime",
        "fail_compile",
        "fail_example",
    )
    return dict(
        n=len(rows),
        passed=n,
        outcomes=Counter(r["outcome"] for r in rows),
        **{k: sum(r[k] or 0 for r in rows) for k in fields},
        automatic_pass=sum(r["automatic"] for r in passed),
        first_edit_pass=sum(r["edits"] == 1 for r in passed),
        solved_on_turn=[sum(r["calls"] <= i for r in passed) for i in range(TURNS + 1)],
        outside_after_decline=sum(bool(r["declined"]) and r["solved_outside"] for r in passed),
        accepted_by_time={s: sum(seconds(r) <= s for r in passed) for s in (2, 5, 10, 20, 45, 90)},
        by_seed=Counter(r["seed"] for r in passed),
        by_family=Counter(r["family"] for r in passed),
        by_app=Counter(r["app"] for r in passed),
        wrong_with_regression=sum(bool(r["regressed"]) for r in rows),
        times={
            k: round(sum(r[k] or 0 for r in rows) / 1000, 3)
            for k in ("prep_ms", "active_ms", "model_ms", "tool_ms", "grade_ms", "transfer_ms")
        },
        transfers=sum(r["transfer_ms"] is not None for r in rows),
        tokens_per_pass=round(sum(r["input"] + r["output"] for r in rows) / n, 3) if n else None,
        seconds_per_pass=round(sum(times) / n, 4) if n else None,
        median_seconds=round(statistics.median(times), 4),
        p95_seconds=round(percentile(times, 0.95), 4),
        median_success=round(statistics.median(map(seconds, passed)), 4) if n else None,
        deadline_charged_mean=round(
            (sum(map(seconds, passed)) + DEADLINE * (len(rows) - n)) / len(rows), 4
        ),
    )


def compare(path):
    rows = load(path)
    groups = defaultdict(list)
    apps = {}
    tasks = {}
    for r in rows:
        apps[r["app"]] = r["family"]
        tasks[r["task"]] = r
        groups[r["app"], r["arm"]].append(observation(r))
    means = {
        k: tuple(statistics.mean(v) for v in zip(*values, strict=True))
        for k, values in groups.items()
    }
    paired_results = {}
    for a, b in PAIRS:
        families = defaultdict(list)
        pairs = []
        for app, f in sorted(apps.items()):
            pair = means[app, a], means[app, b]
            families[f].append(pair)
            pairs.append(pair)
        paired_results[a + "/" + b] = dict(
            all_apps=paired({"all": pairs}, seed=350543), stratified=paired(families, seed=350543)
        )
    return dict(
        attempts=len(rows),
        requests=sum(r["calls"] for r in rows),
        arms={k: describe([r for r in rows if r["arm"] == k]) for k in ARMS},
        automatic={k: sum(r[k] for r in tasks.values()) for k in ("options", "first", "covered")},
        paired=paired_results,
        money=None,
        labor=None,
        wall_kwh=None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--trial", type=Path)
    args = parser.parse_args()
    sessions = export(args.trial, args.data) if args.trial else None
    print(json.dumps({**compare(args.data), "sessions": sessions}, indent=2))


if __name__ == "__main__":
    main()
