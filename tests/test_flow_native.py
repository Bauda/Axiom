import io
import os
import random
import subprocess
import tempfile
import unittest
from pathlib import Path

from axiom.core import Fault
from axiom.flow import STDIO, parse_flow
from axiom.flow_native import build_flow, compile_flow
from axiom.flow_runtime import serve
from axiom.native import llvm
from axiom.verify import z

BASIC = """
flow = 1
name = "switches"
schema = 4294967295
effects = ["read.stdin","write.stdout"]
input = "target:u32 flip:bool k:u8"
output = "left:u8 right:u8 flag:bool"
ensures = "out_left == new_x and out_right == new_y"
[[table]]
name = "left"
rows = 3
key = "target"
fields = "x:u8 flag:bool"
[[table]]
name = "right"
rows = 2
key = "target"
fields = "y:u8"
[[rule]]
name = "swap"
when = "flip"
set.x = "y"
set.y = "x"
set.flag = "not flag"
emit = ["new_x","new_y","new_flag"]
[[rule]]
name = "change"
when = "True"
set.x = "k"
set.y = "x"
emit = ["new_x","new_y","flag"]
"""
TEXT = (Path(__file__).resolve().parents[1] / "examples/flows/utf8.axf").read_text(encoding="utf-8")


@unittest.skipIf(llvm is None or z is None, "native and solver extras")
class NativeFlow(unittest.TestCase):
    def compare(self, flow, data, opts=(0, 3)):
        reference = io.BytesIO()
        serve(flow, dict(zip(STDIO, [io.BytesIO(data), reference], strict=True)))
        with tempfile.TemporaryDirectory() as work:
            for opt in opts:
                exe = Path(work) / ("f" + str(opt) + (".exe" if os.name == "nt" else ""))
                info = build_flow(flow, exe, opt)
                self.assertEqual(info["object"]["inputs"]["abi"], "owned32-v1")
                for args in ([], ["--bad"]):
                    r = subprocess.run(
                        [exe, *args], input=b"1\t0\tx\n", capture_output=True, timeout=10
                    )
                    self.assertEqual((r.returncode, r.stdout), (2, b""))
                r = subprocess.run([exe, "--stdio"], input=data, capture_output=True, timeout=20)
                self.assertEqual(r.returncode, 0, r.stderr[:200])
                wanted = reference.getvalue()
                if r.stdout != wanted:
                    a, b = r.stdout.splitlines(), wanted.splitlines()
                    for i, (left, right) in enumerate(zip(a, b, strict=False)):
                        if left != right:
                            self.fail(f"record {i} at opt={opt}, {left!r} != {right!r}")
                    self.fail(f"output lengths disagree {len(r.stdout)} != {len(wanted)}")
                with self.assertRaisesRegex(Fault, "output_exists"):
                    build_flow(flow, exe, opt)

    def test_numeric(self):
        rng = random.Random(31041)
        frames = [
            b"",
            b"1",
            b"1\t",
            b"4294967296\t",
            b"4294967295\t0\t0\t255\t",
            b"4294967295\t0\t0\t256",
            b"4294967295\t0\t2\t0",
            b"4294967295\t0\t1\t000",
            b"4294967295\t0\t1\t 5",
            b"\0",
            b"4294967295\t0\t0\t255\r",
        ]
        frames.extend(
            f"4294967295\t{rng.randrange(4)}\t{rng.randrange(2)}\t{rng.randrange(256)}".encode()
            for _ in range(5000)
        )
        self.compare(parse_flow(BASIC), b"\n".join(frames) + b"\nend")

    def test_text_and_fragmentation(self):
        rng = random.Random(8114)
        special = [
            b"",
            b"a" * 4092,
            b"b" * 4093,
            b"c" * (3 * 65536),
            b"bad\0",
            b"\xed\xa0\x80",
            b"\xf4\x8f\xbf\xbf",
            "🧩ß南".encode(),
        ]
        special.extend(rng.randbytes(i % 7) for i in range(512))
        data = b"".join(b"1\t0\t" + s + b"\n" for s in special) + b"1\t0\tno newline"
        self.compare(parse_flow(TEXT), data)

    def test_totals(self):
        source = Path(__file__).resolve().parents[1] / "examples/flows/totals.axf"
        data = b"1\t1\t4294967295\tx\n1\t1\t1\tx\n1\t4096\t2\tt\n1\t0\t0\t\n1\t1\t0\t\xff\n1\t1\t0\tx\n"
        self.compare(parse_flow(source.read_text(encoding="utf-8")), data, opts=(3,))

    def test_unverified(self):
        f = parse_flow(BASIC.replace('set.x = "k"', 'set.x = "k+1"'))
        with self.assertRaisesRegex(Fault, "unverified"):
            compile_flow(f)
        ir = compile_flow(parse_flow(BASIC)).source_ir
        for prohibited in (
            " inbounds ",
            " nsw ",
            " nuw ",
            " noalias ",
            "unreachable",
            "malloc",
            "alloca i8,",
            " undef ",
        ):
            self.assertNotIn(prohibited, ir)
