"""Bounded repair with an explicit preservation policy. Proposals are untrusted."""

from dataclasses import replace

from . import VERSION
from .core import BITS, BOUNDS, TRUE, Definition, Expr, Fault, digest
from .evaluate import evaluate, inputs, run
from .parse import MAX_BYTES, parse
from .verify import Budget, Encoder, variable, verify, word, z


def zero(ty):
    return Expr("lit", ty, value=False if ty == "bool" else 0)


def predicate(op, *args):
    return Expr(op, "bool", args)


def conjunction(a, b):
    return b if a == TRUE else predicate("and", a, b)


def occurs(e, index):
    return any(n.op == "var" and n.value == index for _, n in e.walk())


def isolate(lhs, rhs, index):
    """Move a single result term to the left. Never used as proof."""
    while True:
        if lhs.op == "var" and lhs.value == index:
            return rhs
        if lhs.op == "int":
            lhs = lhs.args[0]
        elif lhs.op == "not":
            lhs, rhs = lhs.args[0], predicate("not", rhs)
        elif lhs.op in ("add", "sub", "mul"):
            a, b = lhs.args
            if occurs(b, index):
                if occurs(a, index):
                    return None
                if lhs.op == "sub":
                    lhs, rhs = b, Expr("sub", rhs.ty, (a, rhs))
                    continue
                a, b = b, a
            op = {"add": "sub", "sub": "add", "mul": "div"}[lhs.op]
            lhs, rhs = a, Expr(op, rhs.ty, (rhs, b))
        else:
            return None


def clauses(e, index, active=TRUE, *, direct=False):
    """Extract guard-value pairs. Logical implications and piecewise equations are common."""
    if e.op == "eq":
        a, b = e.args
        if occurs(b, index):
            a, b = b, a
        if occurs(b, index):
            return
        if direct and a.op == "int":
            a = a.args[0]
        if direct and a.op != "var":
            return
        value = isolate(a, b, index)
        if value is not None:
            yield active, value
    elif direct:
        return
    elif e.op == "if" and not occurs(e.args[0], index):
        c, yes, no = e.args
        yield from clauses(yes, index, conjunction(active, c))
        yield from clauses(no, index, conjunction(active, predicate("not", c)))
    elif e.op == "and":
        for child in e.args:
            yield from clauses(child, index, active)
    elif e.op == "or":
        a, b = e.args
        if occurs(a, index):
            a, b = b, a
        if not occurs(a, index):
            test = a.args[0] if a.op == "not" else predicate("not", a)
            yield from clauses(b, index, conjunction(active, test))
    elif e.op in ("var", "not"):
        value = isolate(e, TRUE, index)
        if value is not None:
            yield active, value


def bounded(s):
    if len(s) > MAX_BYTES:
        raise Fault("limit", resource="synthesized body")
    return s


def lower(e, names, mode):
    if e.op in ("lit", "var"):
        return e.text(names)
    args = [lower(a, names, mode) for a in e.args]
    if e.op == "int":
        return args[0] if mode == "narrow" else "to_i64 " + args[0]
    if mode == "capped" and e.op in ("lt", "le", "gt", "ge", "eq", "ne"):
        for i, term in enumerate(e.args):
            limit = e.args[1 - i]
            if limit.op == "int":
                limit = limit.args[0]
            if term.op != "mul" or term.ty != "int" or limit.op != "lit":
                continue
            k = limit.value
            if k >= 0 and (k + 1) ** 2 < 2**63:
                # For natural factors, once either one exceeds k, only a zero
                # partner can make their product <= k. Recheck the whole relation.
                a, b = (lower(t, names, "floor") for t in term.args)
                args[i] = bounded(f"mul min {a} {k + 1} min {b} {k + 1}")
    v = bounded(" ".join([e.op, *args]))
    if mode in ("floor", "capped") and e.ty == "int" and e.op in ("div", "mod"):
        a, b = args
        adjust = f"and ne mod {a} {b} 0 ne lt {a} 0 lt {b} 0"
        corrected = f"sub {v} 1" if e.op == "div" else f"add {v} {b}"
        v = bounded(f"if {adjust} {corrected} {v}")
    return v


def plug(e, index, value):
    if e.op == "var" and e.value == index:
        return value
    return replace(e, args=tuple(plug(a, index, value) for a in e.args))


def boundaries(e, index):
    """Try a tight integer bound in either direction. Equality is never assumed."""
    if e.op == "and":
        for a in e.args:
            yield from boundaries(a, index)
    if e.op not in ("le", "ge", "lt", "gt"):
        return
    a, b = e.args
    if e.op in ("ge", "gt"):
        a, b = b, a
    strict = e.op in ("lt", "gt")
    if occurs(a, index) and not occurs(b, index):
        bound = Expr("sub", b.ty, (b, Expr("lit", b.ty, value=1))) if strict else b
        term = isolate(a, bound, index)
    elif occurs(b, index) and not occurs(a, index):
        bound = Expr("add", a.ty, (a, Expr("lit", a.ty, value=1))) if strict else a
        term = isolate(b, bound, index)
    else:
        return
    if term is not None:
        yield term


