"""Symbolic scalar semantics. A proof requires exact guards and a feasible domain."""

import time
from dataclasses import dataclass

from . import VERSION
from .core import BOUNDS, Definition, Expr, Fault, digest
from .evaluate import run

try:
    import z3 as z
except (ImportError, OSError):
    z = None


@dataclass(frozen=True)
class Obligation:
    path: str
    code: str
    op: str
    condition: object
    arithmetic: tuple | None = None


def variable(name, ty):
    return z.Bool(name) if ty == "bool" else z.Int(name)


def from_bits(value):
    return z.is_app_of(value, z.Z3_OP_BV2INT)


def has_bits(value):
    """Does a selected result originate in unsigned bit-vector arithmetic?"""
    if from_bits(value):
        return True
    return z.is_app_of(value, z.Z3_OP_ITE) and (has_bits(value.arg(1)) or has_bits(value.arg(2)))


def word(value, width, bridges=None):
    if from_bits(value):
        # BV2Int is unsigned. Truncate or zero-extend exactly as Int2BV
        # would. Narrow casts still have a separate range obligation.
        bits = value.arg(0)
        if bits.size() < width:
            return z.ZeroExt(width - bits.size(), bits)
        if bits.size() > width:
            return z.Extract(width - 1, 0, bits)
        return bits
    if z.is_app_of(value, z.Z3_OP_ITE):
        test, yes, no = value.children()
        return z.If(test, word(yes, width, bridges), word(no, width, bridges))
    bits = z.Int2BV(value, width)
    if bridges is not None and len(bridges) < 16 and not z.is_int_value(value):
        bridges[bits] = value
    return bits


def unsigned_width(e):
    """A select of bounded words fits the larger width on either path."""
    if e.op == "int":
        e = e.args[0]
    if e.ty in ("u8", "u32"):
        return BOUNDS[e.ty][1].bit_length()
    if e.op == "lit" and e.ty != "bool" and 0 <= e.value < 2**32:
        return 32
    if e.op == "if":
        a, b = map(unsigned_width, e.args[1:])
        return max(a, b) if a and b else 0
    return 0


def domain(value, ty):
    if ty not in BOUNDS:
        return z.BoolVal(True)
    low, high = BOUNDS[ty]
    if ty.startswith("u") and from_bits(value):
        bits = value.arg(0)
        if bits.size() <= high.bit_length():
            return z.BoolVal(True)
        return z.ULE(bits, z.BitVecVal(high, bits.size()))
    return z.And(value >= low, value <= high)


def quotient(a, b, ty):
    if ty.startswith("u"):
        return a / b
    if ty == "int":
        return z.If(b < 0, (-a) / (-b), a / b)
    aa, bb = z.If(a < 0, -a, a), z.If(b < 0, -b, b)
    return z.If((a < 0) != (b < 0), -(aa / bb), aa / bb)


def shift_expression(a, b, width, left):
    """Finite dispatch preserves linear arithmetic even for variable counts."""

    def tree(lo, hi):
        if hi - lo == 1:
            return a * (2**lo) if left else a / (2**lo)
        mid = (lo + hi) // 2
        return z.If(b < mid, tree(lo, mid), tree(mid, hi))

    if z.is_int_value(b) and 0 <= b.as_long() < width:
        return tree(b.as_long(), b.as_long() + 1)
    return tree(0, width)


