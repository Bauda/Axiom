"""Reduce sealed observations to a validated public table with no drafts or feedback."""

import csv
import math
from collections import Counter

from axiom.core import digest

from ..rewire.dialogue import DEADLINE, TURNS
from ..rewire.report import ms, seconds
from ..session_report import session
from .choose import language, review
from .grade import coverage, read
from .study import ARMS, branches, inventory, schedule

REJECT = ("format", "verify", "compile", "runtime", "example")
IDENTITY = ("id", "task", "app", "family", "arm", "seed", "start")
TEXT = {"kind", "source", "outcome", "candidate", *IDENTITY}
CHARGES = (
    "input",
    "output",
    "visible",
    "cached",
    "model_ms",
    "prompt_bytes",
    "answer_bytes",
    "truncations",
    "rejections",
    "reasoning",
)
CONTROLS = ("first", "guided", "from_calls", "dynamic")
PLAN = {"menu", "guided", "first", "from_calls", "dynamic"}


def one(record, events, grade, pair, answers):
    job = record["job"]
    a = job["arm"]
    live = a in ARMS
    calls = [e for e in events if e["request"]["type"] == "model"]
    replies = [e["result"] for e in calls]
    checks = [e["result"] for e in events if e["request"]["type"] == "check"]
    bad = Counter(e["stage"] for e in checks if e["stage"] != "passed")
    if set(bad) - set(REJECT):
        raise ValueError("unknown public failure")
    search = record.get("search", {})
    timing = [search, *checks, grade]
    selected = record["final"]["selected"] or 0
    transfer = grade["transfer"]
    menu = "dynamic" if a == "dynamic" else "axiom"
    correct = [v["choice"] for v in answers[menu] if v["stage"] == "pass"]
    orig = pair["axiom"]["solver"] if a == "menu" else 0
    return dict(
        kind=record["kind"],
        **{k: job[k] for k in IDENTITY},
        source=job.get("source", ""),
        candidate=digest("sketch-candidate", record["final"]["edit"]),
        outcome=grade["stage"],
        inputs=grade["inputs"],
        missed=grade["missed"],
        regressed=grade["regressed"],
        public_pass=int(any(v["stage"] == "passed" for v in checks)),
        **{"fail_" + s: bad[s] for s in REJECT},
        calls=len(calls),
        edits=len(checks),
        selected=selected,
        pool=record.get("pool", 0),
        ties=record.get("ties", 0),
        trials=record.get("trials", 0),
        options=len(answers[menu]),
        covered=int(bool(correct)),
        first_correct=int(1 in correct),
        selected_correct=int(selected in correct),
        input=sum(r["usage"]["prompt_tokens"] for r in replies),
        output=sum(r["usage"]["completion_tokens"] for r in replies),
        cached=sum(r["usage"]["prompt_tokens_details"]["cached_tokens"] for r in replies),
        visible=sum(r["visible_tokens"] for r in replies),
        reasoning=sum(int(r["reasoning_present"]) for r in replies),
        truncations=sum(r["stop"] == "length" for r in replies),
        rejections=sum("rejection" in r for r in replies),
        prompt_bytes=sum(
            len(m["content"].encode()) for e in calls for m in e["request"]["messages"]
        ),
        answer_bytes=sum(len(r["output"].encode()) for r in replies),
        diagnostic_bytes=sum(len(e.get("detail", "").encode()) for e in checks),
        solver_queries=orig + sum(o.get("solver_calls", 0) for o in timing),
        measured_solver_ms=ms(sum(o.get("solver_ns", 0) for o in timing) / 1e9),
        model_ms=ms(sum(r["seconds"] for r in replies)),
        first_ms=ms(calls[0]["elapsed"]) if calls else 0,
        tool_ms=ms(sum(o["wall"] for o in checks)),
        prep_ms=ms(record["prepare"]),
        active_ms=ms(record["elapsed"]),
        rank_ms=ms(record.get("rank", 0)),
        grade_ms=ms(grade["seconds"]),
        transferred=int(transfer is not None),
        transfer_ms=ms(transfer["seconds"]) if transfer else 0,
        first_id=digest("sketch-first", calls[0] if calls else None),
        physically_sampled=int(live),
    )


