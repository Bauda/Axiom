"""Inductive comparison for ordered row machines and explicitly defaulted schema extensions."""

from dataclasses import dataclass

from . import VERSION
from .core import BOUNDS, Fault, digest
from .evaluate import evaluate
from .flow import MAX_FRAME, Flow, expression, names
from .flow_runtime import Rejected, decode, indices, sample_frame, transition
from .flow_verify import Proof, verify_flow
from .verify import Budget, z


def layout(f):
    return [(t.name, t.rows, t.fields) for t in f.tables]


def subset(left, right):
    return set(left) <= set(right)


@dataclass(frozen=True)
class Adapter:
    old: Flow
    new: Flow
    defaults: tuple = ()

    def __post_init__(self):
        a, b = self.old, self.new
        if not (
            a.text == b.text
            and a.effects == b.effects
            and layout(a) == layout(b)
            and subset(a.inputs, b.inputs)
            and subset(a.outputs, b.outputs)
        ):
            raise Fault("flow_schema", "layout")
        extras = dict(set(b.inputs) - set(a.inputs))
        if set(dict(self.defaults)) != extras.keys() or len(extras) != len(self.defaults):
            raise Fault("flow_schema", "defaults", expected=extras)
        for k, v in self.defaults:
            t = extras[k]
            if (t == "bool" and type(v) is not bool) or (
                t != "bool" and (type(v) is not int or not 0 <= v <= BOUNDS[t][1])
            ):
                raise Fault("input", k, expected=t)
        size = len(str(a.schema)) + sum(1 + {"bool": 1, "u8": 3, "u32": 10}[t] for _, t in a.inputs)
        extra = (
            len(str(b.schema))
            - len(str(a.schema))
            + sum(1 + len(str(int(v))) for k, v in self.defaults)
        )
        if extra > 0 and size + extra + (a.text + 1 if a.text else 0) > MAX_FRAME:
            raise Fault("flow_schema", "frame", expected="all translated frames fit")

    @property
    def output_order(self):
        return tuple(names(self.new.outputs).index(n) for n, _ in self.old.outputs)

    def inputs(self, event, symbolic=False):
        values = dict(zip(names(self.old.event), event, strict=True))
        for k, v in self.defaults:
            values[k] = (z.BoolVal(v) if type(v) is bool else z.IntVal(v)) if symbolic else v
        return tuple(values[n] for n, _ in self.new.event)

    def translate(self, frame):
        event = self.inputs(decode(self.old, frame))
        pieces = [
            str(self.new.schema).encode(),
            *(str(int(x)).encode() for x in event[: len(self.new.inputs)]),
        ]
        if self.new.text:
            pieces.append(frame.rsplit(b"\t", 1)[1])
        return b"\t".join(pieces)

    def project(self, values):
        return tuple(values[i] for i in self.output_order)


def observe(flow, event, rows):
    try:
        selected = indices(flow, event)
        changed, answer, rule = transition(flow, event, rows)
        return {"keys": selected, "cells": changed, "outputs": answer, "rule": rule}
    except Rejected as e:
        return {"rejected": e.status}


@dataclass(frozen=True)
class Model:
    requires: object
    keys: tuple
    in_range: object
    invariant: object
    cells: tuple
    outputs: tuple


def select(test, left, right):
    return tuple(x if z.eq(x, y) else z.If(test, x, y) for x, y in zip(left, right, strict=True))


def semantics(enc, flow, event, rows):
    """Both flows must have fresh inductive proofs before these terms are used.

    The verifier already checked the guards of reachable expressions. SMT terms
    for inactive paths are totalized and never compared outside their path.
    """

    def term(e, env):
        v = enc.expr(e, env, "relation")
        enc.goals.clear()
        return v

    req = term(flow.requires, event)
    keys = tuple(term(t.key, event) for t in flow.tables)
    bounds = z.And(*(k < t.rows for k, t in zip(keys, flow.tables, strict=True)))
    inv = []
    offset = 0
    for t in flow.tables:
        stop = offset + len(t.fields)
        inv.append(term(t.invariant, rows[offset:stop]))
        offset = stop
    env = event + rows
    for _, expr in flow.lets:
        env += (term(expr, env),)
    # Start with the required literal-True fallback. Earlier rules take precedence.
    result = None
    for r in reversed(flow.rules):
        cells = list(rows)
        for pos, e in r.writes:
            cells[pos] = term(e, env)
        updated = tuple(cells)
        emitted = tuple(term(e, env + updated) for e in r.emits)
        if result is None:
            result = (updated, emitted)
        else:
            guard = term(r.guard, env)
            result = select(guard, updated, result[0]), select(guard, emitted, result[1])
    return Model(req, keys, bounds, z.And(*inv), *result)


def differ(a, b):
    return z.Or(*(x != y for x, y in zip(a, b, strict=True) if not z.eq(x, y)))


