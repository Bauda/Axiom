"""Audit one sealed attempt per planned cell. Export counts without model messages."""

import argparse
import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from axiom.core import digest

from ..analysis import percentile
from ..comparison import paired
from ..session_report import session
from .dialogue import ARMS, DEADLINE, TURNS, cost, language
from .grade import read
from .prepare import AUTO
from .run import sealed
from .study import inventory, schedule

FAILURES = ("compile", "runtime", "verify", "format", "example", "compatibility")
PAIRS = (
    ("compact", "python"),
    ("compact", "dynamic"),
    ("packet", "manual"),
    ("compact", "packet"),
    ("dynamic", "python"),
    ("compact", "rust"),
    ("manual", "python"),
)
TEXT = {"kind", "id", "task", "app", "family", "arm", "outcome", "candidate", "transfer", "start"}
TIMINGS = ("prep_ms", "active_ms", "model_ms", "tool_ms", "grade_ms", "solver_ms", "transfer_ms")


def ms(seconds):
    return round(seconds * 1000, 3)


def reduce_one(record, events, grade, menu):
    job = record["job"]
    edits = [e["result"] for e in events if e["request"]["type"] == "check"]
    calls = [e["result"] for e in events if e["request"]["type"] == "model"]
    failed = Counter(e["stage"] for e in edits if e["stage"] != "passed")
    if set(failed) - set(FAILURES) or record["kind"] != "empirical" or record["paid_calls"] != 0:
        raise ValueError("invalid trial outcome")
    usage = [c["usage"] for c in calls]
    auto = menu[AUTO[job["arm"]]] if job["arm"] in AUTO else {}
    measured = [*edits, grade, auto]
    transfer = grade["transfer"]
    return dict(
        kind="empirical",
        **{k: job[k] for k in ("id", "task", "app", "family", "arm", "seed", "start")},
        candidate=digest("upgrade-submission", record["final"]["edit"]),
        assisted=int(bool(auto.get("slots"))),
        outcome=grade["stage"],
        inputs=grade["inputs"],
        missed=grade.get("missed", 0),
        regressed=grade.get("regressed", 0),
        public_pass=int(record["final"]["stage"] == "passed"),
        first_compatible=int(bool(edits and edits[0].get("compatible"))),
        compatible=int(any(e.get("compatible") for e in edits)),
        calls=len(calls),
        edits=len(edits),
        reasoning_flags=sum(c["reasoning_present"] for c in calls),
        input=sum(u["prompt_tokens"] for u in usage),
        output=sum(u["completion_tokens"] for u in usage),
        visible=sum(c["visible_tokens"] for c in calls),
        prompt_bytes=sum(
            len(m["content"].encode())
            for e in events
            if e["request"]["type"] == "model"
            for m in e["request"]["messages"]
        ),
        answer_bytes=sum(len(c["output"].encode()) for c in calls),
        diagnostic_bytes=sum(len(e.get("detail", "").encode()) for e in edits),
        cached=sum(u["prompt_tokens_details"]["cached_tokens"] for u in usage),
        truncations=sum(c["stop"] == "length" for c in calls),
        rejected_replies=sum("rejection" in c for c in calls),
        **{"fail_" + s: failed[s] for s in FAILURES},
        solver_queries=sum(m.get("solver_calls", 0) for m in measured),
        solver_ms=ms(sum(m.get("solver_ns", 0) for m in measured) / 1e9),
        model_ms=ms(sum(c["seconds"] for c in calls)),
        tool_ms=ms(sum(r["wall"] for r in edits)),
        prep_ms=ms(record["prepare"]),
        active_ms=ms(record["elapsed"]),
        grade_ms=ms(grade["seconds"]),
        transfer=transfer["stage"] if transfer else "",
        transfer_ms=ms(transfer["seconds"]) if transfer else 0,
        transfer_pass=int(bool(transfer and transfer["stage"] == "pass" and transfer["within"])),
        matched=int(bool(transfer and transfer["matches"])),
    )


def export(root, path):
    attempts = sealed(root)
    _, menus = inventory()
    records = []
    for record, events in attempts:
        menu = menus[record["job"]["task"]]
        records.append(reduce_one(record, events, read(root, record), menu))
    sessions = [session(d) for d in sorted(root.glob("session-*"))]
    if sum(s["requests"] for s in sessions) != sum(r["calls"] for r in records):
        raise ValueError("request counts")
    with path.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    return sessions


def seconds(row):
    return sum(row[k] for k in ("prep_ms", "active_ms", "grade_ms")) / 1000