def proposals(d, old=None, strategy="full"):
    """Small, deterministic search. No access to examples, answers or model output."""
    default = (old.body if old else zero(d.ret)).text(d.names)
    if old:
        yield "reuse", default
    index = len(d.params)
    rules = list(clauses(d.post, index, direct=strategy in ("narrow", "direct")))
    if 0 < len(rules) <= 32:
        yield from lower_rules(d, rules, default, strategy, "")
    if strategy == "full":
        if d.ret == "bool":
            # A legal previous output takes precedence over either new choice.
            term = plug(d.post, index, TRUE)
            if old:
                term = Expr("if", "bool", (plug(d.post, index, old.body), old.body, term))
            yield from lower_rules(d, [(TRUE, term)], default, strategy, "boolean-")
        else:
            for term in list(boundaries(d.post, index))[:4]:
                yield from lower_rules(d, [(TRUE, term)], default, strategy, "bound-")


def lower_rules(d, rules, default, strategy, prefix):
    modes = ("narrow",) if strategy == "narrow" else ("narrow", "wide", "floor")
    if strategy == "full":
        modes += ("capped",)
    for mode in modes:
        try:
            body = default
            for condition, term in reversed(rules):
                value = lower(term, d.names, mode)
                if term.ty == "int" and mode != "narrow":
                    value = "to_" + d.ret + " " + value
                if condition == TRUE:
                    body = value
                else:
                    test = lower(condition, d.names, mode)
                    body = bounded(f"if {test} {value} {body}")
            yield prefix + mode, body
        except Fault as e:
            if e.code != "limit":
                raise


def accepts(d, values, result):
    try:
        return evaluate(d.post, (*values, result), "post")
    except Fault as e:
        if e.code not in ("overflow", "zero_divisor", "shift_range"):
            raise
        return False


def equation_shape(e, index):
    """Choose a query, never a proof. A false positive only adds a solver call."""
    if e.op == "and":
        return any(equation_shape(n, index) for n in e.args)
    if e.op == "if" and not occurs(e.args[0], index):
        return all(equation_shape(n, index) for n in e.args[1:])
    if e.op == "eq":
        for side, other in (e.args, e.args[::-1]):
            if side.op == "int":
                side = side.args[0]
            if side.op == "var" and side.value == index and not occurs(other, index):
                return True
    return False


def reuse_witness(d, old):
    """Refute a redundant proposal cheaply. No successful result relies on these samples."""
    neutral = tuple(False if t == "bool" else 0 for t in d.types)
    one = tuple(True if t == "bool" else 1 for t in d.types)
    high = tuple(True if t == "bool" else BOUNDS[t][1] for t in d.types)
    low = tuple(False if t == "bool" else BOUNDS[t][0] for t in d.types)
    samples = [neutral, one, high, low]
    for i, t in enumerate(d.types):
        if t == "bool":
            samples.append((*neutral[:i], True, *neutral[i + 1 :]))
    for values in dict.fromkeys(samples):
        if not evaluate(d.pre, values, "pre"):
            continue
        result = run(old, values)
        if not accepts(d, values, result):
            return {"witness": dict(zip(d.names, values, strict=True)), "original": result}
    return None


