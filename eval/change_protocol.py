"""Fixed prompt families for the prospective public change study."""

from .change_judge import declaration
from .changes import CASES
from .local import LEGACY_CONFIG

CONFIG = LEGACY_CONFIG

STUDY = "changes-007"
SEED = 71037
LIMIT = 256
TIMEOUT = 60
VIEWS = {
    "python": ["python"],
    "rust": ["rust"],
    "delta": ["axiom-delta", "python-fallback"],
    "short": ["axiom-short", "python-short-fallback"],
    "python-short": ["python-short"],
}
PAIRS = [
    ("axiom-short", "python-short"),
    ("axiom-short", "python"),
    ("axiom-delta", "python"),
    ("axiom-delta", "rust"),
    ("axiom-short", "axiom-delta"),
    ("axiom-short", "python-short-fallback"),
    ("axiom-delta", "python-fallback"),
    ("python-short", "python"),
]

FULL = "Implement this complete Python 3 function. Return the new result on every path. Use ordinary Python arithmetic. No imports, side effects, explanation or Markdown."
RUST = "Implement this complete safe Rust 2021 function. All arithmetic is checked, including intermediate values. No imports, side effects, explanation or Markdown."
DELTA = "Write a small Axiom change using Python syntax. Output only guarded returns, for example: if flag and n < 7: return 0. Falling through keeps previous. Use integer arithmetic, //, min, max and Python booleans. No imports, side effects, explanation or Markdown."
COMMON = " The last argument previous already contains the old answer for these inputs. Keep it everywhere outside the requested change. Integer inputs and the returned integer must fit unsigned 32 bits."


def request(task, arm):
    if arm not in VIEWS or task not in CASES:
        raise ValueError("unregistered cell")
    instruction = RUST if arm == "rust" else DELTA if arm in ("delta", "short") else FULL
    information = task.request
    if arm not in ("short", "python-short"):
        information += "\nOld answer in Python notation: " + task.prior
    return [
        {"role": "system", "content": instruction + COMMON},
        {"role": "user", "content": information + "\n" + declaration(task, arm == "rust")},
    ]


SETTINGS = {"temperature": 0, "cache_prompt": False, "thinking": False}


def grammar(task, arm):
    return None


def limit(arm):
    return LIMIT


def estimate(arm):
    return 60


def generate(client, messages, task, arm):
    return client.chat(messages, seed=SEED, limit=LIMIT, timeout=TIMEOUT)
