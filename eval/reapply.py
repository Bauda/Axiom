"""Frozen prompts and contrasts for the public recalculation study."""

from pathlib import Path

from .change_judge import declaration
from .change_protocol import COMMON, FULL, RUST
from .reapply_wrappers import original
from .recalculation import CASES
from .sampling import SAMPLERS, THINK_LIMIT, VISIBLE_BUDGET, complete, config

ADMISSION = Path("research/014-admission.csv")
CONFIG = config(legacy=True)
STUDY = "reapply-014"
SEEDS = (141031, 141037, 141041)
SEED = SEEDS[0]
TIMEOUT = 60
SETTINGS = {
    "samplers": {p: SAMPLERS[p] for p in ("greedy", "reason")},
    "reasoning_budget": THINK_LIMIT,
    "cache_prompt": False,
}
VIEWS = {
    "python": ["python"],
    "prior": ["axiom-prior", "python-prior"],
    "light": ["axiom-light", "python-light"],
    "reuse": ["axiom-reuse", "python-reuse"],
    "rust": ["rust"],
}
PAIRS = [
    ("axiom-prior", "python"),
    ("axiom-prior", "axiom-reuse"),
    ("axiom-prior", "python-prior"),
    ("python-prior", "python-reuse"),
    ("python-prior", "python"),
    ("axiom-light", "axiom-prior"),
    ("axiom-light", "python-light"),
    ("axiom-prior", "rust"),
]
EDIT = (
    "Implement the change in Python syntax. Output the function body only. "
    "You may use assignments, if, return, integer arithmetic, //, min, max and Python booleans. "
    "Falling through returns previous automatically. No imports, side effects, explanation or Markdown."
)
UPDATE = (
    " You may return prior(...) to recompute the old formula with selected inputs replaced. "
    "Give only changed inputs as keyword arguments. Omitted inputs keep their original values. "
    "Use this call only as a direct return value."
)


def request(task, arm):
    if arm not in VIEWS or task not in CASES:
        raise ValueError("unregistered cell")
    rust = arm == "rust"
    if arm in ("python", "rust"):
        policy = (RUST if rust else FULL) + " You may call original on any valid inputs."
        context = "Available function\n" + original(task, rust)
    else:
        policy = EDIT + ("" if arm == "reuse" else UPDATE)
        context = "Old formula in Python syntax\n" + task.prior
    return [
        {"role": "system", "content": policy + COMMON},
        {
            "role": "user",
            "content": context
            + "\nRequested change\n"
            + task.request
            + "\n"
            + declaration(task, rust),
        },
    ]


def grammar(task, arm):
    return None


def limit(arm):
    return VISIBLE_BUDGET + (0 if arm == "light" else THINK_LIMIT)


def estimate(arm):
    return 60 + limit(arm) - VISIBLE_BUDGET


def generate(client, messages, task, arm, *, seed):
    if seed not in SEEDS:
        raise ValueError("unknown seed")
    return complete(
        client, messages, "greedy" if arm == "light" else "reason", seed=seed, timeout=TIMEOUT
    )


def breakdown(rows, means):
    from collections import Counter, defaultdict

    from .comparison import paired

    result = {}
    for category in ("input", "output"):
        tasks = [t for t in CASES if t.category == category]
        names = {t.name for t in tasks}
        passes = Counter(r["view"] for r in rows if r["task"] in names and r["outcome"] == "pass")
        effects = {}
        for a, b in PAIRS[:4]:
            by_family = defaultdict(list)
            for t in tasks:
                by_family[t.family].append((means[t.name, a], means[t.name, b]))
            effects[a + "/" + b] = paired(by_family)
        result[category] = {
            "passes": {v: passes[v] for group in VIEWS.values() for v in group},
            "paired": effects,
        }
    seeds = {
        seed: dict(
            Counter(r["view"] for r in rows if r["outcome"] == "pass" and int(r["seed"]) == seed)
        )
        for seed in SEEDS
    }
    return {"by_category": result, "passes_by_seed": seeds}
