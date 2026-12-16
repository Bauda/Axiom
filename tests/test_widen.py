import itertools
import tempfile
import unittest
from pathlib import Path

from axiom.core import Fault
from axiom.demo import batch
from axiom.evaluate import run
from axiom.module_native import build_module
from axiom.modules import resolve
from axiom.native import build, compile_object, llvm
from axiom.parse import parse
from axiom.verify import verify, z
from axiom.widen import logical_width
from bench.logical import HALF, split

SMALL = "def offset x:u32 y:u32 -> u32 effects pure pre le add int x int y 4294967295 body add x y"
LARGE = "def f x:i64 y:i64 -> i64 effects pure pre "
TOO_WIDE = LARGE + "le mul mul mul mul int x int x int x int x int x 3 body 0"


class Width(unittest.TestCase):
    def test_bounds_and_nested_tests(self):
        self.assertEqual(logical_width(parse(SMALL).pre), 64)
        self.assertEqual(logical_width(parse(LARGE + "gt int x 0 body x").pre), 128)
        d = parse(LARGE + "ge int to_u8 min max mul mul int x int x int x 0 255 3 body x")
        self.assertEqual(logical_width(d.pre), 256)
        with self.assertRaisesRegex(Fault, "native_unsupported") as fault:
            logical_width(parse(TOO_WIDE).pre)
        self.assertGreater(fault.exception.info["bits"], 256)

    def test_expected_limbs(self):
        for wide, bits, base in [(False, 121, HALF), (True, 189, 2 * HALF)]:
            for n in range(bits + 1):
                for v in (1 << n, -(1 << n), (1 << n) - 1):
                    ds = split(v, wide)
                    self.assertTrue(all(-HALF <= d < HALF for d in ds))
                    self.assertEqual(v, sum(k * base**i for i, k in enumerate(ds)))


@unittest.skipUnless(llvm and z, "native extras")
class Native(unittest.TestCase):
    def same(self, d, xs):
        expected = []
        for x in xs:
            try:
                expected.append(str(run(d, x)).lower())
            except Fault as e:
                expected.append({"input": "!2", "precondition": "!3"}[e.code])
        with tempfile.TemporaryDirectory() as work:
            for opt in (0, 3):
                path = Path(work) / f"wide{opt}.exe"
                build(d, path, opt)
                self.assertEqual(batch(path, xs), expected)
        return expected

    def test_exact_offset_and_module_entry(self):
        xs = list(itertools.product((-1, 0, 1, 7, 2**32 - 2, 2**32 - 1, 2**32), repeat=2))
        expected = self.same(parse(SMALL), xs)
        graph = resolve(dict(format=1, entry="clock.offset", bindings={"clock.offset": SMALL}))
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "offset.exe"
            build_module(graph, path)
            self.assertEqual(batch(path, xs), expected)
            self.assertEqual(batch(path, [(1, 4294967295), (1, 4294967294)]), ["!3", "4294967295"])

    def test_sign_rounding_and_short_circuit(self):
        values = (-HALF, -HALF + 1, -7, -3, -1, 0, 1, 2, 7, HALF - 1)
        xs = list(itertools.product(values, repeat=2))
        for test in (
            "or eq y 0 lt div int x int y 0",
            "and ne y 0 lt mod mul mul int x int x int x int y 0",
            "le if eq y 0 int x div mul int x int x int y -2",
        ):
            self.same(parse(LARGE + test + " body x"), xs)
        self.assertEqual(run(parse(LARGE + "eq div int x int y -1 body y"), (1, -2)), -2)

    def test_checked_cast_and_machine_guards(self):
        src = LARGE + "le to_u8 min 255 max 0 add int x int y 23 body y"
        xs = list(itertools.product((-HALF, -1, 0, 1, 23, 24, 255, HALF - 1), repeat=2))
        self.same(parse(src), xs)
        for test in (
            "eq to_u8 int x 0",
            "lt to_i64 add int x int y 0",
            "lt int add x 1 int y",
            "eq mod int x int y 3",
        ):
            d = parse(LARGE + test + " body x")
            self.assertEqual(verify(d)["status"], "refuted")
            with self.assertRaisesRegex(Fault, "unverified"):
                compile_object(d)
        with self.assertRaisesRegex(Fault, "native_unsupported"):
            compile_object(parse(TOO_WIDE))
