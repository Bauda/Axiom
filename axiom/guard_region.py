"""Factor the effects of changing a single guard through one symbolic boolean.

This is an advisory search filter. Editing, compilation and execution retain
the normal full verifier. Nothing here issues a publication proof.
"""

from .core import Fault
from .flow_runtime import Rejected, transition
from .flow_verify import Proof
from .policy import change_guard
from .verify import z


class Region(Proof):
    """Use only with a freshly verified, immutable source in the same search."""

    def __init__(self, base, target, budget):
        super().__init__(base, budget, [])
        self.target = target
        self.switch = z.Bool("policy_switch")
        self.entry = None
        self.safe = []
        self.visits = []
        self.bad_rows = []
        self.verify()
        if self.entry is None or len(self.visits) != len(base.rules) - target:
            raise Fault("inconsistent", "policy")
        # No writes or observable effects are possible before a rule is
        # selected. Only a different guard value can change downstream safety.
        self.hazard = z.simplify(
            z.And(self.entry, self.switch != self.original, z.Not(z.And(*self.safe)))
        )

    def decision(self, i, rule, scope, path):
        original = super().decision(i, rule, scope, path)
        if i != self.target:
            return original
        self.entry, self.context, self.original = path, scope, original
        return self.switch

    def prove(self, at, kind, goal):
        # The prefix is unchanged and already proved. Retain the suffix
        # obligations using the very same paths as the ordinary verifier.
        if self.entry is not None:
            self.safe.append(goal)

    def feasible(self, at, take):
        if self.entry is not None:
            self.visits.append(take)

    def replay_bad(self, f, event, cells):
        try:
            transition(f, event, cells)
        except (Fault, Rejected):
            return True
        return False

    def screen(self, f):
        guard = f.rules[self.target].guard
        if change_guard(self.flow, self.target, guard) != f:
            raise Fault("inconsistent", "scope")
        for event, cells in self.bad_rows:
            if self.replay_bad(f, event, cells):
                return "unsafe"
        proposed = self.enc.expr(guard, self.context, "when", self.entry)
        guards = [g.condition for g in self.enc.goals]
        self.enc.goals.clear()
        choose = self.switch == proposed
        # New predicate expressions need their own safety proof even when
        # they produce the old truth value on every defined input.
        unsafe = z.Or(self.hazard, *(z.Not(g) for g in guards))
        witness = self.budget.query(self.domain, choose, unsafe)
        if witness is not None:
            event = self.enc.concrete(witness, self.event)
            cells = self.enc.concrete(witness, self.cells)
            if not self.replay_bad(f, event, cells):
                raise Fault("replay_mismatch", "policy")
            self.bad_rows.append((event, cells))
            return "unsafe"
        for visit in self.visits:
            if self.budget.query(self.domain, choose, visit) is None:
                return "vacuous"
        return "screened"
