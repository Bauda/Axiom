"""Finite representation for exact logical integers in native entry checks."""

from .core import BOUNDS, Fault

WIDTHS = (64, 128, 256)


def logical_width(pre):
    """Bound every mathematical intermediate, without assuming the precondition."""
    peak = 0

    def magnitude(term):
        nonlocal peak
        args = tuple(map(magnitude, term.args))
        if term.ty != "int":
            # A machine value has either passed its guards or execution
            # has already returned. Still visit nested logical expressions.
            if term.ty == "bool":
                return 1
            return max(map(abs, BOUNDS[term.ty]))
        match term.op:
            case "lit":
                limit = abs(term.value)
            case "int":
                limit = args[0]
            case "if":
                limit = max(args[1:])
            case "min" | "max":
                limit = max(args)
            case "add" | "sub":
                limit = args[0] + args[1]
            case "mul":
                limit = args[0] * args[1]
            case "div":
                limit = args[0]  # nonzero divisor, floor quotient
            case "mod":
                limit = max(0, args[1] - 1)
            case _:
                raise Fault("native_unsupported", op=term.op)
        peak = max(peak, limit)
        return limit

    magnitude(pre)
    bits = peak.bit_length() + 1
    for width in WIDTHS:
        if bits <= width:
            return width
    raise Fault("native_unsupported", op="logical width", bits=bits, maximum=WIDTHS[-1])


def unsigned_pair(b, x, y, iterations):
    """Return x//y and x%y for nonnegative magnitudes, y>0, each below 2**(w-1)."""
    ty = x.type
    if ty.width == 64:
        return b.udiv(x, y), b.urem(x, y)
    # A self-contained loop also works when the platform does not
    # supply a compiler runtime for wide unsigned division.
    before = b.block
    step = b.append_basic_block("division")
    done = b.append_basic_block("finish_division")
    b.branch(step)
    b.position_at_end(step)
    source = b.phi(ty)
    q = b.phi(ty)
    r = b.phi(ty)
    left = b.phi(iterations.type)
    for phi, v in ((source, x), (q, ty(0)), (r, ty(0)), (left, iterations)):
        phi.add_incoming(v, before)
    # Invariant for the prefix already consumed: prefix=q*y+r
    # and 0<=r<y. So 2*r+bit fits an unsigned word and is below 2*y.
    bit = b.lshr(source, ty(ty.width - 1))
    trial = b.or_(b.shl(r, ty(1)), bit)
    take = b.icmp_unsigned(">=", trial, y)
    rest = b.select(take, b.sub(trial, y), trial)
    quotient = b.or_(b.shl(q, ty(1)), b.zext(take, ty))
    remaining = b.sub(left, iterations.type(1))
    source.add_incoming(b.shl(source, ty(1)), step)
    q.add_incoming(quotient, step)
    r.add_incoming(rest, step)
    left.add_incoming(remaining, step)
    b.cbranch(b.icmp_unsigned("==", remaining, iterations.type(0)), done, step)
    b.position_at_end(done)
    return quotient, rest


def floor_operation(b, op, x, y, iterations):
    """Use a nonzero checked divisor. The remainder has the divisor's sign."""
    ty = x.type
    nx = b.icmp_signed("<", x, ty(0))
    ny = b.icmp_signed("<", y, ty(0))
    a = b.select(nx, b.neg(x), x)
    d = b.select(ny, b.neg(y), y)
    q, r = unsigned_pair(b, a, d, iterations)
    opposite = b.xor(nx, ny)
    adjust = b.and_(opposite, b.icmp_unsigned("!=", r, ty(0)))
    if op == "div":
        return b.sub(b.select(opposite, b.neg(q), q), b.zext(adjust, ty))
    residual = b.select(adjust, b.sub(d, r), r)
    return b.select(ny, b.neg(residual), residual)
