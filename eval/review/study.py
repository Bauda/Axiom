"""One ranked review versus location-aware direct edits, with no hidden feedback."""

import json
import time
from pathlib import Path

from axiom.flow import parse_flow

from ..marv.policy import program as marv_program
from ..policies import study as shared
from ..policies.materials import order
from ..policies.prompts import COMMON, EDIT, Task, description
from ..policies.render import program
from ..sampling import SAMPLERS, THINK_LIMIT, VISIBLE_BUDGET, complete, config

PUBLIC = Path("research/031-public.json")
MENUS = Path("research/031-menus.json")
ADMISSION = Path("research/031-admission.csv")
CASES = tuple(Task(t["name"], t["family"], t) for t in json.loads(PUBLIC.read_bytes()))
ASSISTANCE = json.loads(MENUS.read_bytes())
LOOKUP = {t.name: t for t in CASES}
EXTRA_SOURCES = (
    *Path("eval/review").glob("*.py"),
    *Path("eval/policies").glob("*.py"),
    *Path("eval/marv").glob("*.py"),
    Path("eval/marv/driver.c"),
    Path("eval/policies/step.c"),
    Path("axiom/flow_driver.c"),
    PUBLIC,
    MENUS,
)
CONFIG = config()
STUDY = "review-031"
SEEDS = (310319, 310331, 310337)
SEED = SEEDS[0]
TIMEOUT = 60
SETTINGS = {
    "samplers": {p: SAMPLERS[p] for p in ("reason", "sample")},
    "reasoning_budget": THINK_LIMIT,
    "cache_prompt": False,
}
VIEWS = {
    "python": ["python-located", "axiom-direct"],
    "ranked": ["axiom-ranked", "python-ranked"],
    "rust": ["rust-located"],
    "shuffled": ["axiom-shuffled"],
    "marv": ["marv-located"],
    "quick": ["axiom-quick"],
}
PAIRS = [
    ("axiom-ranked", v)
    for v in (
        "python-located",
        "python-ranked",
        "axiom-direct",
        "axiom-shuffled",
        "axiom-quick",
        "rust-located",
        "marv-located",
    )
] + [("axiom-quick", "python-located"), ("axiom-direct", "python-located")]
CHOOSERS = ("ranked", "quick", "shuffled")
RANKED = (
    "Option 1 is the compiler's recommendation. Keep it unless the request gives you a "
    "specific reason to prefer another option. "
)
CHOICE = (
    "Every option passes both examples. Review all other cases against the request. "
    "Return only the number of the best replacement. No explanation or code."
)
MARV = (
    "Marv uses and, or, not, ==, !=, <, <=, >, >=, true, false. "
    "The label follows the condition on the same line. "
)


def require_compiler(version):
    if set(LOOKUP) != set(ASSISTANCE) or any(
        entry["report"]["compiler"] != version or entry["report"]["strategy"] != "paths"
        for entry in ASSISTANCE.values()
    ):
        raise ValueError("use the frozen review compiler and menus")


def choices(task, arm):
    if arm not in CHOOSERS:
        return []
    report = ASSISTANCE[task.name]["report"]
    if arm == "shuffled":
        return order(task.name, report)
    return list(range(1, 1 + len(report["choices"])))


def request(t, arm):
    if LOOKUP.get(t.name) != t or arm not in VIEWS:
        raise ValueError("foreign request")
    spec = t.public
    flow = parse_flow(spec["program"])
    report = ASSISTANCE[t.name]["report"]
    options = choices(t, arm)
    code = marv_program(flow) if arm == "marv" else program(flow, arm == "rust")
    lines = [description(t, flow, separate=True), "Current policy", code]
    if options:
        lines.append("Proposed replacements")
        for label, idx in enumerate(options, 1):
            item = report["choices"][idx - 1]
            lines.append(f"{label}. {item['rule']}: {item['display']}")
        instruction = ("" if arm == "shuffled" else RANKED) + CHOICE
    else:
        language = {"marv": "Marv", "rust": "Rust"}.get(arm, "Python")
        lines.append(
            "Possible labels from the examples: " + ", ".join(report["search"]["locations"])
        )
        instruction = (MARV if arm == "marv" else "") + EDIT.format(language=language)
    lines += ["Requested change", spec["examples"]["request"], instruction]
    return [
        {"role": "system", "content": COMMON + instruction},
        {"role": "user", "content": "\n".join(lines)},
    ]


def grammar(task, arm):
    if arm == "quick" and (n := len(choices(task, arm))):
        return "root ::= " + " | ".join(f'"{i}"' for i in range(1, n + 1)) + "\n"
    return None


def limit(arm):
    return VISIBLE_BUDGET + (0 if arm == "quick" else THINK_LIMIT)


def estimate(arm):
    return 60 + limit(arm) - VISIBLE_BUDGET


def generate(client, messages, task, arm, *, seed):
    if seed not in SEEDS or arm not in VIEWS:
        raise ValueError("foreign generation")
    start = time.monotonic()
    gbnf = grammar(task, arm)
    ms = round((time.monotonic() - start) * 1000, 3)
    reply = complete(
        client,
        messages,
        "sample" if arm == "quick" else "reason",
        seed=seed,
        grammar=gbnf,
        timeout=TIMEOUT,
    )
    return {
        **reply,
        "grammar_ms": ms if gbnf else 0,
        "grammar_bytes": len(gbnf.encode()) if gbnf else 0,
    }


def assistance(task, arm):
    row = ASSISTANCE[task.name]
    kind = "prep" if arm in CHOOSERS else "locate"
    return {
        "prep_ms": row[kind + "_ms"],
        "prep_queries": row[kind + "_queries"],
        "prep_solver_ms": row[kind + "_solver_ms"],
        "options": len(choices(task, arm)),
    }


def telemetry(answer, g):
    return {**shared.telemetry(answer, g), "selected": g.get("selected", "")}


def validate_row(r, job):
    task = LOOKUP[job["task"]]
    info = assistance(task, job["arm"])
    shared.validate_metrics(r, info)
    if r["selected"] != "" and not 1 <= int(r["selected"]) <= info["options"]:
        raise ValueError("outside menu")
    if info["options"] and r["outcome"] == "pass" and r["selected"] == "":
        raise ValueError("accepted with no choice")
    if int(r["grammar_bytes"]) != len((grammar(task, job["arm"]) or "").encode()):
        raise ValueError("grammar mismatch")


def external_tools():
    from ..marv.build import COMPILER, RELEASE, compiler

    compiler()
    return {"marv": {"version": RELEASE, "sha256": COMPILER}}


def prepare_grade(task, approved):
    from .admission import prepare

    return prepare(task, approved)


def grade_one(task, view, answer, data):
    from .grading import grade

    return grade(task, view, answer, data)


def breakdown(rows, means):
    return shared.breakdown(rows, means, cases=CASES, pairs=PAIRS, views=VIEWS, repeats=SEEDS)
