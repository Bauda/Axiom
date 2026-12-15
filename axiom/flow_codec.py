"""LLVM primitives for strict unsigned decimal and bounded UTF-8 slices."""

from .flow_native import ptr, w, word_function
from .native import Lower, integer, ir


def byte(b, data, pos):
    return b.zext(b.load(ptr(b, data, pos), align=1), ir.IntType(32))


def between(b, x, low, high):
    return b.and_(b.icmp_unsigned(">=", x, w(low)), b.icmp_unsigned("<=", x, w(high)))


def helper(target, module, name, params):
    target.fn = word_function(module, name, params)
    target.fn.linkage = "internal"
    target.builder = ir.IRBuilder(target.fn.append_basic_block("entry"))
    return target.builder, target.fn


def phi(b, init, entry):
    value = b.phi(init.type)
    value.add_incoming(init, entry)
    return value


class Decimal(Lower):
    def __init__(self, module):
        i = ir.IntType(32)
        word = i.as_pointer()
        b, fn = helper(
            self, module, "ax_decimal", [ir.IntType(8).as_pointer(), i, word, i, i, word]
        )
        data, length, cursor, last, limit, out = fn.args
        start = b.load(cursor, align=4)
        self.guard(b.icmp_unsigned("<", start, length), 10)
        leading_zero = b.icmp_unsigned("==", byte(b, data, start), w(48))
        entry = b.block
        loop = fn.append_basic_block("scan")
        read = fn.append_basic_block("read")
        digit = fn.append_basic_block("digit")
        finish = fn.append_basic_block("finish")
        b.branch(loop)
        b.position_at_end(loop)
        pos = phi(b, start, entry)
        value = phi(b, integer(64, 0), entry)
        at_end = b.icmp_unsigned("==", pos, length)
        b.cbranch(at_end, finish, read)
        b.position_at_end(read)
        ch = byte(b, data, pos)
        b.cbranch(b.icmp_unsigned("==", ch, w(9)), finish, digit)
        b.position_at_end(digit)
        self.guard(between(b, ch, 48, 57), 10)
        self.guard(b.icmp_unsigned("<", b.sub(pos, start), w(10)), 10)
        # At most ten decimal digits. An unsigned 64-bit accumulator is sufficient.
        next_value = b.add(b.mul(value, integer(64, 10)), self.extend(b.sub(ch, w(48))))
        following = b.add(pos, w(1))
        value.add_incoming(next_value, b.block)
        pos.add_incoming(following, b.block)
        b.branch(loop)
        b.position_at_end(finish)
        self.guard(b.icmp_unsigned("==", b.zext(at_end, i), last), 10)
        n = b.sub(pos, start)
        self.guard(b.icmp_unsigned(">", n, w(0)), 10)
        self.guard(b.or_(b.not_(leading_zero), b.icmp_unsigned("==", n, w(1))), 10)
        self.guard(b.icmp_unsigned("<=", value, self.extend(limit)), 12)
        b.store(b.trunc(value, i), out, align=4)
        b.store(b.select(at_end, pos, b.add(pos, w(1))), cursor, align=4)
        b.ret(w(0))


class Utf8(Lower):
    """Count Unicode scalar values and hash bytes after strict UTF-8 validation."""

    def __init__(self, module):
        i = ir.IntType(32)
        b, fn = helper(self, module, "ax_utf8", [ir.IntType(8).as_pointer(), i, i.as_pointer()])
        data, length, out = fn.args
        entry = b.block
        loop = fn.append_basic_block("scan")
        read = fn.append_basic_block("read")
        finish = fn.append_basic_block("finish")
        b.branch(loop)
        b.position_at_end(loop)
        pos, pending, lo, hi, chars, h = [
            phi(b, w(n), entry) for n in (0, 0, 128, 191, 0, 2166136261)
        ]
        b.cbranch(b.icmp_unsigned("<", pos, length), read, finish)
        b.position_at_end(read)
        ch = byte(b, data, pos)
        first = b.icmp_unsigned("==", pending, w(0))
        ascii_byte = b.icmp_unsigned("<", ch, w(128))
        allowed = b.or_(ascii_byte, between(b, ch, 194, 244))
        for forbidden in (0, 9, 10, 13):
            allowed = b.and_(allowed, b.icmp_unsigned("!=", ch, w(forbidden)))
        follow = b.and_(b.icmp_unsigned(">=", ch, lo), b.icmp_unsigned("<=", ch, hi))
        self.guard(b.select(first, allowed, follow), 13)

        def eq(n):
            return b.icmp_unsigned("==", ch, w(n))

        # Special second-byte ranges exclude overlong forms, surrogates and values above U+10FFFF.
        n = b.select(
            ascii_byte,
            w(0),
            b.select(
                b.icmp_unsigned("<", ch, w(224)),
                w(1),
                b.select(b.icmp_unsigned("<", ch, w(240)), w(2), w(3)),
            ),
        )
        lo.add_incoming(b.select(eq(224), w(160), b.select(eq(240), w(144), w(128))), b.block)
        hi.add_incoming(b.select(eq(237), w(159), b.select(eq(244), w(143), w(191))), b.block)
        left = b.sub(b.select(first, w(1), pending), w(1))
        pending.add_incoming(b.select(first, n, left), b.block)
        chars.add_incoming(b.add(chars, b.zext(first, i)), b.block)
        # FNV-1a explicitly uses multiplication modulo 2^32.
        h.add_incoming(b.mul(b.xor(h, ch), w(16777619)), b.block)
        pos.add_incoming(b.add(pos, w(1)), b.block)
        b.branch(loop)
        b.position_at_end(finish)
        self.guard(b.icmp_unsigned("==", pending, w(0)), 13)
        for j, value in enumerate((length, chars, h)):
            b.store(value, ptr(b, out, j), align=4)
        b.ret(w(0))