def load(path):
    tasks, menus = inventory()
    with path.open(encoding="ascii", newline="") as stream:
        data = list(csv.DictReader(stream))
    for job, r in zip(schedule(tasks, menus), data, strict=True):
        if r["kind"] != "empirical" or any(
            str(job[k]) != r[k] for k in ("id", "task", "app", "family", "arm", "seed", "start")
        ):
            raise ValueError("unapproved cell")
        for k in r.keys() - TEXT:
            value = float(r[k]) if k in TIMINGS else int(r[k])
            if not math.isfinite(value) or value < 0:
                raise ValueError("invalid meter")
            r[k] = value
        arm = r["arm"]
        menu = menus[r["task"]]
        assisted = bool(arm in AUTO and menu[AUTO[arm]]["slots"])
        passed = r["outcome"] == "pass"
        decided = r["outcome"] in ("pass", "wrong")
        if (
            len(r["candidate"]) != 64
            or any(c not in "0123456789abcdef" for c in r["candidate"])
            or r["assisted"] != assisted
            or r["prep_ms"] != ms(cost(menu, arm))
            or r["outcome"] not in (*FAILURES, "pass", "wrong", "deadline")
            or r["cached"] != 0
            or not 1 <= r["calls"] <= TURNS
            or not 0 <= r["calls"] - r["edits"] <= 1
            or not r["input"]
            or not r["prompt_bytes"]
            or r["truncations"] > r["calls"]
            or r["rejected_replies"] > r["calls"]
            or (r["calls"] != r["edits"] and r["outcome"] != "deadline")
            or (r["public_pass"] and r["outcome"] not in ("pass", "wrong", "runtime", "deadline"))
            or (r["inputs"] not in (0, 512) or r["missed"] + r["regressed"] > r["inputs"])
            or (r["inputs"] and not decided and r["outcome"] != "deadline")
            or (r["outcome"] == "deadline" and seconds(r) < DEADLINE - 0.001)
            or (r["transfer"] == "" and r["transfer_ms"] != 0)
            or (language(arm) == "axiom" and decided and not r["transfer"])
            or r["reasoning_flags"] > r["calls"]
            or r["first_compatible"] > r["compatible"]
            or r["compatible"] > 1
            or r["public_pass"] > r["compatible"]
            or sum(r["fail_" + s] for s in FAILURES) + r["public_pass"] != r["edits"]
            or (
                decided
                and (
                    not r["public_pass"]
                    or r["inputs"] != 512
                    or (r["missed"] + r["regressed"] == 0) != passed
                    or r["missed"] + r["regressed"] > 512
                )
            )
            or (passed and seconds(r) > DEADLINE + 0.001)
            or (r["transfer"] and language(arm) != "axiom")
            or r["transfer"] not in ("", "pass", "wrong", *FAILURES)
            or r["transfer_pass"] > int(r["transfer"] == "pass")
            or r["matched"] > int(bool(r["transfer"]))
            or r["model_ms"] + r["tool_ms"] > r["active_ms"] + 0.01
        ):
            raise ValueError(("invalid attempt", job["id"]))
    return data


def observation(r):
    return int(r["outcome"] == "pass"), r["input"] + r["output"], seconds(r)


def describe(rows):
    passed = [r for r in rows if r["outcome"] == "pass"]
    n = len(passed)
    times = [seconds(r) for r in rows]
    transfer_n = sum(r["transfer_pass"] for r in rows)
    fields = (
        "assisted",
        "inputs",
        "missed",
        "regressed",
        "public_pass",
        "first_compatible",
        "compatible",
        "calls",
        "edits",
        "input",
        "output",
        "visible",
        "prompt_bytes",
        "answer_bytes",
        "diagnostic_bytes",
        "cached",
        "truncations",
        "rejected_replies",
        "reasoning_flags",
        "solver_queries",
        "transfer_pass",
        "matched",
        *("fail_" + s for s in FAILURES),
    )
    tokens = sum(r["input"] + r["output"] for r in rows)

    def breakdown(key):
        return {k: sum(r[key] == k for r in passed) for k in sorted({r[key] for r in rows})}

    return dict(
        n=len(rows),
        passed=n,
        outcomes=Counter(r["outcome"] for r in rows),
        **{k: sum(r[k] for r in rows) for k in fields},
        first_edit_pass=sum(r["edits"] == 1 for r in passed),
        solved_on_turn=[sum(r["calls"] <= i for r in passed) for i in range(1, TURNS + 1)],
        accepted_by_time={s: sum(seconds(r) <= s for r in passed) for s in (2, 5, 10, 20, 45, 90)},
        by_seed=breakdown("seed"),
        by_family=breakdown("family"),
        by_app=breakdown("app"),
        tasks_solved=len({r["task"] for r in passed}),
        projects_solved=len({r["app"] for r in passed}),
        wrong_with_regression=sum(bool(r["regressed"]) for r in rows),
        wrong_with_miss=sum(bool(r["missed"]) for r in rows),
        transfers=Counter(r["transfer"] for r in rows if r["transfer"]),
        transfer_only=sum(r["transfer_pass"] and r["outcome"] != "pass" for r in rows),
        transfer_lost=sum(bool(r["transfer"]) and not r["transfer_pass"] for r in passed),
        times={k: round(sum(r[k] for r in rows) / 1000, 4) for k in TIMINGS},
        tokens_per_pass=round(tokens / n, 3) if n else None,
        seconds_per_pass=round(sum(times) / n, 4) if n else None,
        transfer_tokens_per_pass=round(tokens / transfer_n, 3) if transfer_n else None,
        transfer_seconds_per_pass=round(
            sum(seconds(r) + (r["transfer_ms"] - r["grade_ms"]) / 1000 for r in rows) / transfer_n,
            4,
        )
        if transfer_n
        else None,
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
    for r in rows:
        apps[r["app"]] = r["family"]
        groups[r["app"], r["arm"]].append(observation(r))
    if any(len(values) != 6 for values in groups.values()):
        raise ValueError("unbalanced assignment")
    means = {
        k: tuple(statistics.mean(v) for v in zip(*values, strict=True))
        for k, values in groups.items()
    }
    comparisons = {}
    for a, b in PAIRS:
        families = defaultdict(list)
        pairs = []
        for app, f in sorted(apps.items()):
            pair = means[app, a], means[app, b]
            pairs.append(pair)
            families[f].append(pair)
        comparisons[a + "/" + b] = dict(
            all_apps=paired({"all": pairs}, seed=440543), stratified=paired(families, seed=440543)
        )
    return dict(
        attempts=len(rows),
        projects=len(apps),
        requests=sum(r["calls"] for r in rows),
        arms={k: describe([r for r in rows if r["arm"] == k]) for k in ARMS},
        paired=comparisons,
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
