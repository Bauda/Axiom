"""Reference interpreter. No calls to the solver or code generator."""

from .core import BOUNDS, Definition, Expr, Fault


def checked(value, ty, path, op):
    if ty in BOUNDS and not BOUNDS[ty][0] <= value <= BOUNDS[ty][1]:
        raise Fault("overflow", path, op=op, type=ty)
    return value


def inputs(d: Definition, values):
    if len(d.params) != len(values):
        raise Fault("arity", "inputs", expected=len(d.params), actual=len(values))
    for (name, ty), v in zip(d.params, values, strict=True):
        if ty == "bool":
            if type(v) is not bool:
                raise Fault("input", name, expected=ty)
        elif type(v) is not int or not BOUNDS[ty][0] <= v <= BOUNDS[ty][1]:
            raise Fault("input", name, expected=ty)


def evaluate(e: Expr, env: tuple, at="body"):
    op = e.op
    if op == "var":
        return env[e.value]
    if op == "lit":
        return e.value
    if op == "?":
        raise Fault("hole", at, expected=e.ty)
    a = evaluate(e.args[0], env, at + "/0")
    if op == "if":
        i = 1 if a else 2
        return evaluate(e.args[i], env, f"{at}/{i}")
    if op == "not":
        return not a
    if op == "int" or op.startswith("to_"):
        return checked(a, e.ty, at, op)
    if (op == "and" and not a) or (op == "or" and a):
        return a
    b = evaluate(e.args[1], env, at + "/1")
    match op:
        case "eq":
            return a == b
        case "ne":
            return a != b
        case "lt":
            return a < b
        case "le":
            return a <= b
        case "gt":
            return a > b
        case "ge":
            return a >= b
        case "and" | "or":
            return b
        case "min":
            return min(a, b)
        case "max":
            return max(a, b)
        case "add":
            value = a + b
        case "sub":
            value = a - b
        case "mul":
            value = a * b
        case "band":
            value = a & b
        case "bor":
            value = a | b
        case "bxor":
            value = a ^ b
        case "shl" | "shr":
            if b >= BOUNDS[e.ty][1].bit_length():
                raise Fault("shift_range", at, op=op, type=e.ty)
            value = a << b if op == "shl" else a >> b
        case "div" | "mod":
            if b == 0:
                raise Fault("zero_divisor", at, op=op, type=e.ty)
            if e.ty == "int":
                quotient = a // b
            else:
                quotient = (abs(a) // abs(b)) * (-1 if (a < 0) != (b < 0) else 1)
                checked(quotient, e.ty, at, op)
            value = quotient if op == "div" else a - b * quotient
        case _:
            raise Fault("unsupported", at, op=op)
    return checked(value, e.ty, at, op)


def run(d: Definition, values: tuple):
    inputs(d, values)
    if d.holes:
        raise Fault("hole", d.holes[0]["at"])
    if not evaluate(d.pre, values, "pre"):
        raise Fault("precondition", "pre")
    result = evaluate(d.body, values)
    if not evaluate(d.post, (*values, result), "post"):
        raise Fault("postcondition", "post", result=result)
    return result
