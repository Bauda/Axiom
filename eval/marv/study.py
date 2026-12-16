"""Frozen study 062 of one-condition editing and public-example recovery."""

import math
from collections import Counter
from pathlib import Path

from axiom import VERSION as VERSION
from axiom.core import Fault, digest
from eval.local import sha
from eval.policies import study as shared
from eval.policies.meter import meter
from eval.sampling import THINK_LIMIT, VISIBLE_BUDGET, complete, config

from . import policy
from .build import COMPILER, compiler
from .interface import ARMS, AXIOM, CASES, Edit
from .interface import request as request
from .recovery import attested, fault

STUDY = "language-062"
SEEDS = (620101, 620107, 620111)
SEED = SEEDS[0]
TIMEOUT = 60
CONFIG = config()
SETTINGS = shared.SETTINGS
ADMISSION = shared.ADMISSION
GATE = Path("research/062-admission.csv")
EXTRA_SOURCES = (
    *shared.EXTRA_SOURCES,
    *Path("eval/marv").glob("*.py"),
    Path("eval/marv/driver.c"),
    Path("bench/repair_study.py"),
    GATE,
)
LOOKUP = {t.name: t for t in CASES}
VIEWS = {arm: [arm, arm + "-recovery"] for arm in ARMS}
PAIRS = [
    ("infix-recovery", "marv-recovery"),
    ("infix", "marv"),
    ("infix", "prefix"),
    ("infix-recovery", "prefix-recovery"),
    ("infix", "python"),
    ("infix", "rust"),
    ("marv", "python"),
    ("marv", "rust"),
    ("infix-recovery", "python-recovery"),
    ("infix-recovery", "rust-recovery"),
    ("infix-recovery", "python"),
    ("infix-recovery", "rust"),
    ("infix-recovery", "marv"),
    *((arm + "-recovery", arm) for arm in ARMS),
]


def require_compiler(version):
    if (
        version != "0.1.0.dev35"
        or sha(GATE) != "1cfdcefbcd632f942f8df137b54a007bb4a1a9e6b7068dca1c77944007ac35fe"
    ):
        raise ValueError("use the frozen language study and admissions")


def external_tools():
    compiler()
    return {"marv": COMPILER}


def grammar(task, arm):
    return None


def limit(arm):
    return THINK_LIMIT + VISIBLE_BUDGET


def estimate(arm):
    return THINK_LIMIT + 60


def generate(client, messages, task, arm, *, seed):
    if seed not in SEEDS or arm not in ARMS:
        raise ValueError("unknown job")
    return complete(client, messages, "reason", seed=seed, timeout=TIMEOUT)


def preselected(root, order, env):
    from .choose import preselected as check

    return check(root, order, env)


def prepare_grade(task, approved):
    return shared.prepare_grade(task, approved)


def choice_cost(view, item):
    recovery = view.endswith("-recovery")
    checks, search = item["checks"], item["search"]
    return dict(
        prep_ms=(item["total_ns"] if recovery else item["direct_ns"]) / 1e6,
        prep_queries=(checks["queries"] + search["queries"]) if recovery else 0,
        prep_solver_ms=round(checks["solver_ms"] + search["solver_ms"], 3) if recovery else 0,
        options=search["options"] if recovery else 0,
        trigger=item["trigger"] if recovery else "",
        chosen=("kept" if item["trigger"] == "kept" else "first" if item["decision"] else "failed")
        if recovery
        else "direct",
        selection=digest("language-062-choice", item),
    )


def grade_one(task, view, answer, data, selection):
    from eval.policies.engine import tested

    arm = answer["job"]["arm"]
    if view not in VIEWS[arm] or answer["job"]["task"] != task.name:
        raise ValueError("wrong grade")
    recovery = view.endswith("-recovery")
    raw = selection["decision" if recovery else "direct"]
    if raw is None:
        return {"outcome": "no_replacement" if recovery else selection["status"]}
    base, events, expected, old = data
    with meter() as info:
        try:
            flow, lang, override = attested(base, arm, Edit(**raw))
            if lang == "marv":
                result = policy.tested(flow, events, expected, override, previous=old)
            else:
                result = tested(flow, lang, events, expected, override, previous=old)
        except Fault as exc:
            result = {"outcome": fault(exc), "detail": exc.json()}
    return {**result, **info}


def telemetry(answer, g):
    return {
        k: g[k]
        for k in ("prep_ms", "prep_queries", "prep_solver_ms", "options", "trigger", "chosen")
    } | {
        "solver_ms": round(g["prep_solver_ms"] + g.get("solver_ms", 0), 3),
        "regressions": g.get("regressions", ""),
        "missed": g.get("missed", ""),
    }


def validate_row(r, job):
    info = {k: float(r[k]) for k in ("prep_ms", "prep_queries", "prep_solver_ms", "options")}
    if (
        not all(math.isfinite(x) and x >= 0 for x in info.values())
        or not info["prep_ms"]
        or info["prep_solver_ms"] > info["prep_ms"] + 0.01
        or not 0 <= info["options"] <= 6
        or not info["options"].is_integer()
        or not info["prep_queries"].is_integer()
    ):
        raise ValueError("bad public-check cost")
    if r["view"].endswith("-recovery"):
        if (
            not r["trigger"]
            or r["chosen"] not in ("kept", "first", "failed")
            or (r["trigger"] == "kept") != (r["chosen"] == "kept")
            or (r["chosen"] == "first" and not info["options"])
            or (r["chosen"] == "failed" and r["outcome"] not in ("timeout", "no_replacement"))
        ):
            raise ValueError("inconsistent decision")
    elif (
        r["chosen"] != "direct"
        or r["trigger"]
        or any(info[k] for k in ("prep_queries", "prep_solver_ms", "options"))
    ):
        raise ValueError("unexpected recovery")
    if r["view"].split("-")[0] not in AXIOM and float(r["solver_ms"]) != info["prep_solver_ms"]:
        raise ValueError("unexpected grade proof")
    shared.validate_metrics(r, info)


def breakdown(rows, means):
    details = shared.breakdown(rows, means, cases=CASES, pairs=PAIRS, views=VIEWS, repeats=SEEDS)
    direct = {r["id"]: r for r in rows if r["view"] in ARMS}
    counts = {}
    for arm in ARMS:
        changes = [r for r in rows if r["view"] == arm + "-recovery"]
        for r in changes:
            original = direct[r["id"]]
            if float(r["prep_ms"]) < float(original["prep_ms"]) or (
                r["chosen"] == "kept"
                and r["outcome"] != original["outcome"]
                and "timeout" not in (r["outcome"], original["outcome"])
            ):
                raise ValueError("changed direct result")
        counts[arm] = dict(
            triggers=dict(Counter(r["trigger"] for r in changes)),
            decisions=dict(Counter(r["chosen"] for r in changes)),
            gains=sum(
                direct[r["id"]]["outcome"] != "pass" and r["outcome"] == "pass" for r in changes
            ),
            losses=sum(
                direct[r["id"]]["outcome"] == "pass" and r["outcome"] != "pass" for r in changes
            ),
        )
    return dict(**details, recovery=counts)
