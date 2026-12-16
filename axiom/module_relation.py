"""Extensional equality of entry points in freshly verified closed modules."""

from dataclasses import dataclass

from . import VERSION
from .core import Fault, digest
from .evaluate import evaluate
from .modular import Engine
from .modules import execute
from .verify import Budget, Encoder, z

CALLS = 2048
NODES = 65536
TIMEOUT = 5000


@dataclass(frozen=True)
class Difference:
    args: tuple
    before: int | bool
    after: int | bool


class Relation:
    """Used only after a successful complete check of both pinned graphs."""

    def __init__(self, left, right, timeout_ms, method):
        if method not in ("inline", "callers"):
            raise ValueError("relation method")
        self.before = left
        self.after = right
        self.method = method
        self.pairs = {}
        self.budget = Budget(timeout_ms)
        self.counts = dict(
            expanded=0, nodes=0, hits=0, identical=0, congruence=0, queries=0, replays=0, lifted=0
        )

    def remaining(self):
        if self.budget.elapsed_ms >= self.budget.timeout_ms:
            raise Fault("timeout", "module relation")

    def expression(self, enc, expr, env):
        self.counts["nodes"] += sum(1 for _ in expr.walk())
        if self.counts["nodes"] > NODES:
            raise Fault("limit", resource="module relation expressions")
        value = enc.expr(expr, env, "relation")
        # Each modular proof already established these obligations, on the
        # exact precondition of every reachable call. Do not silently narrow
        # the relation by assuming a guard in the comparison itself.
        enc.goals.clear()
        return value

    def expand(self, m, name, inputs, enc, memo):
        self.remaining()
        key = (m.linked[name], inputs)
        if key in memo:
            self.counts["hits"] += 1
            return memo[key]
        u = m.units[name]
        if u.tail:
            raise Fault("unsupported", name, reason="tail group needs matching implementations")
        if self.counts["expanded"] >= CALLS:
            raise Fault("limit", resource="module relation expansion")
        self.counts["expanded"] += 1
        env = inputs
        for step in u.steps:
            args = tuple(self.expression(enc, e, env) for e in step.args)
            value = self.expand(m, step.target, args, enc, memo)
            env = (*env, value)
        memo[key] = self.expression(enc, u.body, env)
        return memo[key]

    def replay(self, a, b, args):
        self.remaining()
        left = self.before.units[a].signature
        if not evaluate(left.pre, args, "pre"):
            return None
        self.counts["replays"] += 1
        x = execute(self.before, args, a)
        y = execute(self.after, args, b)
        self.remaining()
        return Difference(args, x, y) if x != y else None

    def inline(self, a, b):
        d = self.before.units[a].signature
        enc = Encoder(d)
        pre = self.expression(enc, d.pre, enc.x)
        memo = {}
        before = self.expand(self.before, a, enc.x, enc, memo)
        after = self.expand(self.after, b, enc.x, enc, memo)
        self.counts["queries"] += 1
        model = self.budget.query(enc.domain, pre, before != after)
        if model is None:
            return None
        witness = self.replay(a, b, enc.concrete(model, enc.x))
        if witness is None:
            raise Fault("replay_mismatch", "module relation")
        return witness

    def compare(self, a, b):
        self.remaining()
        key = (a, b)
        if key not in self.pairs:
            if self.before.units[a].signature.interface != self.after.units[b].signature.interface:
                raise Fault("interface_change")
            self.pairs[key] = self.check(a, b)
        return self.pairs[key]

    def check(self, a, b):
        if self.method == "inline":
            return self.inline(a, b)
        if self.before.linked[a] == self.after.linked[b]:
            self.counts["identical"] += 1
            return None
        left, right = self.before.groups[a], self.after.groups[b]
        if len(left) != len(right) or any(
            self.before.units[x].identity != self.after.units[y].identity
            for x, y in zip(left, right, strict=True)
        ):
            return self.inline(a, b)
        # Each identical local decision has the same evaluated arguments
        # whenever the results of its earlier calls agree. For tail cycles
        # this invariant spans corresponding members in successor order.
        for x, y in zip(left, right, strict=True):
            for old, new in zip(
                self.before.units[x].dependencies, self.after.units[y].dependencies, strict=True
            ):
                diff = self.compare(old, new)
                if diff is None:
                    continue
                # A child witness is a guess about a caller, never evidence
                # of a change until both actual executions disagree here.
                if self.before.units[a].signature.types == self.before.units[old].signature.types:
                    found = self.replay(a, b, diff.args)
                    if found is not None:
                        self.counts["lifted"] += 1
                        return found
                return self.inline(a, b)
        self.counts["congruence"] += 1
        return None

    def run(self, a, b):
        try:
            diff = self.compare(a, b)
            self.remaining()
            if diff is None:
                return dict(status="proved")
            return dict(
                status="refuted",
                code="behavior_change",
                replayed=True,
                witness=dict(zip(self.before.units[a].signature.names, diff.args, strict=True)),
                before=diff.before,
                after=diff.after,
            )
        except Fault as e:
            if e.code in ("timeout", "solver_unknown", "limit"):
                return dict(status="unknown", **e.json())
            if e.code in ("interface_change", "unsupported"):
                return dict(status="unsupported", **e.json())
            return dict(status="inconsistent", code="replay_mismatch", detail=e.json())
        except z.Z3Exception:
            return dict(status="unknown", code="solver_error")


def _checked(left, right, *, method, timeout_ms):
    relation = Relation(left, right, timeout_ms, method)
    result = relation.run(left.entry, right.entry)
    return {
        **result,
        "work": relation.counts,
        "solver_calls": relation.budget.calls,
        "ms": relation.budget.elapsed_ms,
    }


def compare_modules(left, right, *, method="callers", timeout_ms=TIMEOUT):
    """Public checker. It has no argument for a saved proof, cache or active assumption."""
    proofs = {}
    for role, module in (("before", left), ("after", right)):
        verified = Engine().verify(module)
        if verified["status"] != "proved":
            return dict(
                status="unsupported",
                code="unverified_operand",
                side=role,
                detail={k: v for k, v in verified.items() if k != "proofs"},
            )
        proofs[role] = {k: verified[k] for k in ("key", "ms", "solver_calls", "snapshot", "linked")}
    key = digest(
        "module-relation-v1",
        [
            VERSION,
            proofs["before"]["key"],
            proofs["after"]["key"],
            method,
            timeout_ms,
            CALLS,
            NODES,
        ],
    )
    return dict(
        **_checked(left, right, method=method, timeout_ms=timeout_ms),
        key=key,
        proofs=proofs,
        entries=[left.entry, right.entry],
        timeout_ms=timeout_ms,
        scope="entry results on all inputs admitted by the unchanged interface",
    )
