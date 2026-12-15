"""027 calibration. Run this file with the compiler and harness at f4249ee."""

import csv
import os
import statistics
import sys
import tempfile
from pathlib import Path

from axiom import flow_codec
from axiom.flow_codec import Lower, between, byte, helper, integer, ir, phi, ptr, w
from axiom.flow_native import compile_flow
from bench.streams import check, run
from bench.streams.build import build, link_programs, tools
from bench.streams.data import load
from bench.utf8 import check as probe


class Utf8(Lower):
    """Advance exactly one checked scalar at a time, hashing in wire order."""

    block = False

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
        if self.block:
            scalar = fn.append_basic_block("scalar")
            test_word = fn.append_basic_block("test_word")
            fast = fn.append_basic_block("fast")
            b.cbranch(b.icmp_unsigned(">=", b.sub(length, pos), w(8)), test_word, scalar)
            b.position_at_end(test_word)
            wide = ir.IntType(64)
            chunk = b.load(b.bitcast(ptr(b, data, pos), wide.as_pointer()), align=1)
            # When all bytes are in 0x20..0x7f there is no borrow between byte lanes.
            # Otherwise the first low byte sets a top bit after subtraction, or the
            # original word already contains a high byte. Fall back to the strict path.
            low = b.sub(chunk, integer(64, 0x2020202020202020))
            reject = b.and_(b.or_(chunk, low), integer(64, 0x8080808080808080))
            b.cbranch(b.icmp_unsigned("==", reject, integer(64, 0)), fast, scalar)
            b.position_at_end(fast)
            state = h
            for offset in range(8):
                digit = b.and_(b.trunc(b.lshr(chunk, integer(64, 8 * offset)), i), w(255))
                state = b.mul(b.xor(state, digit), w(16777619))
            pos.add_incoming(b.add(pos, w(8)), b.block)
            chars.add_incoming(b.add(chars, w(8)), b.block)
            h.add_incoming(state, b.block)
            b.branch(loop)
            b.position_at_end(scalar)
        head = byte(b, data, pos)
        more = b.add(chars, w(1))

        def update(h, ch):
            # FNV-1a is defined modulo 2^32.
            return b.mul(b.xor(h, ch), w(16777619))

        def advance(n, hashed, other=None, longest=None):
            # pos < length and the full scalar must fit before any suffix load.
            pos.add_incoming(b.add(pos, w(n)), b.block)
            chars.add_incoming(more, b.block)
            h.add_incoming(hashed, b.block)
            if other is None:
                b.branch(loop)
            else:
                b.cbranch(b.icmp_unsigned("<", head, w(longest)), loop, other)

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


class Word(Utf8):
    block = True


def variants():
    return {"split": Utf8, "word": Word}


def setup(work, app):
    info = build(work, app)
    prefix = work / app
    initial = flow_codec.Utf8
    for label, cls in variants().items():
        flow_codec.Utf8 = cls
        obj = prefix / (label + ".o")
        module = compile_flow(load(app))
        obj.write_bytes(module.code)
        info["arms"][label] = {"programs": link_programs(prefix, label, obj, False)}
    flow_codec.Utf8 = initial
    return info


def tune(work, out):
    os.sched_setaffinity(0, {4})
    initial = flow_codec.Utf8
    for label, cls in variants().items():
        flow_codec.Utf8 = cls
        print(label, probe(False)["mismatches"], flush=True)
    flow_codec.Utf8 = initial
    run.PROGRAMS = ("totals", "utf8")
    run.SIZES = {"totals": (4096,), "utf8": (512,)}
    arms = ["axiom", "matched", "idiomatic", *variants()]
    info = {
        "study": "calibration-only",
        "arms": arms,
        "seed": 264779,
        "samples": 12,
        "builds": {},
        "preflight": {},
        **tools(work),
    }
    for app in run.PROGRAMS:
        info["builds"][app] = setup(work, app)
        info["preflight"][app] = check.verify(work, app, 512, arms)
    info["inputs"] = run.prepare(work, arms)
    run.collect(work, out, info, lambda: (c for c in run.designs() if c.stage == "frame"))
    with (out / "samples.csv").open() as f:
        rows = list(csv.DictReader(f))
    for case in sorted({r["case"] for r in rows}):
        times = {
            a: [int(r["elapsed_ns"]) for r in rows if r["case"] == case and r["arm"] == a]
            for a in arms
        }
        print(
            case,
            {
                a: round(
                    statistics.geometric_mean(
                        x / y for x, y in zip(times[a], times["matched"], strict=True)
                    ),
                    4,
                )
                for a in arms
            },
        )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir()
    with tempfile.TemporaryDirectory() as work:
        tune(Path(work), out)
