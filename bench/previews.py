"""Six examples from the old and new programs alone. No target behavior is available."""

import itertools
from random import Random

from axiom.core import BOUNDS, Fault
from axiom.evaluate import evaluate, run

METHODS = ("corners", "uniform", "spread", "changes", "contrast", "neighbors")
LIMIT = 6
CAPACITY = 256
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


def sample(old, new, method):
    if old.interface != new.interface or old.params != new.params or old.holes or new.holes:
        raise Fault("usage", expected="complete definitions with the same signature")
    if (
        len(old.params) > 4
        or sum(1 for e in (old.pre, old.post, old.body, new.body) for _ in e.walk()) > 512
    ):
        raise Fault("limit", resource="preview size")
    possible = uniform(old.types) if method == "uniform" else probes(old, new)
    cap = LIMIT if method in ("corners", "uniform") else CAPACITY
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


def bucket(v, ty):
    if ty == "bool":
        return v
    lo, hi = bounds(ty)
    if v in (lo, hi, -1, 0, 1):
        return v
    return "positive" if v > 0 else "negative"


def direction(pair):
    old, new = pair
    return (new > old) - (new < old)


def features(xs, outputs, d, *, contrast):
    facts = {(i, bucket(x, d.types[i])) for i, x in enumerate(xs)}
    for i, j in itertools.combinations(range(len(xs)), 2):
        if d.types[i] == d.types[j]:
            facts.add((i, j, direction((xs[i], xs[j]))))
    if contrast:
        facts.add(("direction", direction(outputs)))
        facts.update((k, bucket(v, d.ret)) for k, v in zip(("old", "new"), outputs, strict=True))
    return facts


def simple(xs):
    return -sum(abs(x) for x in xs), tuple(-v for v in xs)


def transition(rows):
    seen = []
    for xs, pair in rows.items():
        for i, x in enumerate(xs):
            y = True if type(x) is bool else x + 1
            near = (*xs[:i], y, *xs[i + 1 :])
            if near in rows and direction(pair) != direction(rows[near]):
                seen.append((xs, near))
    if not seen:
        return []
    return list(max(seen, key=lambda p: simple(p[0] + p[1])))


def pick(d, rows, method):
    if method in ("corners", "uniform"):
        return list(rows)[:LIMIT]
    contrast = method in ("contrast", "neighbors")
    candidates = {x: features(x, v, d, contrast=contrast) for x, v in rows.items()}
    picks = transition(rows) if method == "neighbors" else []
    covered = set()
    statuses = set()

    def record(x):
        covered.update(candidates.pop(x))
        statuses.add(bool(direction(rows[x])))

    for x in picks:
        record(x)
    while candidates and len(picks) < LIMIT:

        def score(x):
            changed = bool(direction(rows[x]))
            return (
                contrast and changed not in statuses,
                (method == "changes" or (contrast and not picks)) and changed,
                len(candidates[x] - covered),
                simple(x),
            )

        best = max(candidates, key=score)
        picks.append(best)
        record(best)
    return picks


def preview(old, new, method):
    if method not in METHODS:
        raise ValueError("unknown preview")
    rows = sample(old, new, method)
    return dict(observed=len(rows), examples=[(x, *rows[x]) for x in pick(old, rows, method)])


def display(names, examples):
    header = "Checked outcomes. Compare with the request.\n(" + ", ".join(names) + ") old -> edit"
    return "\n".join(
        [header, *["(" + ", ".join(map(str, x)) + f") {a} -> {b}" for x, a, b in examples]]
    )
