"""Exhaustive interpreter checks are independent of symbolic translation."""

import itertools
import random
import unittest
from unittest.mock import patch

from axiom.cli import dispatch
from axiom.core import Fault
from axiom.evaluate import run
from axiom.exhaustive import cardinality, complete
from axiom.familiar import contract, revise
from axiom.parse import parse
from axiom.projection import infix
from axiom.reference import lookup
from axiom.verify import verify, z


class Finite(unittest.TestCase):
    def test_domain_and_counts(self):
        field = parse(lookup("get", query="recipe.enumerate")["source"])
        self.assertEqual(cardinality(field), 256)
        with (
            patch("axiom.verify.z", None),
            patch("axiom.cli.read_source", return_value=field.source()),
        ):
            report = dispatch(["verify", "-", "--enumerate"])
            self.assertEqual(report["status"], "proved")
            self.assertEqual(
                (report["domain"], report["pre_checked"], report["admitted"], report["executed"]),
                (256, 256, 128, 128),
            )
            self.assertEqual(report["solver_calls"], 0)
            self.assertEqual(
                dispatch(["verify", "-", "--enumerate", "--timeout-ms", "0"])["code"], "timeout"
            )
            self.assertEqual(dispatch(["verify", "-"])["code"], "solver_missing")
            for opts in (
                ["--enumerate", "1"],
                ["--enumerate", "--timeout-ms", "true"],
                ["--wrong"],
            ):
                with self.assertRaisesRegex(Fault, "usage"):
                    dispatch(["verify", "-", *opts])
        self.assertEqual(complete(parse("def f -> bool effects pure body true"))["executed"], 1)
        self.assertEqual(complete(field.put("?"))["code"], "hole")
        self.assertNotEqual(complete(field)["key"], verify(field)["key"])

    def test_limits(self):
        full = parse("def f x:u8 y:u8 -> bool effects pure pre lt x y body true")
        report = complete(full, 20000)
        self.assertEqual(report["pre_checked"], 65536)
        self.assertEqual(report["executed"], 32640)
        self.assertEqual(report["status"], "proved")
        for inputs in ("x:u32", "x:u8 y:u8 z:bool", "x:i64"):
            d = parse(f"def f {inputs} -> bool effects pure pre false body true")
            report = complete(d)
            self.assertEqual(
                (report["status"], report["code"], report["pre_checked"]),
                ("unsupported", "limit", 0),
            )
        with patch("axiom.exhaustive.itertools.product", return_value=iter([(0, 3)])):
            self.assertEqual(complete(full)["status"], "inconsistent")

    def test_replay_and_entry_priority(self):
        for suffix, expected in [
            ("pre false body div 1 0", "vacuous"),
            ("pre eq div 1 sub 255 x 0 body div 1 0", "zero_divisor"),
            ("body add x 1", "overflow"),
            ("body shl 1 x", "shift_range"),
            ("post lt result 255 body x", "postcondition"),
            ("post eq result div 1 x body 0", "zero_divisor"),
            ("pre gt x 0 body div 1 x", "proved"),
        ]:
            with self.subTest(suffix=suffix):
                d = parse("def f x:u8 -> u8 effects pure " + suffix)
                r = complete(d)
                self.assertEqual(r.get("code", r["status"]), expected)
                if expected not in ("vacuous", "proved"):
                    self.assertTrue(r["replayed"])
                    with self.assertRaisesRegex(Fault, expected):
                        run(d, (r["witness"]["x"],))
                if suffix.startswith("pre eq"):
                    self.assertTrue(r["at"].startswith("pre"))
                    self.assertEqual(r["witness"]["x"], 255)

    def test_literals(self):
        base = parse("def f x:u8 -> bool effects pure body false")
        for collection in ("(4,6,6)", "{4,6,6}", "[4,6,6]"):
            d = infix(base, "x not in " + collection)
            self.assertTrue(all(run(d, (i,)) == (i not in {4, 6}) for i in range(256)))
        for bad in (
            "x in {}",
            "x in {x}",
            "x in [False,1]",
            "x in {1,False}",
            "x in {*items}",
            "x in [x for x in t]",
        ):
            with self.assertRaises(Fault):
                contract(base, "return " + bad)
        flags = parse("def flag a:bool b:bool c:bool -> bool effects pure body false")
        d = infix(flags, "a ^ (b ^ (not c))")
        for args in itertools.product((False, True), repeat=3):
            a, b, c = args
            self.assertEqual(run(d, args), a ^ (b ^ (not c)))
        with self.assertRaises(Fault):
            infix(flags, "a ^ 1")

    @unittest.skipIf(z is None, "solver optional")
    def test_literal_projections(self):
        base = parse("def f x:u8 -> bool effects pure body false")
        for collection in ("{2,5,11}", "[2,5,11]"):
            d, _ = revise(base, f"return x in {collection}")
            self.assertEqual(complete(d)["executed"], 256)
            self.assertEqual([i for i in range(256) if run(d, (i,))], [2, 5, 11])
        flags = parse("def f a:bool b:bool -> bool effects pure body false")
        d, _ = revise(flags, "return a ^ b")
        self.assertTrue(run(d, (False, True)))
        with self.assertRaisesRegex(Fault, "intent_unproved"):
            revise(base, "return False ^ (1 // x == 0)")

    @unittest.skipIf(z is None, "solver optional")
    def test_mixed_widths(self):
        rng = random.Random(104992)
        for mask in [0, 1, 2, 255, 256, 2**32 - 1, *rng.sample(range(257), 8)]:
            for op in ("band", "bor", "bxor"):
                with self.subTest(mask=mask, op=op):
                    d = parse(
                        "def f x:u8 -> u8 effects pure post eq band result 15 band x 15 "
                        f"body to_u8 {op} to_u32 x {mask}"
                    )
                    symbolic = verify(d)
                    finite = complete(d)
                    self.assertEqual(symbolic["status"], finite["status"])
                    self.assertIn(finite["status"], ("proved", "refuted"))
                    if symbolic["status"] == "refuted":
                        self.assertTrue(symbolic["replayed"])
                        self.assertTrue(finite["replayed"])
        for src, expected in [
            ("post eq to_u32 result band to_u32 x 7 body band x 7", "proved"),
            ("post eq to_u32 result band to_u32 x 7 body bor x 7", "refuted"),
            ("post eq to_u8 bor to_u32 x 256 result body x", "refuted"),
            ("post eq int result add int x 256 body x", "refuted"),
        ]:
            d = parse("def f x:u8 -> u8 effects pure " + src)
            self.assertEqual(complete(d)["status"], expected)
            self.assertEqual(verify(d)["status"], expected)
