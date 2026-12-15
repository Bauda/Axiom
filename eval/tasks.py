"""Development oracles. Only the natural language and signature go to the model."""

import itertools
import json
import random
from pathlib import Path

from axiom.core import Fault
from axiom.evaluate import run
from axiom.parse import parse

MAX = 2**32 - 1
EDGES = [0, 1, 2, 7, 8, 9, 10, 11, 15, 16, 2**31 - 1, 2**31, MAX - 1, MAX]
ORACLES = {
    "debit": lambda a, d: max(0, a - d),
    "splice": lambda n, i, k: min(k, max(0, n - i)),
    "enabled": lambda a, m, r: a and (r or not m),
    "quota": lambda u, n, r: u + r <= n,
    "dist": lambda a, b: abs(a - b),
    "inclusive": lambda x, lo, hi: lo <= x <= hi,
    "chunks": lambda n: (n + 7) // 8,
    "discount": lambda n, m: n - (n // 10 if m else 0),
    "bump": lambda n: min(MAX, n + 1),
    "remainder": lambda n, k: n % k if k else n,
    "between": lambda a, b, c: sorted((a, b, c))[1],
    "lease": lambda e, n, g: n <= e + g,
}


def tasks():
    return json.loads(Path(__file__).with_name("smoke.json").read_text())


def sketch(task):
    return parse(f"def {task[0]} {task[1]} effects pure body ?")


def cases(d):
    yield from itertools.product(*[EDGES if t == "u32" else [False, True] for t in d.types])
    rng = random.Random(3017)
    for _ in range(256):
        yield tuple(
            rng.getrandbits(32) if t == "u32" else bool(rng.getrandbits(1)) for t in d.types
        )


def judge(d):
    for i, inputs in enumerate(cases(d), 1):
        want = ORACLES[d.name](*inputs)
        try:
            got = run(d, inputs)
        except Fault as e:
            return {"outcome": e.code, "inputs": inputs, "checked": i}
        if type(got) is not type(want) or got != want:
            return {"outcome": "wrong", "inputs": inputs, "checked": i, "want": want, "got": got}
    return {"outcome": "pass", "checked": i}


def grade(task, answer):
    try:
        d = sketch(task).put(answer.strip())
    except Fault as e:
        return {"outcome": e.code, "stage": "edit", "error": e.json()}
    return {"stage": "behavior", **judge(d)}
