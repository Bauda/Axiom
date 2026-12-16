"""Six examples from the old and new programs alone. No target behavior is available."""

import itertools
from random import Random

from .core import BOUNDS, Fault
from .evaluate import evaluate, run

LIMIT = 6
MAX_BYTES = 512
MAX_TRIES = 2048
RANDOM_SEED = 571017


def bounds(t):
    return (False, True) if t == "bool" else BOUNDS[t]


def corners(types):
    low, high = zip(*(bounds(t) for t in types), strict=True) if types else ((), ())
    zero = tuple(False if t == "bool" else 0 for t in types)
    one = tuple(True if t == "bool" else 1 for t in types)
    yield zero
    yield high
    yield low
    for values in (high, low, one):
        for i, v in enumerate(values):
            yield (*zero[:i], v, *zero[i + 1 :])
    yield one


def uniform(types):
    rng = Random(RANDOM_SEED)
    for _ in range(MAX_TRIES):
        yield tuple(
            bool(rng.randrange(2)) if t == "bool" else rng.randint(*bounds(t)) for t in types
        )


def landmarks(old, new):
    values = [0, 1, -1]
    for e in (old.pre, old.body, new.body, old.post):
        for _, n in e.walk():
            if n.op == "lit" and type(n.value) is int:
                values.extend((n.value, n.value - 1, n.value + 1))
    values.extend([2, 3, 7, 8, 15, 16, 31, 32, 63, 64, 127, 128, 254])
    return list(dict.fromkeys(values))[:64]


def probes(old, new):
    types = old.types
    yield from corners(types)
    if sum({"bool": 1, "u8": 8, "u32": 32, "i64": 64}[t] for t in types) <= 8:
        yield from itertools.product(*((False, True) if t == "bool" else range(256) for t in types))
        return
    anchors = landmarks(old, new)

    def coordinate(ty, x):
        if ty == "bool":
            return bool(x % 2)
        lo, hi = bounds(ty)
        return min(hi, max(lo, x))

    def nearby():
        for x in anchors:
            for delta in (0, -1, 1):
                yield tuple(coordinate(t, x + delta * i) for i, t in enumerate(types))
        for low in (0, 1, -1):
            for x in anchors:
                for idx in range(len(types)):
                    yield tuple(coordinate(t, x if i == idx else low) for i, t in enumerate(types))

    samples = uniform(types)
    for i, x in enumerate(nearby()):
        yield x
        if not i % 3:
            yield next(samples)
    yield from samples


def sample(old, new, *, cap=LIMIT, randomized=False):
    if old.interface != new.interface or old.params != new.params or old.holes or new.holes:
        raise Fault("usage", expected="complete definitions with the same signature")
    if (
        len(old.params) > 4
        or sum(1 for e in (old.pre, old.post, old.body, new.body) for _ in e.walk()) > 512
    ):
        raise Fault("limit", resource="preview size")
    possible = uniform(old.types) if randomized else probes(old, new)
    seen = set()
    rows = {}
    count = 1
    for ty in old.types:
        lo, hi = bounds(ty)
        count *= hi - lo + 1
    for xs in itertools.islice(possible, MAX_TRIES):
        if xs in seen:
            continue
        seen.add(xs)
        if evaluate(old.pre, xs, "pre"):
            rows[xs] = (run(old, xs), run(new, xs))
        if len(rows) >= cap or len(seen) == count:
            break
    return rows


def display(names, examples):
    header = "Checked outcomes. Compare with the request.\n(" + ", ".join(names) + ") old -> edit"
    return "\n".join(
        [header, *["(" + ", ".join(map(str, x)) + f") {a} -> {b}" for x, a, b in examples]]
    )


def outcomes(original, edit):
    """Bound the extra display separately, keeping whole rows and their labels."""
    try:
        rows = sample(original, edit)
    except Fault as problem:
        if problem.code != "limit":
            raise
        return "Preview size limit reached. Equivalence is unknown."
    if not rows:
        return "No legal input found in this sample. Equivalence is unknown."
    examples = [(x, *pair) for x, pair in rows.items()]
    while examples:
        text = display(edit.names, examples)
        if len(text.encode("utf-8")) <= MAX_BYTES:
            return text
        examples.pop()
    return "Preview text limit reached. Equivalence is unknown."
