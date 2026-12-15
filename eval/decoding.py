"""Development ablations of familiar constrained edits and inference policy."""

import time

from axiom.grammar import delta_grammar

from .change_protocol import COMMON
from .change_protocol import request as original
from .sampling import SAMPLERS, THINK_LIMIT, VISIBLE_BUDGET, complete, config

CONFIG = config(legacy=True)
STUDY = "decoding-008"
SEED = 81037
TIMEOUT = 60
SETTINGS = {"samplers": SAMPLERS, "reasoning_budget": THINK_LIMIT, "cache_prompt": False}
EDIT = (
    "Write only the changes as one to three Python lines. Each line is an if statement with a return on the same line. "
    "No else and no final return. Unmatched inputs return previous automatically. "
    "Always use True or False for boolean results. Use // for integer division. No explanation or Markdown."
)
VIEWS = {}
for profile in SAMPLERS:
    VIEWS[profile + "-python"] = ["python-" + profile]
    VIEWS[profile + "-edit"] = ["axiom-" + profile, "python-" + profile + "-fallback"]
    if profile != "reason":
        VIEWS[profile + "-typed"] = [
            "axiom-" + profile + "-typed",
            "python-" + profile + "-typed-fallback",
        ]

PAIRS = [
    ("axiom-greedy-typed", "axiom-greedy"),
    ("axiom-sample-typed", "axiom-sample"),
    ("axiom-reason", "axiom-greedy"),
    ("python-reason", "python-greedy"),
    ("axiom-sample", "axiom-greedy"),
    ("python-sample", "python-greedy"),
    ("axiom-reason", "python-reason"),
    ("axiom-greedy-typed", "python-greedy"),
    ("axiom-sample-typed", "python-sample"),
    ("axiom-reason", "python-reason-fallback"),
    ("axiom-greedy-typed", "python-greedy-typed-fallback"),
    ("axiom-sample-typed", "python-sample-typed-fallback"),
]


def request(task, arm):
    messages = original(task, "python")
    if not arm.endswith("-python"):
        messages[0]["content"] = EDIT + COMMON
    return messages


def grammar(task, arm):
    return delta_grammar(task.base()) if arm.endswith("-typed") else None


def limit(arm):
    return VISIBLE_BUDGET + (THINK_LIMIT if arm.startswith("reason-") else 0)


def estimate(arm):
    return 60 + limit(arm) - VISIBLE_BUDGET


def generate(client, messages, task, arm):
    start = time.monotonic()
    gbnf = grammar(task, arm)
    elapsed = round((time.monotonic() - start) * 1000, 3)
    p = arm.split("-")[0]
    reply = complete(client, messages, p, grammar=gbnf, seed=SEED, timeout=TIMEOUT)
    return {
        **reply,
        "grammar_ms": elapsed if gbnf else 0,
        "grammar_bytes": len(gbnf.encode()) if gbnf else 0,
    }
