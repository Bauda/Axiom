import io
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.flow import STDIO, parse_flow, read_toml, resolve
from axiom.flow_runtime import Machine, Rejected, decode, frames, sample_frame, serve, text_info
from axiom.flow_verify import verify_flow, z

TOTALS = (Path(__file__).resolve().parents[1] / "examples/flows/totals.axf").read_text(
    encoding="utf-8"
)
PAIR = """
flow = 1
name = "pair"
schema = 2
effects = ["write.stdout","read.stdin"]
input = "target:u32 flip:bool k:u8"
output = "left:u32 right:u32"
sample = [0,true,9]
ensures = "out_left == new_x and out_right == new_y and (not flip or (new_x == y and new_y == x))"
[[table]]
name = "a"
rows = 2
key = "target"
fields = "x:u32"
invariant = "x <= 30"
[[table]]
name = "b"
rows = 3
key = "target"
fields = "y:u32"
invariant = "y <= 30"
[[rule]]
name = "swap"
when = "flip"
set.x = "y"
set.y = "x"
emit = ["new_x","new_y"]
[[rule]]
name = "step"
when = "True"
set.x = "min(30,x+1)"
set.y = "min(30,y+2)"
emit = ["new_x","new_y"]
"""


class Record(unittest.TestCase):
    def test_roundtrip(self):
        for text in (PAIR, TOTALS, TOTALS.replace("blue", r"\u007f🦜雪")):
            f = parse_flow(text)
            self.assertEqual(parse_flow(f.source()), f)
            self.assertEqual(parse_flow(f.source()).source(), f.source())
        a = parse_flow(TOTALS)
        self.assertEqual(a.identity, parse_flow(TOTALS.replace("fits", "within")).identity)
        self.assertEqual(a.identity, parse_flow(TOTALS.replace("accumulate", "accum")).identity)
        self.assertNotEqual(
            a.identity,
            parse_flow(
                TOTALS.replace("bucket:u32", "key:u32").replace('"bucket"', '"key"')
            ).identity,
        )
        self.assertNotEqual(a.identity, parse_flow(TOTALS.replace("4096", "2048")).identity)
        self.assertNotEqual(
            a.interface, parse_flow(TOTALS.replace('set.label = "hash32"', "")).interface
        )
        b = parse_flow(TOTALS.replace('set.peak = "max(peak, amount)"', 'set.peak = "peak"'))
        self.assertEqual(a.interface, b.interface)
        self.assertNotEqual(a.identity, b.identity)
        self.assertEqual(a.words, 4096 * 4)
        self.assertEqual(a.summary()["frames"]["full"], [])

    def test_bad_programs(self):
        for before, after, code in [
            ("flow = 1", "flow = true", "flow_format"),
            ("flow = 1", "flow = 1\nbogus = 8", "flow_format"),
            ("flow = 1", "flow = 1\nflow = 1", "flow_format"),
            ("read.stdin", "read.file", "effect"),
            ("write.stdout", "read.stdin", "effect"),
            ("read.stdin", "read.journal", "effect"),
            ("input =", "input = 3 #", "flow_format"),
            ("4096", "100000", "flow_format"),
            ("peak:u32", "amount:u32", "duplicate"),
            ("amount:u32", "new_amount:u32", "bad_name"),
            ("amount:u32", "amount:i64", "bad_type"),
            ('"bucket"', '"total"', "unbound"),
            ("set.seen", "set.nchars", "flow_format"),
            ('"total + amount"', '"new_seen"', "unbound"),
            ('"total + amount"', '"@?"', "hole"),
            ("fits:bool", "fits:u32", "type"),
            ('when = "True"', 'when = "False"', "flow_format"),
            ("peak <= total", "peak <= bucket", "unbound"),
            ("set.peak =", "set.peak = 1 #", "flow_format"),
            ("nchars > 0", "print()", "syntax"),
            ("nchars > 0", "int('2')", "syntax"),
        ]:
            with self.subTest(after=after), self.assertRaisesRegex(Fault, code):
                parse_flow(TOTALS.replace(before, after))
        raw = read_toml(PAIR)
        raw["rule"] *= 17
        with self.assertRaises(Fault):
            resolve(raw)
        with self.assertRaisesRegex(Fault, "limit"):
            parse_flow("#" * 131073)

    def test_frames(self):
        source = b"ab\n\n" + b"1" * 4096 + b"\n" + b"2" * 5000 + b"\nok\nno-final"
        for size in (1, 2, 7, 32, 4095, 4096, 4097, 65536):
            self.assertEqual(
                list(frames(source[i : i + size] for i in range(0, len(source), size))),
                [b"ab", b"", b"1" * 4096, None, b"ok", None],
            )
        self.assertEqual(list(frames([])), [])
        self.assertEqual(list(frames([b"x" * 5000])), [None])

    def test_utf8(self):
        self.assertEqual(text_info(b"hello", 10), (5, 5, 0x4F9F2CAB))
        self.assertEqual(text_info("🐚é".encode(), 6)[:2], (6, 2))
        for b in (
            b"\x80",
            b"\xc0\x80",
            b"\xe0\x80\x80",
            b"\xed\xa0\x80",
            b"\xf4\x90\x80\x80",
            b"\xf5\x80\x80\x80",
            b"\xf1\x80",
            b"\xfe",
            b"\xff",
            b"x\0",
            b"\n",
            b"\r",
            b"\t",
            b"x" * 11,
        ):
            with self.subTest(b=b), self.assertRaises(Rejected):
                text_info(b, 10)

    def test_output_atomic(self):
        f = parse_flow(TOTALS)
        m = Machine(f)
        self.assertEqual(m.reply(b"1\t0\t4294967295\tx"), b"0\t4294967295\t1\t4294967295\t1\n")
        saved = m.snapshot()
        for bad, reason in [
            (b"", "frame"),
            (b"2\t0\t5\tfoo", "schema"),
            (b"01\t0\t5\tfoo", "frame"),
            (b"1\t-2\t1\ta", "frame"),
            (b"1\t0\t4294967296\tz", "type"),
            (b"1\t0\t0\t", "requires"),
            (b"1\t4096\t0\tx", "bounds"),
            (b"1\t0\t1\t\xed\xa0\x80", "text"),
            (b"1\t0\t0\t" + b"A" * 97, "text"),
        ]:
            self.assertEqual(m.reply(bad), f"!{reason}\n".encode())
            self.assertEqual(m.snapshot(), saved)
        self.assertEqual(m.reply(b"1\t0\t1\tx"), b"1\t4294967295\t1\t4294967295\t1\n")
        self.assertEqual(m.snapshot(), saved)
        self.assertEqual(m.reply("1\t1\t9\t茶".encode()), b"0\t9\t1\t9\t1\n")

    def test_two_tables(self):
        m = Machine(parse_flow(PAIR))
        self.assertEqual(m.reply(b"2\t1\t0\t42"), b"1\t2\n")
        self.assertEqual(m.reply(b"2\t1\t1\t42"), b"2\t1\n")
        self.assertEqual(m.reply(b"2\t0\t1\t42"), b"0\t0\n")
        self.assertEqual(m.reply(b"2\t0\t2\t42"), b"!type\n")
        self.assertEqual(m.reply(b"2\t0\t0\t256"), b"!type\n")
        self.assertEqual(m.reply(b"2\t2\t1\t42"), b"!bounds\n")
        m = Machine(parse_flow(PAIR.replace('set.y = "min(30,y+2)"', 'set.y = "31"')))
        saved = m.snapshot()
        self.assertEqual(m.reply(b"2\t1\t0\t0"), b"!invariant\n")
        self.assertEqual(m.snapshot(), saved)
        m = Machine(parse_flow(PAIR.replace("out_left == new_x", "out_left == 0")))
        saved = m.snapshot()
        self.assertEqual(m.reply(b"2\t1\t0\t0"), b"!ensures\n")
        self.assertEqual(m.snapshot(), saved)
        m = Machine(parse_flow(PAIR.replace('set.y = "min(30,y+2)"', 'set.y = "1 // x"')))
        saved = m.snapshot()
        with self.assertRaisesRegex(Fault, "zero_divisor"):
            m.apply(b"2\t1\t0\t0")
        self.assertEqual(m.snapshot(), saved)

    def test_explicit_handles(self):
        f = parse_flow(PAIR)
        data, writer = io.BytesIO(b"2\t1\t0\t3\n2\t1\t1\t4\nbad"), io.BytesIO()
        for streams in (
            {},
            {STDIO[0]: data},
            {STDIO[0]: data, STDIO[1]: data},
            {**dict(zip(STDIO, [data, writer], strict=True)), "disk": writer},
        ):
            with self.assertRaisesRegex(Fault, "effect"):
                serve(f, streams)
        self.assertEqual(data.tell(), 0)
        serve(f, dict(zip(STDIO, [data, writer], strict=True)))
        self.assertEqual(writer.getvalue(), b"1\t2\n2\t1\n!frame\n")
        self.assertEqual(decode(f, sample_frame(f)), (0, True, 9))


