"""Inductive row proofs on every type-correct input. No reachability assumptions on keys."""

from . import VERSION
from .core import TRUE, Definition, Fault, digest
from .evaluate import evaluate
from .flow import names
from .flow_runtime import FNV_OFFSET, Rejected, decode, indices, sample_frame, transition, zero
from .flow_witness import Witnesses
from .verify import Budget, Encoder, z


def check_counterexample(flow, event, cells, at, kind):
    try:
        if at.startswith("old/"):
            index = int(at.split("/")[2])
            start = sum(len(t.fields) for t in flow.tables[:index])
            table = flow.tables[index]
            evaluate(
                table.invariant,
                cells[start : start + len(table.fields)],
                f"old/table/{index}/invariant",
            )
        else:
            indices(flow, event)
            transition(flow, event, cells)
    except Rejected as e:
        return (e.status, e.at) == ({"invariant": 16, "postcondition": 17}.get(kind), at)
    except Fault as e:
        return (e.code, e.at) == (kind, at)
    return False


class Proof:
    def __init__(self, flow, budget, items):
        self.flow = flow
        self.budget = budget
        self.items = items
        self.params = flow.event + flow.cells
        self.enc = Encoder(Definition("step", self.params, "bool", TRUE, TRUE, TRUE))
        self.witnesses = Witnesses(budget)
        self.enc.bridges = self.witnesses.bridges
        self.domain = self.enc.domain
        n = len(flow.event)
        self.event = self.enc.x[:n]
        self.cells = self.enc.x[n:]
        if flow.text:
            length, chars, h = self.event[-3:]
            self.domain = z.And(
                self.domain,
                length <= flow.text,
                chars <= length,
                length <= 4 * chars,
                z.Implies(length == 0, h == FNV_OFFSET),
            )

    def witness(self, m):
        values = self.enc.concrete(m, self.enc.x)
        return dict(zip(names(self.params), values, strict=True))

    def prove(self, at, kind, goal):
        item = {"at": at, "kind": kind, "status": "unknown"}
        self.items.append(item)
        if kind == "postcondition":
            trial = self.witnesses.possible_failure(self.domain, goal)
            if trial is not None and check_counterexample(
                self.flow,
                self.enc.concrete(trial, self.event),
                self.enc.concrete(trial, self.cells),
                at,
                kind,
            ):
                self.witnesses.refuted += 1
                item["status"] = "refuted"
                raise Fault(
                    kind, at, witness=self.witness(trial), replayed=True, reachable="unknown"
                )
        model = self.budget.query(self.domain, z.Not(goal))
        if model is not None:
            event = self.enc.concrete(model, self.event)
            cells = self.enc.concrete(model, self.cells)
            item["status"] = "refuted"
            if not check_counterexample(self.flow, event, cells, at, kind):
                item["status"] = "inconsistent"
                raise Fault("replay_mismatch", at, kind=kind)
            raise Fault(kind, at, witness=self.witness(model), replayed=True, reachable="unknown")
        item["status"] = "proved"

    def term(self, expression, env, at, path=True):
        result = self.enc.expr(expression, env, at, path)
        for goal in self.enc.goals:
            self.prove(goal.path, goal.code, goal.condition)
            self.items[-1]["op"] = goal.op
        self.enc.goals.clear()
        return result

    def rows(self, cells, prefix, path=True):
        start = 0
        facts = []
        for i, t in enumerate(self.flow.tables):
            name = f"{prefix}/table/{i}/invariant"
            end = start + len(t.fields)
            fact = self.term(t.invariant, cells[start:end], name, path)
            if prefix != "old":
                self.prove(name, "invariant", z.Implies(path, fact))
            facts.append(fact)
            start = end
        return z.And(*facts)

    def decision(self, i, rule, scope, path):
        return self.term(rule.guard, scope, f"rule/{i}/when", path)

    def feasible(self, at, take):
        viable = self.witnesses.exists(self.domain, take)
        self.items.append(
            {
                "at": at,
                "kind": "abstract_feasibility",
                "status": "proved" if viable else "refuted",
            }
        )
        if not viable:
            raise Fault("vacuous", at)

    def verify(self):
        flow = self.flow
        initial = tuple(x for t in flow.tables for x in zero(t))
        invariant = self.rows(self.cells, "old")
        for i, t in enumerate(flow.tables):
            at = f"initial/table/{i}/invariant"
            valid = evaluate(t.invariant, zero(t), at)
            self.items.append(
                {"at": at, "kind": "initial", "status": "proved" if valid else "refuted"}
            )
            if not valid:
                raise Fault(
                    "invariant",
                    at,
                    witness=dict(zip(names(t.fields), zero(t), strict=True)),
                    replayed=True,
                )
        allowed = self.term(flow.requires, self.event, "requires")
        path = allowed
        for i, t in enumerate(flow.tables):
            at = f"table/{i}/key"
            key = self.term(t.key, self.event, at, path)
            bound = key < t.rows
            m = self.budget.query(self.domain, path, z.Not(bound))
            proof = {"at": at, "kind": "bounds", "status": "proved" if m is None else "guarded"}
            if m is not None:
                proof["witness"] = self.witness(m)
            self.items.append(proof)
            path = z.And(path, bound)
        # A concrete, admitted frame at the actual initial state proves non-vacuity.
        try:
            event = decode(flow, sample_frame(flow))
            indices(flow, event)
        except Rejected as e:
            raise Fault("flow_sample", "sample", reason=e.status) from e
        self.items.append({"at": "sample", "kind": "nonempty", "status": "proved"})
        path = z.And(path, invariant)
        scope = self.event + self.cells
        for i, (_, expr) in enumerate(flow.lets):
            scope += (self.term(expr, scope, f"let/{i}", path),)
        for i, rule in enumerate(flow.rules):
            at = f"rule/{i}"
            guard = self.decision(i, rule, scope, path)
            take = z.And(path, guard)
            self.feasible(at, take)
            updated = list(self.cells)
            for pos, expr in rule.writes:
                updated[pos] = self.term(expr, scope, at + "/set/" + flow.cells[pos][0], take)
            self.rows(updated, at, take)
            new = scope + tuple(updated)
            out = tuple(
                self.term(e, new, at + "/emit/" + name, take)
                for e, (name, _) in zip(rule.emits, flow.outputs, strict=True)
            )
            post = self.term(flow.ensures, new + out, at + "/ensures", take)
            self.prove(at + "/ensures", "postcondition", z.Implies(take, post))
            path = z.And(path, z.Not(guard))
        try:
            _, out, branch = transition(flow, event, initial)
            return {"rule": branch, "values": out}
        except (Rejected, Fault) as e:
            raise Fault("replay_mismatch", "sample") from e


