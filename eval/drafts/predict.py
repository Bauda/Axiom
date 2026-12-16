"""Predict changes on perturbed public examples, without target code or grades."""

import itertools
from fractions import Fraction

from axiom.core import BOUNDS, Fault
from axiom.flow_runtime import Rejected, indices, invariant, transition
from axiom.guard_patch import numbers, tokens
from axiom.policy import Trace

MAX_POINTS = 384
MAX_TRIES = 3072
METHODS = ("direct", "first", "gate", "overlap", "cautious", "combined")


def anchors(flow, histories):
    result = {}
    for history in histories:
        active = Trace(flow)
        for frame, _ in history:
            step = active.step(frame)
            result[step.event + step.before] = None
    return tuple(result)


def variations(flow, row, digits):
    # The source values are already typed. Preserve text metadata and change
    # only a real event parameter or a cell in an otherwise admissible row.
    fields = flow.event + flow.cells
    hints = [x for x in row if type(x) is int]
    for i, (_, ty) in enumerate(fields):
        if len(flow.inputs) <= i < len(flow.event):
            continue
        old = row[i]
        if ty == "bool":
            yield [(i, not old)]
            continue
        low, high = BOUNDS[ty]
        values = (old - 1, old + 1, 0, 1, 2, *digits, *hints, high)
        yield [(i, v) for v in dict.fromkeys(values) if low <= v <= high and v != old]


def interleave(sequences):
    for line in itertools.zip_longest(*sequences):
        yield from (v for v in line if v is not None)


def variants(flow, row, digits, width):
    variations_by_field = tuple(variations(flow, row, digits))
    # Cross the first four values of each distinct pair, with every field pair
    # getting one opportunity before any gets the next.
    edits = ([(v,) for v in group] for group in variations_by_field)
    if width == 2:
        edits = (
            itertools.product(a[:4], b[:4])
            for a, b in itertools.combinations(variations_by_field, 2)
        )
    for changes in interleave(edits):
        new = list(row)
        for i, v in changes:
            new[i] = v
        yield tuple(new)


def points(flow, histories, request):
    rows = anchors(flow, histories)
    digits = numbers(tokens(request))
    boundary = len(flow.event)
    pool = {}
    examined = 0
    for width in (0, 1, 2):
        series = rows if not width else interleave(variants(flow, r, digits, width) for r in rows)
        for row in series:
            if examined >= MAX_TRIES:
                return list(pool.values())
            examined += 1
            if row in pool:
                continue
            ev, cells = row[:boundary], row[boundary:]
            try:
                indices(flow, ev)
                invariant(flow, cells, "old")
            except Rejected:
                continue
            pool[row] = ev, cells
            if len(pool) == MAX_POINTS:
                return list(pool.values())
    return list(pool.values())


def predictions(flow, scenarios, *, tolerate=False):
    for ev, cells in scenarios:
        try:
            yield transition(flow, ev, cells)[:2]
        except (Fault, Rejected) as e:
            if not tolerate or (
                isinstance(e, Fault) and e.code not in ("overflow", "shift_range", "zero_divisor")
            ):
                raise
            yield None


def evidence(old, alternatives, draft):
    if any(len(r) != len(old) for r in [*alternatives, draft]):
        raise ValueError("unmatched scenarios")
    terms = []
    for option in alternatives:
        shared = union = 0
        for before, want, answer in zip(old, draft, option, strict=True):
            if want is None:
                continue
            shared += int(answer == want != before)
            union += int(want != before or answer != before)
        terms.append((shared, union))
    best = winner(terms)
    wins = losses = 0
    if best > 1:
        for want, first, alt in zip(draft, alternatives[0], alternatives[best - 1], strict=True):
            if want is not None and first != alt:
                wins += int(want == alt)
                losses += int(want == first)
    return terms, wins, losses


def winner(terms):
    if not terms:
        return 0
    scores = [Fraction(a, b or 1) for a, b in terms]
    return scores.index(max(scores)) + 1


def select(terms, wins, losses, passed):
    """Use -1 for the model, 0 to abstain and 1..6 for a menu item."""
    choice = winner(terms)
    first = int(bool(terms))
    reliable = choice > 1 and wins >= max(2, 2 * losses) and terms[choice - 1][0] >= 2
    cautious = choice if reliable else first
    return dict(
        direct=-1,
        first=first,
        gate=-1 if passed else first,
        overlap=choice,
        cautious=cautious,
        combined=-1 if passed else cautious,
    )