class Encoder:
    # Optional observation of conversions for flow feasibility only.
    bridges = None

    def as_word(self, value, width):
        return word(value, width, self.bridges)

    def __init__(self, d: Definition):
        self.x = tuple(variable(f"i{i}", t) for i, t in enumerate(d.types))
        self.domain = z.And(*[domain(x, t) for x, t in zip(self.x, d.types, strict=True)])
        self.goals: list[Obligation] = []

    def expr(self, e: Expr, env, at, active=True, bit_consumer=False):
        op, ty = e.op, e.ty

        def require(code, fact, arithmetic=None):
            self.goals.append(Obligation(at, code, op, z.Implies(active, fact), arithmetic))

        if op == "var":
            return env[e.value]
        if op == "lit":
            return z.BoolVal(e.value) if ty == "bool" else z.IntVal(e.value)
        if op == "?":
            raise Fault("hole", at)
        bitwise = op in ("band", "bor", "bxor")
        a = self.expr(e.args[0], env, at + "/0", active, bitwise)
        if op == "int":
            return a
        if op == "not":
            return z.Not(a)
        if op.startswith("to_"):
            require("overflow", domain(a, ty))
            return a
        if op == "if":
            yes = self.expr(e.args[1], env, at + "/1", z.And(active, a))
            no = self.expr(e.args[2], env, at + "/2", z.And(active, z.Not(a)))
            return z.If(a, yes, no)
        if op == "and":
            return z.And(a, self.expr(e.args[1], env, at + "/1", z.And(active, a)))
        if op == "or":
            return z.Or(a, self.expr(e.args[1], env, at + "/1", z.And(active, z.Not(a))))
        b = self.expr(e.args[1], env, at + "/1", active, bitwise)
        # Never truncate a mathematical intermediate. Both operands must have
        # a known unsigned range at this exact comparison site.
        if (
            op in ("eq", "ne", "lt", "gt", "le", "ge")
            and all(map(unsigned_width, e.args))
            and (has_bits(a) or has_bits(b))
        ):
            width = max(map(unsigned_width, e.args))
            x, y = self.as_word(a, width), self.as_word(b, width)
            if op == "eq":
                return x == y
            if op == "ne":
                return x != y
            return {"lt": z.ULT, "gt": z.UGT, "le": z.ULE, "ge": z.UGE}[op](x, y)
        match op:
            case "eq":
                return a == b
            case "ne":
                return a != b
            case "lt":
                return a < b
            case "gt":
                return a > b
            case "le":
                return a <= b
            case "ge":
                return a >= b
            case "min":
                return z.If(a < b, a, b)
            case "max":
                return z.If(a > b, a, b)
            case "add":
                value = a + b
            case "sub":
                value = a - b
            case "mul":
                value = a * b
            case "band" | "bor" | "bxor" | "shl" | "shr":
                width = BOUNDS[ty][1].bit_length()
                if op in ("shl", "shr"):
                    require("shift_range", b < width)
                    if op == "shr" and bit_consumer:
                        # Both arguments have this unsigned width. Under the checked
                        # count, logical shift is floor division by the same power of two.
                        # Keep its bits for the mask, avoiding a tree of Int2BV(div(...)).
                        return z.BV2Int(z.LShR(self.as_word(a, width), self.as_word(b, width)))
                    value = shift_expression(a, b, width, op == "shl")
                    if op == "shl":
                        require("overflow", domain(value, ty))
                    return value
                x, y = self.as_word(a, width), self.as_word(b, width)
                if op == "band":
                    bits = x & y
                elif op == "bor":
                    bits = x | y
                else:
                    bits = x ^ y
                return z.BV2Int(bits)
            case "div" | "mod":
                require("zero_divisor", b != 0)
                q = quotient(a, b, ty)
                if ty == "i64":
                    require("overflow", z.Or(a != -(2**63), b != -1))
                return q if op == "div" else a - q * b
            case _:
                raise Fault("unsupported", at, op=op)
        if ty != "int":
            pair = None
            if (
                op in ("add", "sub", "mul")
                and at.startswith("body")
                and not z.is_int_value(a)
                and not z.is_int_value(b)
            ):
                pair = e, a, b, active
            require("overflow", domain(value, ty), pair)
        return value

    def contract(self, d, result):
        prior = len(self.goals)
        post = self.expr(d.post, (*self.x, result), "post")
        guards = [g.condition for g in self.goals[prior:]]
        return z.And(domain(result, d.ret), *guards, post)

    @staticmethod
    def concrete(model, variables):
        out = []
        for var in variables:
            value = model.eval(var, model_completion=True)
            out.append(z.is_true(value) if z.is_bool(value) else value.as_long())
        return tuple(out)


class Budget:
    def __init__(self, timeout_ms):
        self.start = time.monotonic()
        self.timeout_ms = timeout_ms
        self.calls = 0

    def query(self, *terms):
        remaining = int(self.timeout_ms - self.elapsed_ms)
        if remaining <= 0:
            raise Fault("timeout")
        solver = z.Solver()
        solver.set(timeout=remaining, random_seed=0)
        solver.add(*terms)
        self.calls += 1
        status = solver.check()
        if status == z.unknown:
            reason = solver.reason_unknown()
            raise Fault("timeout" if reason == "timeout" else "solver_unknown", reason=reason)
        return solver.model() if status == z.sat else None

    @property
    def elapsed_ms(self):
        return round((time.monotonic() - self.start) * 1000, 3)


def replay(d, values, goal):
    try:
        run(d, values)
    except Fault as e:
        if e.at == goal.path and e.code == goal.code:
            return {"status": "refuted", **e.json(), "replayed": True}
        return {"status": "inconsistent", "code": "replay_mismatch", "observed": e.json()}
    return {"status": "inconsistent", "code": "replay_mismatch"}


