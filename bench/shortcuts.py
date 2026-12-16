"""Cost of requesting rare output witnesses before fitting. Development controls."""

from axiom.core import Fault
from axiom.defaults import Configured, Fallback
from axiom.verify import Budget, z

from .window_controls import Adjacent


class Early(Fallback):
    """Reverse the fallback order when no observed value differs."""

    def candidates(self, obs):
        if self.restart_at is None:
            self.early = len(set(obs.rows.values())) == 1
        self.probe = (self.restart_at is None) != self.early
        if self.probe and self.early:
            obs.adjacent()
        yield from super().candidates(obs)

    def constraints(self, formula, obs):
        terms = Configured.constraints(self, formula, obs)
        if not self.probe:
            terms.append(z.ForAll(formula.enc.x, z.Implies(formula.given, formula.claim)))
        return terms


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


METHODS = {"fallback": Fallback, "early": Early, "default": Conditional, "direct": Direct}


def decision(reports):
    """Apply the registered two-host rule. Keep every failure in both denominators."""
    winners = {}
    for method in METHODS:
        if method == "fallback":
            continue
        total = 0.0
        for report in reports:
            a, b = report[method], report["fallback"]
            time = a["seconds"] / b["seconds"]
            if not set(a["failures"]) <= set(b["failures"]) or not (
                time <= 0.75 or (a["proposals"] <= 0.70 * b["proposals"] and time <= 1.10)
            ):
                break
            total += a["seconds"]
        else:
            winners[method] = total
    if not winners:
        return "fallback"
    best = min(winners, key=winners.get)
    return "early" if winners.get("early", float("inf")) <= winners[best] * 1.10 else best
