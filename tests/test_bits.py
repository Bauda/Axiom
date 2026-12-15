import itertools
import subprocess
import tempfile
import unittest
from pathlib import Path

from axiom.core import Fault
from axiom.evaluate import run
from axiom.familiar import revise
from axiom.native import build, llvm
from axiom.parse import parse
from axiom.projection import infix
from axiom.verify import verify, z


def word(body, ty="u8"):
    return parse(f"def f x:{ty} y:{ty} -> {ty} effects pure body {body}")


class Bits(unittest.TestCase):
    def test_strict(self):
        for op in ("band", "bor", "bxor", "shl", "shr"):
            with self.assertRaises(Fault):
                word(op + " x y", "i64")
            with self.assertRaises(Fault):
                word(op + " x y", "bool")
            for t, n in (("u8", 8), ("u32", 32)):
                d = word(op + " x y", t)
                self.assertEqual(parse(d.source()), d)
                if op in ("shl", "shr"):
                    with self.assertRaises(Fault) as ctx:
                        run(d, (0, n))
                    self.assertEqual(ctx.exception.code, "shift_range")
        with self.assertRaises(Fault):
            run(word("shl x y"), (128, 1))
        self.assertEqual(infix(word("?"), "(x & 1) << y"), word("shl band x 1 y"))

    @unittest.skipIf(z is None, "solver optional")
    def test_proof(self):
        for t, n in (("u8", 8), ("u32", 32)):
            for expr, code in [
                ("shl x y", "shift_range"),
                ("shr x y", "shift_range"),
                (f"shl x {n}", "shift_range"),
                (f"shr 0 {n}", "shift_range"),
                (f"shl x {n - 1}", "overflow"),
                (f"if lt y {n} shl x y 0", "overflow"),
                (f"if lt y {n} shl 1 y 0", "proved"),
                (f"if lt y {n} shr x y 0", "proved"),
                (f"if lt y {n} shl shr x y y 0", "proved"),
            ]:
                p = verify(word(expr, t))
                self.assertEqual(p.get("code", p["status"]), code, (expr, p))
                if code != "proved":
                    self.assertTrue(p["replayed"])
        self.assertEqual(
            verify(parse("def f x:u32 -> u32 effects pure post eq result x body bxor bxor x 5 5"))[
                "status"
            ],
            "proved",
        )

    @unittest.skipIf(z is None or llvm is None, "native optional")
    def test_exhaustive(self):
        d = word("if ge y 8 bxor x y bor band x 3 shl shr x y y")
        pairs = list(itertools.product(range(256), repeat=2))
        expected = [x ^ y if y >= 8 else (x & 3) | ((x >> y) << y) for x, y in pairs]
        self.assertEqual([run(d, c) for c in pairs], expected)
        data = "".join(f"{x} {y}\n" for x, y in pairs)
        with tempfile.TemporaryDirectory() as work:
            for opt in (0, 3):
                path = Path(work) / f"bits{opt}.exe"
                build(d, path, opt)
                p = subprocess.run(
                    [str(path), "--batch"],
                    text=True,
                    input=data,
                    capture_output=True,
                    timeout=20,
                    check=True,
                )
                self.assertEqual(list(map(int, p.stdout.splitlines())), expected)

    @unittest.skipIf(z is None, "solver optional")
    def test_checked_shift_under_mask(self):
        for ty, width in (("u8", 8), ("u32", 32)):
            x = z.BitVec("x", width)
            for n in range(width):
                check = z.Solver()
                check.add(z.LShR(x, n) != z.UDiv(x, 1 << n))
                self.assertEqual(check.check(), z.unsat)
            for op in ("band", "bor", "bxor"):
                for body in (f"{op} shr x y 1", f"{op} 1 shr x y"):
                    p = verify(word(body, ty))
                    self.assertEqual(p["code"], "shift_range")
                    self.assertTrue(p["replayed"])
                    safe = verify(word(f"if lt y {width} {body} 0", ty))
                    self.assertEqual(safe["status"], "proved", safe)
        p = verify(
            parse(
                "def f x:u32 y:u32 -> u32 effects pure pre lt y 32 post eq result 0 body band shr x y 1"
            )
        )
        self.assertEqual(p["code"], "postcondition")
        self.assertTrue(p["replayed"])
        self.assertEqual((p["witness"]["x"] >> p["witness"]["y"]) & 1, 1)

    @unittest.skipIf(z is None, "solver optional")
    def test_width_boundaries(self):
        prefix = "def f x:u32 -> u8 effects pure "
        for suffix, expected in [
            ("body to_u8 bor x 256", "overflow"),
            ("body to_u8 band x 255", "proved"),
            ("post lt result 128 body bor to_u8 band x 255 128", "postcondition"),
            ("post lt int result 256 body to_u8 band x 255", "proved"),
            ("post eq int result int x body to_u8 band x 255", "postcondition"),
            ("post eq to_u32 result x body to_u8 band x 255", "postcondition"),
            ("post eq to_u32 result band x 255 body to_u8 band x 255", "proved"),
        ]:
            p = verify(parse(prefix + suffix))
            self.assertEqual(p.get("code", p["status"]), expected, (suffix, p))
            if expected != "proved":
                self.assertTrue(p["replayed"])
        # A failed cast in a postcondition cannot create a valid output.
        bad = parse("def f x:u32 -> u8 effects pure post eq result to_u8 bor x 256 body 0")
        self.assertEqual(verify(bad)["code"], "overflow")

    @unittest.skipIf(z is None, "solver optional")
    def test_function_projection(self):
        d, _ = revise(word("?", "u32"), "if x>=256 or y>=256: return 65536\nreturn x<<8 | y")
        for a, b in itertools.product((0, 1, 7, 255, 256, 2**32 - 1), repeat=2):
            self.assertEqual(run(d, (a, b)), a * 256 + b if max(a, b) < 256 else 65536)
        for text in ("return x<<8|y", "return 1<<y", "x+=1\nreturn x", "a+=1\nreturn a"):
            with self.assertRaises(Fault):
                revise(word("?", "u32"), text)
        shifted, _ = revise(word("?", "u32"), "a=x//4\nif y>99:\n    a+=7\nreturn a")
        self.assertEqual(run(shifted, (8, 100)), 9)
        self.assertEqual(run(shifted, (9, 99)), 2)

    @unittest.skipIf(z is None, "solver optional")
    def test_capped_comparison(self):
        draft = parse("def f x:u32 y:u32 -> bool effects pure body ?")
        for text in ("return x*y<=109", "return 109>=x*y"):
            d, e = revise(draft, text)
            self.assertEqual(e["intent"]["mode"], "capped")
            for a, b in itertools.product((0, 1, 2, 54, 55, 108, 109, 110, 2**32 - 1), repeat=2):
                self.assertEqual(run(d, (a, b)), a * b <= 109)
        # A capped value cannot stand in for the actual product in an integer result.
        with self.assertRaises(Fault):
            revise(word("?", "u32"), "return x*y")

    @unittest.skipIf(z is None, "solver optional")
    def test_mask_repairs(self):
        base = parse("def f x:u32 change:bool -> u32 effects pure body x")
        for mask in (1, 31, 2**31):
            set_bit, _ = revise(
                base, f"if change and (x & {mask}) == 0: return x | {mask}", delta=True
            )
            clear, _ = revise(base, f"if change: return x & ~{mask}", delta=True)
            for x in (0, 1, 7, 8, 15, 31, 255, 2**31, 2**32 - 1):
                for flag in (True, False):
                    self.assertEqual(
                        run(set_bit, (x, flag)), x | mask if flag and (x & mask) == 0 else x
                    )
                    self.assertEqual(run(clear, (x, flag)), x & ~mask if flag else x)
        with self.assertRaises(Fault):
            revise(base, "return ~x")
        with self.assertRaises(Fault):
            revise(base, "return x & ~4294967296")

    @unittest.skipIf(z is None, "solver optional")
    def test_logical_intermediates_do_not_wrap(self):
        for term in ("add int x 4294967296", "int 4294967296", "int -1", "sub int x 4294967296"):
            proof = verify(
                parse(f"def f x:u32 -> u32 effects pure post eq int result {term} body bor x 0")
            )
            self.assertEqual(proof["code"], "postcondition", proof)
            self.assertTrue(proof["replayed"])
        from axiom.synthesis import solve

        err = solve(
            parse("def f x:u32 -> u32 effects pure post eq band result 2147483647 0 body ?")
        )
        self.assertEqual(err["code"], "ambiguous", err)
        self.assertEqual(set(err["alternatives"]), {0, 2**31})
