"""Learn bounded exceptions from publicly observed transitions, without target code."""

import itertools
from dataclasses import dataclass
from functools import reduce

from .core import BOUNDS, Expr, Fault
from .evaluate import evaluate
from .flow import names
from .flow_runtime import encode
from .guard_edits import COMPARE, Edit, discriminants, scoped, tokens, variables
from .policy import Trace, possible

OPPOSITE = {"eq": "ne", "ne": "eq", "ge": "lt", "lt": "ge", "le": "gt", "gt": "le"}
SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
ORDINAL = [
    "zeroth",
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
]
# Keep work bounded independently of the size of the machine's integer domains.
MAX_CONTEXTS = 12
MAX_TERMS = 18
MAX_CUBES = 16384
MAX_RETAINED = 4096


def combine(op, a, b):
    return Expr(op, "bool", (a, b))


def negate(x):
    if x.op == "not":
        return x.args[0]
    if x.op in OPPOSITE:
        return combine(OPPOSITE[x.op], *x.args)
    return Expr("not", "bool", (x,))


def stem(s):
    if len(s) > 4 and s.endswith("ies"):
        return s[:-3] + "y"
    if len(s) > 3 and s.endswith("s"):
        return s[:-1]
    return s


def numbers(words):
    values = {int(k) for k in words if k.isdecimal() and int(k) < 2**32}
    values.update(i for seq in (SMALL, ORDINAL) for i, word in enumerate(seq) if word in words)
    return sorted(values)[:12]


def mentions(label, words):
    return label in words or any(stem(part) in words for part in label.split("_") if len(part) > 1)


def failing(flow, examples):
    """Changes to invisible state earlier in a history remain eligible, at lower priority."""
    result = set()
    for history in examples:
        trace = Trace(flow)
        for frame, required in history:
            d = trace.step(frame)
            if encode(d.outputs) != required:
                result.add(d.context)
                break
    return result


@dataclass(frozen=True)
class Test:
    expr: Expr
    price: int
    signals: int
    family: tuple


def implied(expr, truth):
    """Facts already implied when control reaches the part which may change."""
    yield expr if truth else negate(expr)
    if expr.op == "not":
        yield from implied(expr.args[0], not truth)
    elif (expr.op == "and" and truth) or (expr.op == "or" and not truth):
        for arg in expr.args:
            yield from implied(arg, truth)


def tests(flow, index, context, request, needed):
    """Positive facts at this point. Each family supplies mutually competing cut points."""
    vocab = tokens(request)
    words = vocab | {stem(word) for word in vocab}
    digits = numbers(vocab)
    args = variables(flow.scope)
    labels = names(flow.scope)
    named = {x for x in args if mentions(labels[x.value], words)}
    old = flow.rules[index].guard
    used = {term for _, term in old.walk() if term.op == "var"}
    tags = set(discriminants(flow))
    numeric = tuple(x for x in args if x.ty != "bool" and x not in tags)
    required = 0
    options = {}
    # Flags from prose and the specific event tag can be useful discriminators
    # even when they do not occur anywhere in the old condition.
    for x in args:
        if x not in tags and x.ty != "bool":
            continue
        if x in tags:
            atom = combine("eq", x, Expr("lit", x.ty, value=context[x.value]))
        else:
            atom = x if context[x.value] else negate(x)
        bit = 1 << x.value
        signal = x in named or x in tags
        if signal:
            required |= bit
        options[atom] = Test(atom, 1 if signal else 8, bit, ("field", x))

    boundary = 1 << len(args)
    literal = boundary << 1
    relation = literal << 1
    zero = relation << 1
    if words & {"positive", "nonempty", "nonzero", "zero", "empty"}:
        required |= zero
    if digits and set(digits) - {0, 1}:
        required |= literal
    if words & {"equal", "same", "match", "matches", "exact", "exactly", "tie", "whole"}:
        required |= relation

    def add(atom, price, signals, key):
        previous = options.get(atom)
        if previous is not None:
            price = min(previous.price, price)
            signals |= previous.signals
        options[atom] = Test(atom, price, signals, key)

    # A previous limit can be a compound expression. Keep its exact spelling,
    # including checked arithmetic and lazy subexpressions, in a boundary test.
    for _, term in old.walk():
        if term.op not in COMPARE:
            continue
        x, y = term.args
        if x.ty == "bool" or x in tags or y in tags:
            continue
        try:
            a, b = (evaluate(item, context, "when") for item in (x, y))
        except Fault:
            continue
        if abs(a - b) > 1:
            continue
        fact = combine("eq" if a == b else ("lt" if a < b else "gt"), x, y)
        flags = boundary | (relation if a == b else 0)
        if any(node.op == "lit" and node.value in digits for _, node in fact.walk()):
            flags |= literal
        if (x.op == "lit" and x.value == 0) or (y.op == "lit" and y.value == 0):
            flags |= zero
        if a == b and term.op not in ("eq", "ne"):
            required |= boundary
        add(fact, 1 if a == b else 5, flags, ("comparison", x, y))

    for x in numeric[:24]:
        value = context[x.value]
        bias = 0 if x in named else 2 if x in used else 4
        points = {0, 1, *digits}
        for _, term in old.walk():
            if term.op in COMPARE and x in term.args:
                points.update(t.value for t in term.args if t.op == "lit")
        for cut in sorted(points):
            if cut > BOUNDS[x.ty][1]:
                continue
            y = Expr("lit", x.ty, value=cut)
            eq = combine("eq", x, y)
            cues = (literal if cut in digits else 0) | (zero if cut == 0 else 0)
            price = bias + (2 if cut in digits or cut == 0 else 6)
            key = ("threshold", x)
            if value == cut:
                add(eq, price, cues, key)
                ops = ("ge", "le")
            else:
                ops = ("gt", "ge") if value > cut else ("lt", "le")
            for op in ops:
                if cut == 0 and op in ("ge", "le"):
                    continue
                add(combine(op, x, y), price + int(op.endswith("e")), cues, key)
    for x, y in itertools.combinations(numeric[:16], 2):
        if x.ty != y.ty:
            continue
        a, b = context[x.value], context[y.value]
        bias = 0 if x in named or y in named else 2
        if a == b:
            add(combine("eq", x, y), 1 + bias, relation, ("pair", x, y))
        elif abs(a - b) == 1:
            add(combine("lt" if a < b else "gt", x, y), 5 + bias, 0, ("pair", x, y))
    # The old guard is unchanged on one side of the edit, and earlier
    # rules have all fallen through. Do not spend one of three factors
    # spelling a fact that holds whenever the delta will be tested.
    known = set(implied(old, not needed))
    for rule in flow.rules[:index]:
        known.update(implied(rule.guard, False))
    for expr in known:
        if expr in options:
            required &= ~options.pop(expr).signals
    ordered = sorted(options.values(), key=lambda t: (t.price, t.expr.text(labels)))
    return ordered[:MAX_TERMS], required


