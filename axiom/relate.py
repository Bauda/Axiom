"""Check a relation between two independently verified definitions."""

from dataclasses import replace

from .core import TRUE, Definition, Expr, Fault, digest
from .evaluate import evaluate, run
from .parse import parse_expr
from .verify import Budget, Encoder, verify, z


def compare(before: Definition, after: Definition, except_if="false", timeout_ms=3000):
    """Prove agreement outside an explicitly permitted change. No cache is consulted."""
    if before.interface != after.interface:
        return {
            "status": "unsupported",
            "code": "interface_change",
            "before": before.interface,
            "after": after.interface,
        }
    allowed = parse_expr(except_if, before.params, "bool")
    predicate = replace(before, ret="bool", post=TRUE, body=allowed)
    verified = {}
    for role, definition in (("before", before), ("after", after), ("exception", predicate)):
        result = verify(definition, timeout_ms)
        if result["status"] != "proved":
            return {
                "status": "unsupported",
                "code": "unverified_operand",
                "side": role,
                "detail": result,
            }
        verified[role] = result["key"]
    evidence = {
        "key": digest("relation", [verified, timeout_ms]),
        "proofs": verified,
        "scope": "common precondition outside exception",
        "except": allowed.text(before.names),
    }
    try:
        budget = Budget(timeout_ms)
        encoder = Encoder(before)
        env = encoder.x
        pre = encoder.expr(before.pre, env, "pre")
        skip = encoder.expr(allowed, env, "except")
        a = encoder.expr(before.body, env, "before")
        b = encoder.expr(after.body, env, "after")
        if budget.query(encoder.domain, pre, z.Not(skip)) is None:
            return {**evidence, "status": "refuted", "code": "vacuous"}
        model = budget.query(encoder.domain, pre, z.Not(skip), a != b)
        if model is None:
            return {**evidence, "status": "proved", "solver_calls": budget.calls}
        values = encoder.concrete(model, env)
        old, new = run(before, values), run(after, values)
        if old == new or evaluate(allowed, values):
            return {**evidence, "status": "inconsistent", "code": "replay_mismatch"}
        return {
            **evidence,
            "status": "refuted",
            "code": "behavior_change",
            "replayed": True,
            "witness": dict(zip(before.names, values, strict=True)),
            "before": old,
            "after": new,
        }
    except Fault as e:
        if e.code in ("timeout", "solver_unknown"):
            return {**evidence, "status": "unknown", **e.json()}
        return {**evidence, "status": "inconsistent", "code": "replay_mismatch"}
    except z.Z3Exception:
        return {**evidence, "status": "unknown", "code": "solver_error"}


def reduce_modulo(e: Expr):
    """Propose a cheaper residue of an unsigned sum. Requires an external equivalence proof."""
    node = replace(e, args=tuple(reduce_modulo(a) for a in e.args))
    if node.op != "mod" or node.ty not in ("u8", "u32"):
        return node
    inner, modulus = node.args
    if inner.op != "add" or modulus.op != "lit" or modulus.value == 0:
        return node
    terms = []
    for a in inner.args:
        if a.op != "mod" or a.args[1] != modulus:
            return node
        terms.append(Expr("to_i64", "i64", (a.args[0],)))
    total = Expr("add", "i64", tuple(terms))
    reduced = Expr("mod", "i64", (total, replace(modulus, ty="i64")))
    return Expr("to_" + node.ty, node.ty, (reduced,))


def optimize(d):
    body = reduce_modulo(d.body)
    if body == d.body:
        return d, None
    try:
        candidate = d.put(body.text(d.names))
    except Fault:
        return d, None
    # Inference can change the type of literal-only subtrees. Require exact agreement.
    if candidate.body != body:
        return d, None
    relation = compare(d, candidate, timeout_ms=500)
    if relation["status"] == "inconsistent":
        raise Fault("inconsistent", detail=relation)
    if relation["status"] != "proved":
        return d, None
    return candidate, relation["key"]
