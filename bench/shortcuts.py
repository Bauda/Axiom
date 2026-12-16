"""Cost of requesting rare output witnesses before fitting. Development controls."""

from axiom.defaults import Configured, Fallback
from axiom.neighbors import Conditional, Direct
from axiom.verify import z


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