def parameter_bounds(d):
    """Suggest intervals from simple conjuncts. No fact here is an assumption."""
    found = [BOUNDS.get(t) for t in d.types]

    def collect(e):
        op = e.op
        if op == "and":
            for child in e.args:
                collect(child)
        if op not in ("lt", "le", "ge", "gt", "eq"):
            return
        a, b = e.args
        if a.op == "lit":
            a, b = b, a
            op = {"lt": "gt", "le": "ge", "ge": "le", "gt": "lt", "eq": "eq"}[op]
        if a.op != "var" or b.op != "lit" or found[a.value] is None:
            return
        lo, hi = found[a.value]
        if op in ("lt", "le", "eq"):
            hi = min(hi, b.value - int(op == "lt"))
        if op in ("gt", "ge", "eq"):
            lo = max(lo, b.value + int(op == "gt"))
        found[a.value] = (lo, hi)

    collect(d.pre)
    return found


def corners(left, right):
    products = [a * b for a in left for b in right]
    return min(products), max(products)


def factor_bounds(e, params):
    """Small, deliberately incomplete estimator. Its output must be checked symbolically."""
    op = e.op
    if op == "lit":
        return e.value, e.value
    if op == "var":
        return params[e.value]
    if op == "if":
        a, b = (factor_bounds(c, params) for c in e.args[1:])
        return min(a[0], b[0]), max(a[1], b[1])
    fallback = BOUNDS[e.ty]
    if op not in ("add", "sub", "mul", "min", "max", "div"):
        return fallback
    (a, b), (c, d) = (factor_bounds(x, params) for x in e.args)
    if op == "add":
        limits = a + c, b + d
    elif op == "sub":
        limits = a - d, b - c
    elif op == "mul":
        limits = corners((a, b), (c, d))
    elif op == "min":
        limits = min(a, c), min(b, d)
    elif op == "max":
        limits = max(a, c), max(b, d)
    elif op == "div" and 0 <= a <= b and 0 < c <= d:
        limits = a // d, b // c
    else:
        return fallback
    return max(limits[0], fallback[0]), min(limits[1], fallback[1])


def valid_interval(bounds):
    return (
        isinstance(bounds, tuple)
        and len(bounds) == 2
        and all(type(n) is int for n in bounds)
        and bounds[0] <= bounds[1]
    )


def product_guard(d, goal):
    """A sufficient proof for one exact product. Outside it, retry the original condition."""
    e, a, b, active = goal.arithmetic
    params = parameter_bounds(d)
    left, right = (factor_bounds(x, params) for x in e.args)
    for bounds in (left, right):
        if not valid_interval(bounds):
            return None
    low, high = BOUNDS[e.ty]
    # For either operand fixed, the product is linear in the other operand.
    # Both extrema on a rectangle therefore occur among the four endpoint products.
    minimum, maximum = corners(left, right)
    factors = [list(left), list(right)]
    if minimum < low or maximum > high:
        bad = extreme_products(active, a, b, left, right, low, high)
        return None if bad is None else ("check", bad, factors)
    box = z.And(left[0] <= a, a <= left[1], right[0] <= b, b <= right[1])
    return "proof", z.Implies(active, box), factors


def named_product(goal):
    # Fresh names are unconstrained outside this one query. A violation must
    # assign each alias exactly the value of its original compound factor.
    e, left, right, path = goal.arithmetic
    assumptions = [path]

    def alias(value):
        if z.is_const(value):
            return value
        term = z.FreshInt("bound")
        assumptions.append(term == value)
        return term

    guard = domain(alias(left) * alias(right), e.ty)
    return z.Implies(z.And(*assumptions), guard)


def extreme_products(active, a, b, left, right, low, high):
    bad = [z.And(a == x, b == y) for x in left for y in right if not low <= x * y <= high]
    return z.And(active, z.Or(*bad))


def product_query(d, goal, budget, given, entry):
    proposal = product_guard(d, goal)
    if proposal is not None:
        kind, condition, factors = proposal
        if kind == "proof":
            if budget.query(*given, z.Not(condition)) is None:
                entry.update(method="product_bounds", factors=factors)
                return None
        else:
            entry["checked_extremes"] = True
            witness = budget.query(*given, condition)
            if witness is not None:
                entry.update(method="product_extreme", factors=factors)
                return witness
    entry["method"] = "product_exact"
    return budget.query(*given, z.Not(named_product(goal)))


