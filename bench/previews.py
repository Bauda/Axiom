"""Alternative input selection policies for the 057 comparison."""

import itertools

from axiom.preview import LIMIT, bounds, sample
from axiom.preview import display as display

METHODS = ("corners", "uniform", "spread", "changes", "contrast", "neighbors")
CAPACITY = 256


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
    cap = LIMIT if method in ("corners", "uniform") else CAPACITY
    rows = sample(old, new, cap=cap, randomized=method == "uniform")
    return dict(observed=len(rows), examples=[(x, *rows[x]) for x in pick(old, rows, method)])