def verify_flow(flow, timeout_ms=10000):
    budget = Budget(timeout_ms)
    items = []
    solver = z.get_version_string() if z else None
    key = digest("flow-proof-v4", [flow.identity, flow.sample, VERSION, solver, timeout_ms])

    proof = None

    def finish(status, **kwargs):
        return {
            "status": status,
            "key": key,
            "solver": solver,
            "solver_calls": budget.calls,
            "witness_search": proof.witnesses.summary() if proof is not None else None,
            "ms": budget.elapsed_ms,
            "timeout_ms": timeout_ms,
            "scope": "one transition for every typed event and invariant row, plus zero initialization",
            "assumptions": [
                "trusted frame decoder and exclusive state",
                "bounds checked before access",
                "text represented by length, scalar count and unconstrained nonempty hash",
            ],
            "obligations": items,
            "fallback": None,
            **kwargs,
        }

    if z is None:
        return finish("unsupported", code="solver_missing")
    try:
        proof = Proof(flow, budget, items)
        sample = proof.verify()
        return finish("proved", sample=sample)
    except Fault as e:
        status = "refuted"
        if e.code == "replay_mismatch":
            status = "inconsistent"
        elif e.code in ("timeout", "solver_unknown", "flow_sample"):
            status = "unknown"
        return finish(status, **e.json())
    except z.Z3Exception:
        return finish("unknown", code="solver_error")