def export(root, path):
    attempts = review(root)
    tasks, menus = inventory()
    census = {k: coverage(root, t, menus[k]) for k, t in tasks.items()}
    rows = []
    for r, e in attempts:
        k = r["job"]["task"]
        rows.append(one(r, e, read(root, r), menus[k], census[k]))
    sessions = [session(d) for d in sorted(root.glob("session-*"))]
    if sum(s["requests"] for s in sessions) != sum(
        r["calls"] for r in rows if r["physically_sampled"]
    ):
        raise ValueError("request counts")
    with path.open("x", encoding="ascii", newline="") as out:
        f = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        f.writeheader()
        f.writerows(rows)
    return sessions


def validate(job, r, menu, seen, facts):
    a = job["arm"]
    live = a in ARMS
    if (
        r["kind"] != ("empirical" if live else "derived")
        or any(str(job[k]) != r[k] for k in IDENTITY)
        or job.get("source", "") != r["source"]
    ):
        raise ValueError("wrong job")
    for k in r.keys() - TEXT - {"first_id"}:
        v = (
            None
            if r[k] == "" and k in {"missed", "regressed"}
            else float(r[k])
            if k.endswith("_ms")
            else int(r[k])
        )
        if v is not None and (not math.isfinite(v) or v < 0):
            raise ValueError("invalid meter")
        r[k] = v
    name = "dynamic" if a == "dynamic" else "axiom"
    m = menu[name]
    ck = (r["task"], name)
    info = r["options"], r["covered"], r["first_correct"]
    outcome = r["outcome"]
    evaluated = outcome in ("pass", "wrong")
    if (
        len(r["candidate"]) != 64
        or len(r["first_id"]) != 64
        or r["physically_sampled"] != int(live)
        or outcome not in (*REJECT, "pass", "wrong", "deadline", "timeout", "empty", "exhausted")
        or r["calls"] > (TURNS if live else 1)
        or r["edits"] > (TURNS if live else 1)
        or (r["calls"] == 0) != (a == "first")
        or (r["input"] == 0) != (a == "first")
        or r["cached"]
        or max(r["truncations"], r["rejections"], r["reasoning"]) > r["calls"]
        or r["model_ms"] + r["rank_ms"] + r["tool_ms"] > r["active_ms"] + 0.02
        or r["first_ms"] > r["active_ms"] + 0.02
        or r["options"] != len(m["options"])
        or r["selected"] > r["options"]
        or not 0 <= r["first_correct"] <= r["covered"] <= min(1, r["options"])
        or r["selected_correct"] > min(1, r["selected"], r["covered"])
        or info != facts.setdefault(ck, info)
        or r["prep_ms"] != (ms(m["seconds"]) if a in PLAN else 0)
        or sum(r["fail_" + s] for s in REJECT) + r["public_pass"] != r["edits"]
        or r["public_pass"] > 1
        or r["trials"] > 48
        or (
            evaluated
            and (
                not r["public_pass"]
                or not r["inputs"]
                or r["missed"] is None
                or r["regressed"] is None
                or (r["missed"] + r["regressed"] == 0) != (outcome == "pass")
                or r["missed"] + r["regressed"] > r["inputs"]
                or r["transferred"] != int(language(a) == "axiom")
            )
        )
        or (outcome == "pass" and seconds(r) > DEADLINE + 0.001)
        or (
            a in CONTROLS
            and evaluated
            and (not r["selected"] or r["selected_correct"] != int(outcome == "pass"))
        )
    ):
        raise ValueError("invalid evidence")
    if live:
        seen[r["id"]] = r
    elif a == "first":
        if (
            any(r[k] for k in CHARGES)
            or r["first_ms"]
            or r["first_id"] != digest("sketch-first", None)
        ):
            raise ValueError("unexpected generation")
    else:
        check_billing(r, seen[r["source"]], facts)


def check_billing(r, source, facts):
    if (
        r["first_id"] != source["first_id"]
        or r["first_ms"] != source["first_ms"]
        or any(r[k] > source[k] for k in CHARGES)
        or (source["calls"] == 1 and any(r[k] != source[k] for k in CHARGES))
    ):
        raise ValueError("generation mismatch")
    billing = tuple(r[k] for k in CHARGES)
    if billing != facts.setdefault(r["source"], billing):
        raise ValueError("inconsistent shared costs")


def load(path):
    tasks, menus = inventory()
    with path.open(encoding="ascii", newline="") as stream:
        data = list(csv.DictReader(stream))
    jobs = schedule(tasks, menus)
    seen, facts = {}, {}
    for job, r in zip([*jobs, *branches(jobs)], data, strict=True):
        validate(job, r, menus[job["task"]], seen, facts)
    return data