def solve(d: Definition, old: Definition | None = None, *, timeout_ms=3000, strategy="full"):
    """Return one verified proposal only if the requested policy is unambiguous."""
    if d.body.op != "?" or strategy not in ("narrow", "direct", "rules", "full"):
        raise Fault("usage", expected="a single body hole and a supported synthesis policy")
    if old and (d.types, d.ret, d.pre) != (old.types, old.ret, old.pre):
        raise Fault("domain_change")
    if z is None:
        return {"status": "unsupported", "code": "solver_missing"}
    budget = Budget(timeout_ms)
    tried = []
    proof_calls = 0
    evidence = {
        "goal": d.interface,
        "preserve": old.identity if old else None,
        "version": VERSION,
        "solver": z.get_version_string(),
        "policy": "keep-every-legal-output-v1" if old else "unique-v1",
        "timeout_ms": timeout_ms,
        "strategy": strategy,
    }

    def finish(status, **fields):
        return {
            "status": status,
            **fields,
            "inputs": evidence,
            "key": digest("synthesis", [evidence, fields.get("id")]),
            "tried": tried,
            "solver_calls": budget.calls + proof_calls,
            "ms": budget.elapsed_ms,
        }

    def check(definition):
        nonlocal proof_calls
        result = verify(definition, max(0, int(timeout_ms - budget.elapsed_ms)))
        proof_calls += result["solver_calls"]
        return result

    # Check entry safety and non-vacuity before using preconditions as assumptions.
    entry = check(old or replace(d, post=TRUE, body=zero(d.ret)))
    if entry["status"] != "proved":
        return finish(
            entry["status"], code=entry["code"], at="base" if old else "domain", detail=entry
        )
    try:
        enc = Encoder(d)
        pre = enc.expr(d.pre, enc.x, "pre")
        given = z.And(enc.domain, pre)
        a, b = variable("alternative_a", d.ret), variable("alternative_b", d.ret)
        valid = enc.contract(d, a)
        second = enc.contract(d, b)

        def distinct(lhs, rhs):
            # Only called under two checked result domains. At that width
            # conversion is injective, including the unsigned high bit.
            if d.ret in ("u8", "u32") and any(n.op in BITS for _, n in d.post.walk()):
                width = BOUNDS[d.ret][1].bit_length()
                return word(lhs, width) != word(rhs, width)
            return lhs != rhs

        # For an exact edit first ask a stronger question, independent of the
        # previous code. Two different legal outputs would refute uniqueness.
        # If UNSAT, a legal previous result must equal any verified proposal.
        independent = not old or equation_shape(d.post, len(d.params))
        if independent:
            ambiguous = budget.query(given, valid, second, distinct(a, b))
            if ambiguous is not None and old:
                independent = False
        if not independent:
            prior = enc.expr(old.body, enc.x, "prior")
            keep = enc.contract(d, prior)
            ambiguous = budget.query(given, z.Not(keep), valid, second, distinct(a, b))
        if ambiguous is not None:
            xs = enc.concrete(ambiguous, enc.x)
            pair = enc.concrete(ambiguous, (a, b))
            inputs(d, xs)
            if (
                not evaluate(d.pre, xs, "pre")
                or pair[0] == pair[1]
                or not all(accepts(d, xs, r) for r in pair)
                or (old and accepts(d, xs, run(old, xs)))
            ):
                return finish("inconsistent", code="replay_mismatch")
            return finish(
                "refuted",
                code="ambiguous",
                witness=dict(zip(d.names, xs, strict=True)),
                alternatives=pair,
                replayed=True,
            )
        seen = set()
        for mode, body in proposals(d, old, strategy):
            if body in seen:
                continue
            seen.add(body)
            record = {"mode": mode}
            tried.append(record)
            try:
                candidate = d.put(body)
                if parse(candidate.source()) != candidate:
                    return finish("inconsistent", code="roundtrip")
            except Fault as e:
                record["code"] = e.code
                continue
            if old and mode == "reuse" and candidate.body == old.body:
                failure = reuse_witness(d, old)
                if failure is not None:
                    record.update(status="refuted", code="postcondition", replayed=True, **failure)
                    continue
            result = check(candidate)
            record.update({"status": result["status"], "ms": result["ms"], "proof": result["key"]})
            if result["status"] != "proved":
                record["code"] = result["code"]
                if result["status"] in ("unknown", "inconsistent", "unsupported"):
                    return finish(result["status"], code=result["code"], detail=result)
                continue
            if old and not independent:
                new = enc.expr(candidate.body, enc.x, "candidate")
                diff = budget.query(given, keep, distinct(new, prior))
                if diff is not None:
                    xs = enc.concrete(diff, enc.x)
                    original = run(old, xs)
                    if original == run(candidate, xs) or not accepts(d, xs, original):
                        return finish("inconsistent", code="replay_mismatch")
                    record.update(
                        status="refuted",
                        code="unnecessary_change",
                        witness=dict(zip(d.names, xs, strict=True)),
                    )
                    continue
            return finish(
                "proved",
                source=candidate.source(),
                id=candidate.identity,
                proof=result["key"],
                entry=entry["key"],
                uniqueness="independent" if independent else "preserve",
                mode=mode,
            )
        # A failed search is not a proof of impossibility. Demand an admitted input
        # on which no result of the declared type can make the postcondition true.
        impossible = budget.query(given, z.ForAll([a], z.Not(valid)))
        if impossible is not None:
            xs = enc.concrete(impossible, enc.x)
            fixed = [x == v for x, v in zip(enc.x, xs, strict=True)]
            if not evaluate(d.pre, xs, "pre") or budget.query(given, *fixed, valid) is not None:
                return finish("inconsistent", code="replay_mismatch")
            small = d.ret in ("bool", "u8")
            if small and any(
                accepts(d, xs, v) for v in ((False, True) if d.ret == "bool" else range(256))
            ):
                return finish("inconsistent", code="replay_mismatch")
            return finish(
                "refuted",
                code="impossible_at",
                witness=dict(zip(d.names, xs, strict=True)),
                replayed=small,
            )
        return finish("unsupported", code="search_exhausted")
    except Fault as e:
        if e.code in ("timeout", "solver_unknown"):
            return finish("unknown", **e.json())
        return finish("inconsistent", code="replay_mismatch", detail=e.json())
    except z.Z3Exception:
        return finish("unknown", code="solver_error")
