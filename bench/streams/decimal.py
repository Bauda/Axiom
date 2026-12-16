"""Two experiments changing only the call boundary of the decimal reader."""

from unittest.mock import patch

from axiom.flow_codec import Decimal, byte, helper
from axiom.flow_native import compile_flow, w
from axiom.native import Lower, ir

EXPERIMENTS = ("inline", "single")


class Inline(Decimal):
    def __init__(self, module):
        super().__init__(module)
        self.fn.attributes.add("alwaysinline")


class Single(Lower):
    def __init__(self, module):
        slow = Decimal(module).fn
        b, fn = helper(self, module, "ax_one_digit", list(slow.function_type.args))
        fn.attributes.add("alwaysinline")
        data, length, cursor, last, limit, out = fn.args
        start = b.load(cursor, align=4)
        self.guard(b.icmp_unsigned("<", start, length), 10)
        value = b.sub(byte(b, data, start), w(48))
        self.guard(b.icmp_unsigned("<=", value, w(9)), 10)
        nxt = b.add(start, w(1))
        at_end = b.icmp_unsigned("==", nxt, length)
        more = fn.append_basic_block("more")
        digit = fn.append_basic_block("digit")
        fallback = fn.append_basic_block("fallback")
        b.cbranch(at_end, digit, more)

        b.position_at_end(more)
        # start < length, and nxt != length here. Only now can we load a suffix byte.
        b.cbranch(b.icmp_unsigned("==", byte(b, data, nxt), w(9)), digit, fallback)
        b.position_at_end(fallback)
        b.ret(b.call(slow, fn.args))

        b.position_at_end(digit)
        self.guard(b.icmp_unsigned("==", b.zext(at_end, ir.IntType(32)), last), 10)
        self.guard(b.icmp_unsigned("<=", value, limit), 12)
        b.store(value, out, align=4)
        b.store(b.select(at_end, nxt, b.add(nxt, w(1))), cursor, align=4)
        b.ret(w(0))


def compile_variant(flow, arm, policy="proved"):
    cls = {"inline": Inline, "single": Single, "axiom": Decimal}[arm]
    # The benchmark is single-threaded. Never edit the compiler or timed fixtures.
    with patch("axiom.flow_codec.Decimal", cls):
        return compile_flow(flow, owned=True, policy=policy)
