"""Old-program probes and a sequential control for the 051 development comparison."""

from itertools import product

from axiom.core import Fault
from axiom.defaults import Configured, Fallback
from axiom.evaluate import evaluate
from axiom.neighbors import Adjacent, Seek

from .default_controls import Edges, Quantified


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


METHODS = {
    "edges": Edges,
    "boundary": Configured,
    "quantified": Quantified,
    "fallback": Fallback,
    "missing": Missing,
    "adjacent": Adjacent,
}