def clauses(terms, required, needed, *, factors=3):
    """Enumerate a bounded conjunction for a one-sided change."""
    for width in range(1, factors + 1):
        for chosen in itertools.combinations(terms, width):
            if len({t.family for t in chosen}) < width:
                continue
            bits = 0
            cost = 0
            for t in chosen:
                bits |= t.signals
                cost += t.price
            missing = (required & ~bits).bit_count()
            # OR with the conjunction to gain an action. AND with the
            # complementary disjunction to allow fall-through instead.
            if needed:
                delta = reduce(lambda x, y: combine("and", x, y), (t.expr for t in chosen))
            else:
                delta = reduce(lambda x, y: combine("or", x, y), (negate(t.expr) for t in chosen))
            yield cost + 6 * missing, delta


def candidates(flow, index, histories, request, context, needed, variant, paths):
    old = flow.rules[index].guard
    terms, required = tests(flow, index, context, request, needed)
    if paths is not None:
        terms, required = paths.contextual(index, context, needed, terms, required)
        yield from paths.boundaries(old, context)
    factors = 4 if variant in ("words", "relations") else 3
    for cost, delta in clauses(terms, required, needed, factors=factors):
        replacement = combine("or" if needed else "and", old, delta)
        if variant == "shape":
            cost = sum(1 for _ in delta.walk())
        yield Edit(replacement, cost, "expand" if needed else "exclude")
    # Keep low-complexity substitutions available if all differences at this
    # site require changing in both directions or the narrowed edit is unsafe.
    for alt in scoped(flow, index, request, histories):
        cost = sum(1 for _ in alt.expr.walk()) if variant == "shape" else 14 + alt.price
        yield Edit(alt.expr, cost, alt.operation)


def ranked_exceptions(flow, locations, request, counts, examples, budget, variant, regions):
    paths = None
    if variant in ("paths", "ground"):
        from .guard_path import Paths

        paths = Paths(flow, request, budget, regions, counts, ground=variant == "ground")
    elif variant in ("words", "relations"):
        from .guard_relation import Relative

        paths = Relative(flow, request, budget, regions, counts, relations=variant == "relations")
    elif variant not in ("shape", "narrow"):
        raise ValueError("unrecognized search")
    labels = names(flow.scope)
    direct = failing(flow, examples)
    work = []
    for i, groups in locations.items():
        for group in groups:
            for ctx, needed in group:
                work.append((ctx not in direct, i, ctx, needed))
    pool = {}
    order = sorted(set(work))
    counts["contexts"] = len(order)
    for silent, i, ctx, needed in order[:MAX_CONTEXTS]:
        for alt in candidates(flow, i, locations[i], request, ctx, needed, variant, paths):
            if budget.elapsed_ms >= budget.timeout_ms:
                raise Fault("timeout")
            if counts["examined"] >= MAX_CUBES:
                break
            counts["examined"] += 1
            if alt.expr == flow.rules[i].guard:
                continue
            key = (i, alt.expr)
            price = alt.price + (0 if variant == "shape" or not silent else 24)
            if key not in pool or price < pool[key].price:
                pool[key] = Edit(alt.expr, price, alt.operation)
    if len(order) > MAX_CONTEXTS or counts["examined"] >= MAX_CUBES or len(pool) > MAX_RETAINED:
        counts["truncated"] += 1
    counts["unique_terms"] = len(pool)
    ordered = sorted(pool, key=lambda k: (pool[k].price, k[0], k[1].text(labels)))
    for i, expr in ordered[:MAX_RETAINED]:
        if budget.elapsed_ms >= budget.timeout_ms:
            raise Fault("timeout")
        counts["screened"] += 1
        if possible(expr, locations[i]):
            counts["eligible"] += 1
            yield i, pool[i, expr]
