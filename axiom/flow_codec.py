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
    """Advance exactly one checked scalar at a time, hashing in wire order."""

    def __init__(self, module):
        i = ir.IntType(32)
        b, fn = helper(self, module, "ax_utf8", [ir.IntType(8).as_pointer(), i, i.as_pointer()])
        data, length, out = fn.args
        entry = b.block
        loop = fn.append_basic_block("scan")
        read = fn.append_basic_block("read")
        ascii_case = fn.append_basic_block("ascii")
        multibyte = fn.append_basic_block("head")
        third = fn.append_basic_block("third")
        fourth = fn.append_basic_block("fourth")
        finish = fn.append_basic_block("finish")
        b.branch(loop)
        b.position_at_end(loop)
        pos, chars, h = [phi(b, w(n), entry) for n in (0, 0, 2166136261)]
        b.cbranch(b.icmp_unsigned("<", pos, length), read, finish)
        b.position_at_end(read)
        head = byte(b, data, pos)
        more = b.add(chars, w(1))

        def update(h, ch):
            # FNV-1a is defined modulo 2^32.
            return b.mul(b.xor(h, ch), w(16777619))

        def advance(n, hashed, other=None, threshold=None):
            # pos < length and the full scalar must fit before any suffix load.
            pos.add_incoming(b.add(pos, w(n)), b.block)
            chars.add_incoming(more, b.block)
            h.add_incoming(hashed, b.block)
            if other is None:
                b.branch(loop)
            else:
                b.cbranch(b.icmp_unsigned("<", head, w(threshold)), loop, other)

        def eq(n):
            return b.icmp_unsigned("==", head, w(n))

        one = update(h, head)
        b.cbranch(b.icmp_unsigned("<", head, w(128)), ascii_case, multibyte)
        b.position_at_end(ascii_case)
        forbidden = b.or_(b.or_(eq(0), eq(9)), b.or_(eq(10), eq(13)))
        self.guard(b.not_(forbidden), 13)
        advance(1, one)

        b.position_at_end(multibyte)
        self.guard(between(b, head, 194, 244), 13)
        width = b.select(
            b.icmp_unsigned("<", head, w(224)),
            w(2),
            b.select(b.icmp_unsigned("<", head, w(240)), w(3), w(4)),
        )
        self.guard(b.icmp_unsigned(">=", b.sub(length, pos), width), 13)
        # E0 and F0 exclude overlong forms. ED excludes surrogates, F4 caps U+10FFFF.
        lo = b.select(eq(224), w(160), b.select(eq(240), w(144), w(128)))
        hi = b.select(eq(237), w(159), b.select(eq(244), w(143), w(191)))
        second = byte(b, data, b.add(pos, w(1)))
        self.guard(b.and_(b.icmp_unsigned(">=", second, lo), b.icmp_unsigned("<=", second, hi)), 13)
        two = update(one, second)
        advance(2, two, third, 224)

        b.position_at_end(third)
        ch3 = byte(b, data, b.add(pos, w(2)))
        self.guard(between(b, ch3, 128, 191), 13)
        three = update(two, ch3)
        advance(3, three, fourth, 240)

        b.position_at_end(fourth)
        ch4 = byte(b, data, b.add(pos, w(3)))
        self.guard(between(b, ch4, 128, 191), 13)
        advance(4, update(three, ch4))

        b.position_at_end(finish)
        for j, value in enumerate((length, chars, h)):
            b.store(value, ptr(b, out, j), align=4)
        b.ret(w(0))
