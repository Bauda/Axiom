"""Frozen study of behavioral choices on a family of existing stateful programs."""

import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from ..sampling import SAMPLERS, THINK_LIMIT, VISIBLE_BUDGET, complete, config
from .materials import MENUS, PUBLIC
from .prompts import ASSISTANCE, CASES, controls
from .prompts import request as request

ADMISSION = Path("research/020-admission.csv")
EXTRA_SOURCES = (
    *Path("eval/policies").glob("*.py"),
    Path("eval/policies/step.c"),
    Path("axiom/flow_driver.c"),
    PUBLIC,
    MENUS,
)
CONFIG = config()
STUDY = "policy-020"
SEEDS = (201031, 201037, 201041)
SEED = SEEDS[0]
TIMEOUT = 60
SETTINGS = {
    "samplers": {p: SAMPLERS[p] for p in ("reason", "greedy")},
    "reasoning_budget": THINK_LIMIT,
    "cache_prompt": False,
}
VIEWS = {
    "python": ["python", "axiom-direct"],
    "contrast": ["axiom-contrast", "python-contrast"],
    "located": ["python-located", "axiom-located"],
    "menu": ["axiom-menu", "python-menu"],
    "rust": ["rust"],
    "light": ["axiom-light", "python-light"],
}
PAIRS = [
    ("axiom-contrast", "python"),
    ("axiom-contrast", "python-located"),
    ("axiom-contrast", "axiom-direct"),
    ("axiom-contrast", "axiom-menu"),
    ("axiom-contrast", "axiom-light"),
    ("axiom-contrast", "python-contrast"),
    ("axiom-contrast", "rust"),
    ("python-located", "python"),
    ("python-contrast", "python"),
    ("axiom-direct", "python"),
]
LOOKUP = {t.name: t for t in CASES}


def require_compiler(version):
    if any(v["report"]["compiler"] != version for v in ASSISTANCE.values()):
        raise ValueError(
            "The study uses compiler-bound menus. For capture or scoring use revision 077628d."
        )


def grammar(task, arm):
    return None


def limit(arm):
    return VISIBLE_BUDGET + (0 if arm == "light" else THINK_LIMIT)


def estimate(arm):
    return 60 + limit(arm) - VISIBLE_BUDGET


def generate(client, messages, task, arm, *, seed):
    if arm not in VIEWS or seed not in SEEDS:
        raise ValueError("unregistered generation")
    return complete(
        client, messages, "greedy" if arm == "light" else "reason", seed=seed, timeout=TIMEOUT
    )


def assistance(t, arm):
    info = ASSISTANCE[t.name]
    kind, choose = controls(t, arm)
    return {
        "prep_ms": info[kind + "_ms"] if kind else 0,
        "prep_queries": info[kind + "_queries"] if kind else 0,
        "prep_solver_ms": info[kind + "_solver_ms"] if kind else 0,
        "options": len(info["report"]["choices"]) if choose else 0,
    }


def telemetry(answer, g):
    return {
        **{k: answer[k] for k in ("prep_ms", "prep_queries", "prep_solver_ms", "options")},
        "solver_ms": round(answer["prep_solver_ms"] + g.get("solver_ms", 0), 3),
        "regressions": g.get("regressions", ""),
        "missed": g.get("missed", ""),
    }


def validate_row(r, job):
    validate_metrics(r, assistance(LOOKUP[job["task"]], job["arm"]))


def validate_metrics(r, info):
    for k, value in info.items():
        if float(r[k]) != value:
            raise ValueError("assistance charge")
    solver = float(r["solver_ms"])
    if (
        not math.isfinite(solver)
        or not info["prep_solver_ms"] <= solver <= info["prep_ms"] + float(r["grade_ms"]) + 0.01
    ):
        raise ValueError("proof time")
    if r["outcome"] == "pass" and (
        int(r["regressions"]) != 0 or int(r["missed"]) != 0 or not r["stop"]
    ):
        raise ValueError("missing behavioral evidence")
    if (
        r["outcome"] == "wrong"
        and r["regressions"] != ""
        and int(r["regressions"]) + int(r["missed"]) <= 0
    ):
        raise ValueError("missing mismatch")


def prepare_grade(task, approved):
    from .grading import prepare

    return prepare(task, approved)


def grade_one(task, view, answer, data):
    from .grading import grade

    return grade(task, view, answer, data)


def by_application(means, a, b, cases=CASES):
    from ..comparison import paired

    apps = defaultdict(list)
    for t in cases:
        apps[t.family, t.public["app"]].append(t.name)
    pools = defaultdict(list)
    for (family, _), tasks in apps.items():
        if len(tasks) != 4:
            raise ValueError("unbalanced applications")
        pair = []
        for view in (a, b):
            entries = [means[k, view] for k in tasks]
            pair.append(tuple(statistics.mean(v) for v in zip(*entries, strict=True)))
        pools[family].append(pair)
    return {
        "all_apps": paired({"all": [p for group in pools.values() for p in group]}),
        "within_family": paired(pools),
    }


def breakdown(rows, means, *, cases=CASES, pairs=PAIRS, views=VIEWS, repeats=SEEDS):
    effects = {a + "/" + b: by_application(means, a, b, cases) for a, b in pairs}
    seeds = {
        s: dict(Counter(r["view"] for r in rows if r["outcome"] == "pass" and int(r["seed"]) == s))
        for s in repeats
    }
    damage = {}
    for view in (v for group in views.values() for v in group):
        part = [r for r in rows if r["view"] == view and r["regressions"] != ""]
        damage[view] = {
            "complete_tables": len(part),
            "attempts_regressed": sum(int(r["regressions"]) > 0 for r in part),
            "attempts_missed": sum(int(r["missed"]) > 0 for r in part),
            "transitions_regressed": sum(int(r["regressions"]) for r in part),
            "transitions_missed": sum(int(r["missed"]) for r in part),
        }
    return {"by_application": effects, "passes_by_seed": seeds, "damage": damage}
