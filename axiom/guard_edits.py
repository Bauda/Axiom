"""A bounded neighborhood of typed policy predicates for repair by example."""

import re
from collections import defaultdict
from dataclasses import dataclass, replace

from .core import BOUNDS, LOGIC, ORDER, Expr
from .flow import names

COMPARE = (*ORDER, "eq", "ne")
SYMBOLS = {
    "lt": "<",
    "le": "<=",
    "gt": ">",
    "ge": ">=",
    "eq": "==",
    "ne": "!=",
    "add": "+",
    "sub": "-",
    "mul": "*",
    "div": "//",
    "mod": "%",
    "band": "&",
    "bor": "|",
    "bxor": "^",
    "shl": "<<",
    "shr": ">>",
    "and": "and",
    "or": "or",
}


def pretty(expr, labels):
    """Familiar display only. Always publish the actual typed prefix term."""
    op = expr.op
    if op == "var":
        return labels[expr.value]
    if op == "lit":
        return str(expr.value)
    args = [pretty(child, labels) for child in expr.args]
    if op in SYMBOLS:
        return f"({args[0]} {SYMBOLS[op]} {args[1]})"
    if op == "not":
        return f"(not {args[0]})"
    if op == "if":
        return f"({args[1]} if {args[0]} else {args[2]})"
    return f"{op}({', '.join(args)})"


def tokens(request):
    return set(re.findall(r"[a-z][a-z0-9_]*|[0-9]{1,10}\b", request.lower()))


def touch(e, labels, words):
    return sum(
        1
        for name in {labels[t.value] for _, t in e.walk() if t.op == "var"}
        if name in words or set(name.split("_")) & words
    )


@dataclass(frozen=True)
class Edit:
    expr: Expr
    price: int
    operation: str


def replace_arg(expr, i, child):
    return replace(expr, args=(*expr.args[:i], child, *expr.args[i + 1 :]))


def variables(scope):
    return [Expr("var", t, value=i) for i, (_, t) in enumerate(scope)]


def vary(e, env, numbers, focus):
    """Change one subterm or one operator. Prices are deterministic preferences only."""
    ty = e.ty
    if e.op in COMPARE:
        for op in COMPARE:
            if op != e.op and (op not in ORDER or e.args[0].ty != "bool"):
                boundary = {e.op, op} in ({"le", "lt"}, {"ge", "gt"}, {"eq", "ne"})
                yield Edit(replace(e, op=op), 1 if boundary else 3, "compare")
    if e.op in LOGIC:
        yield Edit(replace(e, op="or" if e.op == "and" else "and"), 2, "connective")
        for child in e.args:
            yield Edit(child, 3, "remove")
    if e.op == "not":
        yield Edit(e.args[0], 1, "polarity")
    elif e.op == "var" and ty == "bool":
        yield Edit(Expr("not", "bool", (e,)), 1, "polarity")
    if e.op == "lit" and ty in BOUNDS:
        low, high = BOUNDS[ty]
        for n in sorted({0, 1, e.value - 1, e.value + 1, *numbers}):
            if low <= n <= high and n != e.value:
                yield Edit(replace(e, value=n), 1 if n in numbers else 4, "literal")
    if e.op in ("lit", "var"):
        for alternative in env:
            if alternative.ty == ty and alternative != e:
                yield Edit(alternative, 2 if alternative in focus else 6, "field")
    for pos, arg in enumerate(e.args):
        for v in vary(arg, env, numbers, focus):
            yield Edit(replace_arg(e, pos, v.expr), v.price, v.operation)


def atoms(env, numbers, focus, old):
    """Offer boolean fields and comparisons involving a named or already used field."""
    used = {e for _, e in old.walk() if e.op == "var"}
    for x in env:
        if x.ty == "bool":
            yield x, 3 if x in focus else 6
            yield Expr("not", "bool", (x,)), 3 if x in focus else 6
        elif x in focus or x in used:
            compare = [
                Expr("lit", x.ty, value=n) for n in sorted({0, 1, *numbers}) if n <= BOUNDS[x.ty][1]
            ]
            compare += [y for y in env if y != x and y.ty == x.ty and (y in focus or y in used)]
            for y in compare:
                named = y in focus or (y.op == "lit" and y.value in numbers)
                for op in COMPARE:
                    yield Expr(op, "bool", (x, y)), 4 + (x not in focus) + (not named)


def neighborhood(flow, i, request):
    labels = names(flow.scope)
    env = variables(flow.scope)
    words = tokens(request)
    numbers = sorted(int(w) for w in words if w.isdecimal() and int(w) < 2**32)[:16]
    focus = {e for e in env if touch(e, labels, words)}
    old = flow.rules[i].guard
    yield from vary(old, env, numbers, focus)
    for atom, cost in atoms(env, numbers, focus, old):
        for op in LOGIC:
            yield Edit(Expr(op, "bool", (old, atom)), cost, "extend")


def discriminants(flow):
    """Recognize inputs used as tags by independent tests of several literal values."""
    cases = defaultdict(set)
    for term in (flow.requires, *(r.guard for r in flow.rules)):
        for _, e in term.walk():
            if e.op not in ("eq", "ne"):
                continue
            x, y = e.args
            if x.op == "lit":
                x, y = y, x
            if x.op == "var" and x.ty != "bool" and x.value < len(flow.inputs) and y.op == "lit":
                cases[x].add(y.value)
    return [x for x in cases if len(cases[x]) >= 2]


def scoped(flow, i, request, histories):
    """Specialize common edits to the event tag seen in a failing example.

    The alternative changes one guard and is identical for other tag values.
    No vocabulary for particular commands or applications is built in.
    """
    labels = names(flow.scope)
    env = variables(flow.scope)
    words = tokens(request)
    numbers = sorted(int(w) for w in words if w.isdecimal() and int(w) < 2**32)[:16]
    focus = {e for e in env if touch(e, labels, words)}
    old = flow.rules[i].guard
    tags = discriminants(flow)
    relevant = []
    for condition, cost in atoms(env, numbers, focus, old):
        if cost == 3 or (cost == 4 and condition.op in ("eq", "ne")):
            relevant.append(condition)
            for op in LOGIC:
                yield Edit(Expr(op, "bool", (old, condition)), 1, "named")
    for x in tags:
        readings = [{ctx[x.value] for ctx, _ in cells} for cells in histories]
        for n in sorted(set.intersection(*readings))[:4]:
            test = Expr("eq", "bool", (x, Expr("lit", x.ty, value=n)))
            other = replace(test, op="ne")
            yield Edit(Expr("and", "bool", (old, other)), 2, "restrict")
            yield Edit(Expr("or", "bool", (old, test)), 2, "allow")
            for condition in relevant:
                add = Expr("and", "bool", (test, condition))
                keep = Expr("or", "bool", (other, condition))
                yield Edit(Expr("or", "bool", (old, add)), 2, "allow_if")
                yield Edit(Expr("and", "bool", (old, keep)), 2, "restrict_if")
            for v in vary(old, env, numbers, focus):
                if v.price == 1 and v.operation in ("compare", "literal", "polarity"):
                    yield Edit(Expr("if", "bool", (test, v.expr, old)), 2, "specialize")
    yield from neighborhood(flow, i, request)