def mismatch(a, b, adapter):
    return z.Or(
        a.requires != b.requires,
        z.And(a.requires, b.requires, a.in_range != b.in_range),
        z.And(
            a.requires,
            b.requires,
            a.in_range,
            b.in_range,
            z.Or(
                differ(a.keys, b.keys),
                differ(a.cells, b.cells),
                differ(a.outputs, adapter.project(b.outputs)),
            ),
        ),
    )


def feasible(proof, condition, side):
    flow = proof.flow
    if not flow.text:
        if proof.budget.query(proof.domain, condition) is None:
            raise Fault("vacuous", side)
        return
    # Constrain metadata to a known actual string for the existence check.
    meta = decode(flow, sample_frame(flow))[-3:]
    fixed = [x == v for x, v in zip(proof.event[-3:], meta, strict=True)]
    m = proof.budget.query(proof.domain, condition, *fixed)
    if m is None:
        if proof.budget.query(proof.domain, condition) is None:
            raise Fault("vacuous", side)
        raise Fault("flow_sample", side)
    event = proof.enc.concrete(m, proof.event)
    length = len(str(flow.schema)) + sum(1 + len(str(int(x))) for x in event[:-3]) + 1 + meta[0]
    if length > MAX_FRAME:
        raise Fault("flow_sample", side)


def compare_flows(adapter, except_if=None, timeout_ms=10000):
    a, b = adapter.old, adapter.new
    skip = (
        expression(except_if or "False", a.inputs, "bool", "except")
        if except_if is not None
        else None
    )
    proofs = {}
    calls = 0
    budget = Budget(timeout_ms)
    for side, f in (("before", a), ("after", b)):
        q = verify_flow(f, timeout_ms)
        calls += q["solver_calls"]
        if q["status"] != "proved":
            return {
                "status": "unsupported",
                "code": "unverified_operand",
                "side": side,
                "detail": q,
            }
        proofs[side] = q["key"]
    policy = None if skip is None else skip.key()
    identity = digest("flow-relation-v1", [proofs, adapter.defaults, policy, VERSION, timeout_ms])
    # Each side and the relation receive independent budgets, as in scalar comparison.
    relation = Budget(timeout_ms)

    def finish(status, **details):
        return {
            "status": status,
            "before_id": a.identity,
            "after_id": b.identity,
            "proofs": proofs,
            "key": identity,
            "defaults": dict(adapter.defaults),
            "except": except_if,
            "scope": "equal invariant rows, projected legacy events outside exception",
            "ms": budget.elapsed_ms,
            "solver_calls": calls + relation.calls,
            "timeout_ms_each": timeout_ms,
            **details,
        }

    try:
        p = Proof(a, relation, [])
        omitted = z.BoolVal(False)
        if skip is not None:
            omitted = p.enc.expr(skip, p.event, "except")
            for g in p.enc.goals:
                m = relation.query(p.domain, z.Not(g.condition))
                if m is not None:
                    event = p.enc.concrete(m, p.event)
                    try:
                        evaluate(skip, event, "except")
                    except Fault as e:
                        if e.code == g.code and e.at == g.path:
                            return finish(
                                "refuted", **e.json(), witness=p.witness(m), replayed=True
                            )
                    raise Fault("replay_mismatch", "except")
            p.enc.goals.clear()
        left = semantics(p.enc, a, p.event, p.cells)
        right = semantics(p.enc, b, adapter.inputs(p.event, True), p.cells)
        keep = z.Not(omitted)
        admitted = z.And(left.requires, left.in_range)
        if skip is not None:
            feasible(p, z.And(admitted, keep), "preserved")
            feasible(p, z.And(admitted, omitted), "except")
        change = z.simplify(mismatch(left, right, adapter))
        model = relation.query(p.domain, keep, left.invariant, right.invariant, change)
        if model is None:
            return finish("proved")
        event = p.enc.concrete(model, p.event)
        rows = p.enc.concrete(model, p.cells)
        before = observe(a, event, rows)
        after = observe(b, adapter.inputs(event), rows)
        if skip is not None and evaluate(skip, event, "except"):
            raise Fault("replay_mismatch", "except")
        different = before.get("rejected") != after.get("rejected")
        if "rejected" not in before and "rejected" not in after:
            different = (
                before["keys"] != after["keys"]
                or before["cells"] != after["cells"]
                or before["outputs"] != adapter.project(after["outputs"])
            )
        if not different:
            raise Fault("replay_mismatch", "relation")
        return finish(
            "refuted",
            code="behavior_change",
            replayed=True,
            reachable="unknown",
            witness=p.witness(model),
            before=before,
            after=after,
        )
    except Fault as e:
        if e.code in ("timeout", "solver_unknown", "flow_sample"):
            return finish("unknown", **e.json())
        if e.code == "vacuous":
            return finish("refuted", **e.json())
        return finish("inconsistent", code="replay_mismatch")
    except z.Z3Exception:
        return finish("unknown", code="solver_error")