@unittest.skipIf(z is None, "solver optional")
class Induction(unittest.TestCase):
    def test_valid(self):
        for text in (PAIR, TOTALS):
            proof = verify_flow(parse_flow(text))
            self.assertEqual(proof["status"], "proved", proof)
            self.assertIn("guarded", {g["status"] for g in proof["obligations"]})
        self.assertEqual(verify_flow(parse_flow(PAIR), 0)["status"], "unknown")
        with patch("axiom.flow_verify.z", None):
            self.assertEqual(verify_flow(parse_flow(PAIR))["status"], "unsupported")

    def test_replays(self):
        for before, after, status, code in [
            ("min(30,x+1)", "x+1", "refuted", "invariant"),
            ("min(30,x+1)", "4294967295+x", "refuted", "overflow"),
            ("out_left == new_x", "out_left == x", "refuted", "postcondition"),
            ("x <= 30", "x == 8", "refuted", "invariant"),
            ("x <= 30", "5 // x < 30", "refuted", "zero_divisor"),
            ('key = "target"', 'key = "target + 1"', "refuted", "overflow"),
            ('when = "flip"', 'when = "False"', "refuted", "vacuous"),
            ("[0,true,9]", "[3,true,9]", "unknown", "flow_sample"),
        ]:
            q = verify_flow(parse_flow(PAIR.replace(before, after)))
            self.assertEqual((q["status"], q["code"]), (status, code), q)
            if code not in ("vacuous", "flow_sample"):
                self.assertTrue(q["replayed"], q)

    def test_path_guard(self):
        changed = PAIR.replace('when = "flip"', 'when = "flip and x != 0 and 1//x <= 1"').replace(
            "not flip", "not flip or x == 0"
        )
        self.assertEqual(verify_flow(parse_flow(changed))["status"], "proved")
        bad = changed.replace("x != 0 and ", "")
        self.assertEqual(verify_flow(parse_flow(bad))["code"], "zero_divisor")
