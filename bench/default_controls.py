"""Comparable non-production strategies for the configured migration study."""

import itertools
from collections import deque

from axiom.components import MAX_TERMS
from axiom.core import BOUNDS, Fault
from axiom.defaults import Configured, Constraint, shapes
from axiom.evaluate import evaluate
from axiom.verify import z


def source_numbers(graph, name):
    """Integer literals and evaluable closed expressions in the reachable old source."""
    visited = set()

    def visit(key):
        if key in visited:
            return
        visited.add(key)
        unit = graph.units[key]
        for expr in (
            unit.body,
            unit.signature.pre,
            unit.signature.post,
            *(x for step in unit.steps for x in step.args),
        ):
            for _, term in expr.walk():
                if term.ty == "bool" or any(e.op == "var" for _, e in term.walk()):
                    continue
                try:
                    yield evaluate(term, ())
                except Fault:
                    continue
        for child in unit.dependencies:
            yield from visit(child)

    return list(dict.fromkeys(visit(name)))[:64]


def numbers(source, obs):
    pool = dict.fromkeys([*source, 0, 1, -1])
    for xs, v in obs.rows.items():
        for k in (*xs, v):
            if type(k) is int:
                pool[k] = None
    base = list(pool)
    for k in base:
        pool[k - 1] = pool[k + 1] = None
    # A single arithmetic step, including the sign of the truncated quotient.
    for a, b in itertools.product(base, repeat=2):
        for v in (a + b, a - b, a * b):
            pool[v] = None
        if b:
            q = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
            pool[q] = pool[a - q * b] = None
    for v in list(pool):
        pool[v - 1] = pool[v + 1] = None
    return list(pool)


def options(values, t):
    if t == "bool":
        return False, True
    a, b = BOUNDS[t]
    return tuple(dict.fromkeys([*(v for v in values if a <= v <= b), a, b]))


def arguments(axes):
    if len(axes) == 1:
        for x in axes[0]:
            yield (x,)
        return
    a, b = axes
    # Diagonals avoid starving the second coordinate under the work limit.
    for rank in range(len(a) + len(b) - 1):
        for i in range(max(0, rank + 1 - len(b)), min(rank + 1, len(a))):
            yield a[i], b[rank - i]


class Mined(Configured):
    probe = False

    def candidates(self, obs):
        stats = obs.stats
        source = source_numbers(self.before, obs.old)
        calls = list(shapes(self, obs.goal))
        stats["shapes"] = len(calls)
        seen = set()
        while True:
            self.remaining()
            possible = numbers(source, obs)
            axes = {t: options(possible, t) for t in {t for s in calls for t in s.types}}
            pending = deque((s, arguments([axes[t] for t in s.types])) for s in calls)
            while pending:
                self.remaining()
                shape, it = pending.popleft()
                settings = next(it, None)
                if settings is None:
                    continue
                pending.append((shape, it))
                if (shape, settings) in seen:
                    continue
                if len(seen) >= MAX_TERMS:
                    raise Fault("limit", resource="settings enumeration")
                seen.add((shape, settings))
                stats["examined"] += 1
                if all(self.matches(shape, settings, x, y, stats) for x, y in obs.rows.items()):
                    count = len(obs.rows)
                    yield shape, settings, Constraint(self, obs, shape)
                    if len(obs.rows) > count:
                        break
            else:
                return


class Edges(Mined):
    probe = True


class Fit(Configured):
    probe = False


class Quantified(Fit):
    def constraints(self, formula, obs):
        # The examples are redundant but can guide the choice of constants.
        return [
            *super().constraints(formula, obs),
            z.ForAll(formula.enc.x, z.Implies(formula.given, formula.claim)),
        ]


STRATEGIES = {
    "mined": Mined,
    "edges": Edges,
    "quantified": Quantified,
    "fit": Fit,
    "boundary": Configured,
}
