"""Old-program probes and a sequential control for the 051 development comparison."""

from itertools import product

from axiom.components import MAX_TESTS
from axiom.core import Fault
from axiom.defaults import STEPS, Configured, Fallback
from axiom.evaluate import evaluate
from axiom.module_relation import Relation
from axiom.verify import Budget, Encoder, domain, z

from .default_controls import Edges, Quantified

PROBE_MS = 250


class Seek(Configured):
    """Ask the verified old graph about an output without seeing any new call."""

    probe_budget = Budget

    def ask(self, obs, enc, *conditions):
        budget = self.probe_budget(min(PROBE_MS, self.remaining()))
        try:
            model = budget.query(*conditions)
            if model is not None:
                return enc.concrete(model, enc.x)
        except Fault as e:
            if e.code not in ("timeout", "solver_unknown"):
                raise
            obs.stats["probe_unknown"] = obs.stats.get("probe_unknown", 0) + 1
        finally:
            obs.stats["probe_queries"] = obs.stats.get("probe_queries", 0) + budget.calls
            self.proof_calls += budget.calls
        return None

    def add_probe(self, obs, xs):
        if xs in obs.rows:
            return
        if obs.stats["probes"] >= STEPS or len(obs.rows) >= MAX_TESTS:
            raise Fault("limit", resource="probe")
        obs.stats["probes"] += 1
        obs.add(xs)

    def candidates(self, obs):
        if self.wanted(obs):
            graph = self.before
            enc = Encoder(obs.goal)
            rel = Relation(graph, graph, self.remaining(), "callers")
            given = rel.expression(enc, obs.goal.pre, enc.x)
            old = rel.expand(graph, obs.old, enc.x, enc, {})
            self.propose(obs, enc, rel, z.And(enc.domain, given), old)
        yield from super().candidates(obs)


class Missing(Seek):
    def wanted(self, obs):
        return len(set(obs.rows.values())) == 1

    def propose(self, obs, enc, rel, given, old):
        first = next(iter(obs.rows))
        expected = obs.rows[first]
        xs = self.ask(obs, enc, given, old != expected)
        if xs is None:
            return
        self.add_probe(obs, xs)
        if obs.rows[xs] == expected:
            raise Fault("replay_mismatch", "missing result")
        if len(first) == 2:
            for a, b in product((first, xs), repeat=2):
                v = (a[0], b[1])
                if evaluate(obs.goal.pre, v, "pre"):
                    self.add_probe(obs, v)
        obs.adjacent()


class Adjacent(Seek):
    probe = False

    def wanted(self, obs):
        return any(t != "bool" for t in obs.goal.types)

    def propose(self, obs, enc, rel, given, old):
        for i, t in enumerate(obs.goal.types):
            if t == "bool":
                continue
            plus = (*enc.x[:i], enc.x[i] + 1, *enc.x[i + 1 :])
            right = rel.expand(self.before, obs.old, plus, enc, {})
            valid = rel.expression(enc, obs.goal.pre, plus)
            terms = [given, domain(plus[i], t), valid, old != right]
            blocked = set()
            for _ in range(2):
                xs = self.ask(obs, enc, *terms)
                if xs is None:
                    break
                ys = (*xs[:i], xs[i] + 1, *xs[i + 1 :])
                self.add_probe(obs, xs)
                self.add_probe(obs, ys)
                a, b = obs.rows[xs], obs.rows[ys]
                if a == b or (a, b) in blocked:
                    raise Fault("replay_mismatch", "adjacent results")
                blocked.add((a, b))
                obs.stats["boundaries"] += 1
                terms.append(z.Or(old != a, right != b))


METHODS = {
    "edges": Edges,
    "boundary": Configured,
    "quantified": Quantified,
    "fallback": Fallback,
    "missing": Missing,
    "adjacent": Adjacent,
}
