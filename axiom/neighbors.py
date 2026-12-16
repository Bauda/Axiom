"""Ask the original module for neighboring inputs with different results.

These optional queries add observations to the first fit. All final proofs use
the normal verifier, independent of the tactic and any missing observations.
"""

from .components import MAX_TESTS
from .core import Fault
from .defaults import STEPS, Configured, Fallback
from .module_relation import Relation
from .verify import Budget, Encoder, domain, z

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


class Advisory(Budget):
    """Direct SMT only on optional probes. Never used to authorize an edit."""

    def query(self, *terms):
        solver = z.Tactic("smt").solver()
        remaining = int(self.timeout_ms - self.elapsed_ms)
        if remaining <= 0:
            raise Fault("timeout")
        solver.set(timeout=remaining, random_seed=0)
        solver.add(*terms)
        self.calls += 1
        status = solver.check()
        if status == z.unknown:
            reason = solver.reason_unknown()
            raise Fault("timeout" if reason == "timeout" else "solver_unknown", reason=reason)
        return solver.model() if status == z.sat else None


class Conditional(Adjacent, Fallback):
    """Query the old graph on a constant seed set, never on a restart."""

    def wanted(self, obs):
        # Both sets of counters exist even if no probes are needed.
        obs.stats.update(probe_queries=0, probe_unknown=0)
        return self.restart_at is None and len(set(obs.rows.values())) == 1 and super().wanted(obs)


class Direct(Conditional):
    probe_budget = Advisory