def division_bounds(term):
    """Propose a range using the entire machine domain for the numerator."""
    k = term.args[1].value
    low, high = BOUNDS[term.ty]
    if term.op == "mod":
        return (1 - abs(k) if low < 0 else 0), abs(k) - 1

    def trunc(n):
        q = abs(n) // abs(k)
        return -q if (n < 0) != (k < 0) else q

    a, b = trunc(low), trunc(high)
    return min(a, b), max(a, b)


def inside(x, bounds):
    return z.And(x >= bounds[0], x <= bounds[1])


def operand_violation(goal, ranges, given):
    # Evaluated in postorder. On an active path, earlier obligations
    # already guarantee each numerator has a value of its machine type.
    # This query deliberately drops all correlations between the pair.
    e = goal.arithmetic[0]
    domains, claims = [], []
    for term, bounds in zip(e.args, ranges, strict=True):
        x = z.FreshInt("numerator")
        divisor = z.IntVal(term.args[1].value)
        domains.append(domain(x, term.ty))
        q = quotient(x, divisor, term.ty)
        value = q if term.op == "div" else x - q * divisor
        claims.append(inside(value, bounds))
    return (*domains, z.Not(z.And(*claims)))


def division_proof(goal, budget, given, entry):
    e = goal.arithmetic[0]
    if e.op not in ("add", "sub", "mul") or e.ty not in BOUNDS:
        return False
    for child in e.args:
        if child.op not in ("div", "mod") or child.ty != e.ty:
            return False
        divisor = child.args[1]
        if divisor.op != "lit" or divisor.value == 0:
            return False
    ranges = tuple(map(division_bounds, e.args))
    if not all(map(valid_interval, ranges)):
        return False
    low, high = BOUNDS[e.ty]
    # The extrema of each of these three operations on a rectangle
    # occur at corners. Use unbounded arithmetic for the endpoint tests.
    for a in ranges[0]:
        for b in ranges[1]:
            result = a + b if e.op == "add" else a - b if e.op == "sub" else a * b
            if not low <= result <= high:
                return False
    if budget.query(*operand_violation(goal, ranges, given)) is not None:
        return False
    entry.update(method="operand_ranges", ranges=list(map(list, ranges)))
    return True


def verify(d: Definition, timeout_ms=3000):
    budget = Budget(timeout_ms)
    goals = []
    assumptions = {"inputs": d.types, "pre": d.pre.text(d.names), "effects": []}
    solver = z.get_version_string() if z else None
    evidence = digest("verification", [d.identity, VERSION, "integer-bits-v8", solver, timeout_ms])

    def finish(status, **fields):
        return {
            "status": status,
            "scope": "all scalar inputs",
            "assumptions": assumptions,
            "solver": solver,
            "solver_calls": budget.calls,
            "ms": budget.elapsed_ms,
            "timeout_ms": timeout_ms,
            "key": evidence,
            "obligations": goals,
            "fallback": None,
            **fields,
        }

    if d.holes:
        return finish("unsupported", code="hole", at=d.holes[0]["at"])
    if z is None:
        return finish("unsupported", code="solver_missing")
    try:
        enc = Encoder(d)
        pre = enc.expr(d.pre, enc.x, "pre")
        n_pre = len(enc.goals)
        result = enc.expr(d.body, enc.x, "body")
        post = enc.expr(d.post, (*enc.x, result), "post")
        enc.goals.append(Obligation("post", "postcondition", "post", post))
        for i, goal in enumerate(enc.goals):
            if i == n_pre:
                feasible = budget.query(enc.domain, pre)
                goals.append(
                    {
                        "at": "pre",
                        "kind": "nonempty",
                        "status": "proved" if feasible is not None else "refuted",
                    }
                )
                if feasible is None:
                    return finish("refuted", code="vacuous", at="pre")
            entry = {
                "at": goal.path,
                "kind": goal.code,
                "op": goal.op,
                "under": "domain" if i < n_pre else "domain+pre",
                "status": "unknown",
            }
            goals.append(entry)
            given = (enc.domain, True if i < n_pre else pre)
            pair = i >= n_pre and goal.arithmetic is not None
            if pair and division_proof(goal, budget, given, entry):
                model = None
            elif pair and goal.op == "mul":
                model = product_query(d, goal, budget, given, entry)
            else:
                model = budget.query(*given, z.Not(goal.condition))
            if model is not None:
                values = enc.concrete(model, enc.x)
                outcome = replay(d, values, goal)
                entry["status"] = outcome["status"]
                return finish(**outcome, witness=dict(zip(d.names, values, strict=True)))
            entry["status"] = "proved"
        return finish("proved")
    except Fault as e:
        return finish("unknown", **e.json())
    except z.Z3Exception:
        return finish("unknown", code="solver_error")
