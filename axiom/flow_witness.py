"""An optional fast path for finding (only) existential rule witnesses."""

from .core import Fault
from .verify import Budget, z


class Witnesses:
    """Probe small integer inputs to mixed integer/bit-vector operations.

    Only a model satisfying the exact original query can skip the full
    solver. In particular, an unsatisfiable probe says nothing about a
    rule's feasibility or the validity of any other proof obligation.
    """

    reuse = True

    def __init__(self, budget):
        self.budget = budget
        self.bridges = {}
        self.tables = {}
        self.probes = self.hits = 0
        self.model = None
        self.refuted = 0

    def summary(self):
        return dict(
            probes=self.probes,
            confirmed=self.hits,
            fallbacks=self.probes - self.hits,
            refuted=self.refuted,
        )

    def prepare(self, original):
        for bits, x in self.bridges.items():
            if bits not in self.tables:
                width = bits.size()
                value = z.BitVecVal(0, width)
                for i in range(1, 4):
                    value = z.If(x == i, z.BitVecVal(i, width), value)
                self.tables[bits] = (value, z.Or(*(x == i for i in range(4))))
        restricted = z.substitute(original, *((b, v) for b, (v, _) in self.tables.items()))
        if restricted.eq(original):
            return None
        return (restricted, *(bound for _, bound in self.tables.values()))

    def try_small(self, *terms):
        original = z.And(*terms)
        query = self.prepare(original)
        if query is None:
            return None
        remaining = self.budget.timeout_ms - self.budget.elapsed_ms
        duration = min(75, int(remaining / 4))
        if duration < 1:
            return None
        short = Budget(duration)
        self.probes += 1
        try:
            model = short.query(*query)
        except Fault as e:
            if e.code not in ("timeout", "solver_unknown"):
                raise
            return None
        finally:
            self.budget.calls += short.calls
        # Treat even a successful model as an untrusted guess. Check domain,
        # guards, original conversions, and (in search) the candidate binding.
        if model is not None and z.is_true(model.eval(original, model_completion=True)):
            self.hits += 1
            return model
        return None

    def exists(self, *terms):
        self.model = None
        found = self.try_small(*terms) if self.bridges else None
        if found is None:
            found = self.budget.query(*terms)
        if self.reuse:
            self.model = found
        return found is not None

    def possible_failure(self, domain, goal):
        # A satisfying assignment for the current rule is useful exactly once.
        # It can expose a false postcondition. It can never confirm a true one.
        model, self.model = self.model, None
        if model is not None and z.is_true(
            model.eval(z.And(domain, z.Not(goal)), model_completion=True)
        ):
            return model
        return None
