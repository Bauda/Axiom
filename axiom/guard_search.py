"""Explore one existing decision. Return re-parsed, tested and screened suggestions."""

from collections import Counter
from dataclasses import dataclass

from .core import Fault
from .flow import Flow, names, parse_flow
from .flow_relation import differ, semantics
from .flow_runtime import Machine, transition
from .flow_verify import Proof, verify_flow
from .guard_edits import neighborhood, pretty, scoped
from .guard_region import Region
from .policy import change_guard, consistent, opportunities, possible
from .verify import Budget, z

MAX_EDITS = 4096
MAX_PROOFS = 24


@dataclass(frozen=True)
class Suggestion:
    flow: Flow
    rule: int
    operation: str
    proof: str | None

    def summary(self):
        r = self.flow.rules[self.rule]
        fields = names(self.flow.scope)
        return {
            "id": self.flow.identity,
            "proof": self.proof,
            "status": "proved" if self.proof else "screened",
            "rule": r.name,
            "display": pretty(r.guard, fields),
            "when": "@" + r.guard.text(fields),
            "operation": self.operation,
        }


class Classes:
    """Compare freshly checked alternatives on a shared interface.

    A difference can depend on an unreachable row or abstract text metadata.
    Never present symbolic rows as observed histories.
    """

    def __init__(self, base, budget):
        self.p = Proof(base, budget, [])
        self.members = []
        self.probes = []
        self.interface = base.interface

    def contains(self, f):
        if f.interface != self.interface:
            raise Fault("inconsistent", "interface")
        p = self.p
        current = semantics(p.enc, f, p.event, p.cells)
        for previous, other in self.members:
            if any(
                transition(f, ev, cells)[:2] != transition(previous, ev, cells)[:2]
                for ev, cells in self.probes
            ):
                continue
            different = z.Or(
                differ(current.outputs, other.outputs), differ(current.cells, other.cells)
            )
            m = p.budget.query(
                p.domain, current.invariant, current.requires, current.in_range, different
            )
            if m is None:
                return True
            event, rows = p.enc.concrete(m, p.event), p.enc.concrete(m, p.cells)
            if transition(f, event, rows)[:2] == transition(previous, event, rows)[:2]:
                raise Fault("replay_mismatch", "policy")
            self.probes.append((event, rows))
        self.members.append((f, current))
        return False


def fits(flow, examples):
    for history in examples:
        machine = Machine(flow)
        for frame, expected in history:
            if machine.apply(frame) != expected:
                return False
    return True


def ranked(flow, locations, request, counts, *, specialize=False, budget=None):
    pool = {}
    for i in locations:
        edits = (
            scoped(flow, i, request, locations[i]) if specialize else neighborhood(flow, i, request)
        )
        for alt in edits:
            if budget and budget.elapsed_ms >= budget.timeout_ms:
                raise Fault("timeout")
            if counts["examined"] >= MAX_EDITS:
                counts["truncated"] += 1
                break
            counts["examined"] += 1
            if alt.expr == flow.rules[i].guard:
                continue
            key = (i, alt.expr)
            if key not in pool or pool[key].price > alt.price:
                pool[key] = alt
    labels = names(flow.scope)
    order = sorted(pool, key=lambda x: (pool[x].price, x[0], x[1].text(labels)))
    for i, expr in order:
        if budget and budget.elapsed_ms >= budget.timeout_ms:
            raise Fault("timeout")
        counts["screened"] += 1
        if not possible(expr, locations[i]):
            continue
        counts["eligible"] += 1
        yield i, pool[i, expr]


def search(
    flow,
    examples,
    request="",
    *,
    limit=6,
    timeout_ms=10000,
    screen=True,
    specialize=True,
    variant="ground",
):
    budget = Budget(timeout_ms)
    counts = Counter()
    choices = []
    baseline = verify_flow(flow, timeout_ms)
    if baseline["status"] != "proved":
        raise Fault("unverified", "policy", detail=baseline)
    counts["verification_queries"] = baseline["solver_calls"]
    locations = opportunities(flow, examples)
    groups = Classes(flow, budget)
    regions = {}
    stopped = "exhausted"
    try:
        if variant == "current" or not specialize:
            choices_by_price = ranked(
                flow, locations, request, counts, specialize=specialize, budget=budget
            )
        else:
            from .guard_patch import ranked_exceptions

            choices_by_price = ranked_exceptions(
                flow, locations, request, counts, examples, budget, variant, regions
            )
        for i, alt in choices_by_price:
            if budget.elapsed_ms >= timeout_ms:
                stopped = "timeout"
                break
            proposal = change_guard(flow, i, alt.expr)
            if not consistent(proposal, examples):
                continue
            counts["consistent"] += 1
            try:
                rebuilt = parse_flow(proposal.source())
            except Fault:
                counts["unrepresentable"] += 1
                continue
            if rebuilt != proposal or rebuilt.interface != flow.interface:
                counts["unrepresentable"] += 1
                continue
            counts["checks"] += 1
            if screen:
                before = budget.calls
                if i not in regions:
                    regions[i] = Region(flow, i, budget)
                outcome = regions[i].screen(rebuilt)
                counts["region_queries"] += budget.calls - before
                key = None
            else:
                proof = verify_flow(rebuilt, max(0, int(timeout_ms - budget.elapsed_ms)))
                counts["verification_queries"] += proof["solver_calls"]
                if proof["status"] == "inconsistent":
                    raise Fault("replay_mismatch", "policy")
                outcome = proof["status"]
                key = proof["key"]
            if outcome in ("proved", "screened"):
                if not fits(rebuilt, examples):
                    raise Fault("inconsistent", "policy")
                if not groups.contains(rebuilt):
                    choices.append(Suggestion(rebuilt, i, alt.operation, key))
                    if len(choices) >= limit:
                        stopped = "menu"
                        break
                else:
                    counts["equivalent"] += 1
            else:
                counts[outcome] += 1
            if counts["checks"] >= MAX_PROOFS:
                stopped = "attempts"
                break
    except Fault as e:
        if e.code not in ("timeout", "solver_unknown"):
            raise
        stopped = e.code
    except z.Z3Exception as e:
        raise Fault("solver_error", "policy") from e
    return choices, {
        "locations": [flow.rules[i].name for i in locations],
        "elapsed_ms": budget.elapsed_ms,
        "search_queries": budget.calls,
        "stopped": stopped,
        **counts,
    }
