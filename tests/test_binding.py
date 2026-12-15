"""Regression cases for word updates, eager operands and simultaneous local bindings."""

import itertools
import unittest
from unittest.mock import patch

from axiom.core import Fault
from axiom.evaluate import run
from axiom.familiar import contract, revise
from axiom.parse import parse
from axiom.projection import exact, infix
from axiom.synthesis import reuse_witness, solve
from axiom.verify import verify, z


def pair():
    return parse("def pair a:u32 b:u32 -> u32 effects pure body ?")


class Restrictions(unittest.TestCase):
    def test_denials(self):
        for edit in (
            "x, x = a, b",
            "x, y = a",
            "x, y = [a,b]",
            "x, y, z = a,b",
            "x, *r = a,b",
            "x, (y,z) = a,(a,b)",
            "x, y = z,a",
            "x, y = a,x",
            "x, min = a,b",
            "x, previous = a,b",
            "x ^= a",
            "a **= b",
        ):
            with self.subTest(edit=edit), self.assertRaises(Fault):
                contract(pair(), edit + "\nreturn a")
        with self.assertRaises(Fault):
            contract(pair().put("a"), "x, prior = a,b\nreturn x", delta=True)
        for text in ("return a and b", "return a or b", "return True & a"):
            with self.subTest(text=text), self.assertRaises(Fault):
                contract(pair(), text)
        with self.assertRaises(Fault):
            infix(pair(), "a if b else 2")


@unittest.skipIf(z is None, "solver optional")
class Values(unittest.TestCase):
    def test_before_bindings(self):
        d, _ = revise(pair(), "a,b=b,a\na,b=b & 7,a & 3\nreturn a * 4 + b")
        for a, b in itertools.product((0, 1, 7, 9, 2**32 - 1), repeat=2):
            self.assertEqual(run(d, (a, b)), (a & 7) * 4 + (b & 3))
        d, _ = revise(pair(), "a,b=b,a\nreturn b")
        self.assertEqual(run(d, (29, 61)), 29)
        with self.assertRaises(Fault):
            revise(pair(), "x,y = a, 1//b\nreturn x")
        # A missing definition on either path cannot be filled by the other.
        with self.assertRaises(Fault):
            revise(pair(), "if b: x,y = a,b\nreturn y")

    def test_chained_bit_updates(self):
        text = """a &= 31
a |= 64
a ^= 3
a <<= 2
a >>= 1
return a"""
        d, _ = revise(pair(), text)
        for x in range(256):
            self.assertEqual(run(d, (x, 0)), (((x & 31) | 64) ^ 3) * 2)
        for operation in ("a <<= 1", "a >>= 32", "a <<= b", "a |= (b + 1)"):
            with self.subTest(operation=operation), self.assertRaises(Fault):
                revise(pair(), operation + "\nreturn 0")

    def test_lazy_numeric_tests(self):
        d, _ = revise(pair(), "if a and (b or not a): return 4\nreturn 3 if a else 5")
        for a, b in itertools.product((0, 1, 2**32 - 1), repeat=2):
            self.assertEqual(run(d, (a, b)), 4 if a and b else 3 if a else 5)
        d, _ = exact(pair(), "0 if not b else a // b")
        self.assertEqual(run(d, (2, 0)), 0)
        self.assertEqual(run(d, (6, 3)), 2)
        signed = parse("def f x:i64 -> bool effects pure body ?")
        d, _ = revise(signed, "return not x")
        for x in (-(2**63), -1, 0, 1, 2**63 - 1):
            self.assertEqual(run(d, (x,)), x == 0)

    def test_boolean_eagerness(self):
        d = parse("def f x:bool y:bool z:bool -> bool effects pure body ?")
        for fn in (infix, lambda d, s: exact(d, s)[0], lambda d, s: revise(d, s)[0]):
            n = fn(d, "(x | y) & (x ^ z)")
            for a, b, c in itertools.product((False, True), repeat=3):
                self.assertIs(run(n, (a, b, c)), (a | b) & (a ^ c))
        unsafe = parse("def f q:u32 -> bool effects pure body ?")
        for text in ("False & (1 // q > 0)", "True | (1 // q > 0)", "True ^ (1 // q > 0)"):
            with self.subTest(text=text):
                self.assertEqual(verify(infix(unsafe, text))["code"], "zero_divisor")
                with self.assertRaises(Fault):
                    revise(unsafe, text)
        self.assertIs(run(revise(unsafe, "return q == 0 or 1 // q > 0")[0], (0,)), True)

    def test_reuse_screen(self):
        base = parse("def f x:u8 -> u8 effects pure pre gt x 0 body div 24 x")
        goal = parse("def f x:u8 -> u8 effects pure pre gt x 0 post eq result x body ?")
        sample = reuse_witness(goal, base)
        self.assertGreater(sample["witness"]["x"], 0)
        self.assertNotEqual(sample["original"], sample["witness"]["x"])
        proof = solve(goal, base)
        self.assertEqual(proof["status"], "proved")
        self.assertTrue(proof["tried"][0]["replayed"])
        self.assertEqual(run(parse(proof["source"]), (3,)), 3)

    def test_no_sample_is_a_proof(self):
        base = parse("def f x:u8 -> u8 effects pure body x")
        goal = parse("def f x:u8 -> u8 effects pure post eq result if eq x 19 3 x body ?")
        self.assertIsNone(reuse_witness(goal, base))
        proof = solve(goal, base)
        self.assertEqual(proof["tried"][0]["status"], "refuted")
        self.assertNotIn("replayed", proof["tried"][0])
        self.assertEqual(run(parse(proof["source"]), (19,)), 3)
        with patch("axiom.synthesis.reuse_witness", return_value=None):
            self.assertEqual(solve(goal, base)["id"], proof["id"])


class ProofChoice(unittest.TestCase):
    @unittest.skipIf(z is None, "solver optional")
    def test_stronger_query_and_conservative_fallback(self):
        old = parse("def f x:u8 -> u8 effects pure body x")
        exact_goal = parse(
            "def f x:u8 -> u8 effects pure post if lt x 3 eq result 7 eq x result body ?"
        )
        data = solve(exact_goal, old)
        self.assertEqual(data["uniqueness"], "independent")
        with patch("axiom.synthesis.equation_shape", return_value=False):
            ordinary = solve(exact_goal, old)
        self.assertEqual(ordinary["uniqueness"], "preserve")
        self.assertEqual(data["id"], ordinary["id"])
        # Deliberately break the heuristic. A query result still has to support
        # any inference. No report may treat the classifier itself as proof.
        with patch("axiom.synthesis.equation_shape", return_value=True):
            loose = parse("def f x:u8 -> u8 effects pure post true body ?")
            retained = solve(loose, old)
            self.assertEqual(retained["uniqueness"], "preserve")
            self.assertEqual(parse(retained["source"]).body, old.body)
            with patch("axiom.synthesis.proposals", return_value=[("wrong", "1")]):
                denied = solve(loose, old)
                self.assertEqual(denied["tried"][0]["code"], "unnecessary_change")
                self.assertNotIn("source", denied)
            multiple = parse("def f x:u8 -> u8 effects pure post le result 3 body ?")
            self.assertEqual(solve(multiple, old)["code"], "ambiguous")

    @unittest.skipIf(z is None, "solver optional")
    def test_uniqueness_does_not_imply_existence(self):
        d = parse("def f x:u8 -> u8 effects pure post and eq result 1 eq result 2 body ?")
        old = parse("def f x:u8 -> u8 effects pure body x")
        data = solve(d, old)
        self.assertEqual(data["code"], "impossible_at")
        self.assertNotIn("source", data)


@unittest.skipIf(z is None, "solver optional")
class WordSelect(unittest.TestCase):
    def test_select_does_not_truncate(self):
        for other, body in (
            ("int 4294967296", "0"),
            ("int -1", "4294967295"),
            ("add int x 4294967296", "x"),
        ):
            d = parse(
                f"def f tag:bool x:u32 -> u32 effects pure post eq int result if tag int bxor x 1 {other} body if tag bxor x 1 {body}"
            )
            proof = verify(d)
            self.assertEqual(proof["code"], "postcondition")
            self.assertFalse(proof["witness"]["tag"])
            self.assertTrue(proof["replayed"])

    def test_valid_select_widens_before_comparison(self):
        d = parse(
            "def f tag:bool x:u8 y:u32 -> u32 effects pure post eq int result if tag int bxor x 1 int bxor y 256 body if tag to_u32 bxor x 1 bxor y 256"
        )
        self.assertEqual(verify(d)["status"], "proved")
        for a, b in itertools.product((0, 127, 255), (0, 256, 2**32 - 1)):
            self.assertEqual(run(d, (True, a, b)), a ^ 1)
            self.assertEqual(run(d, (False, a, b)), b ^ 256)
        forged = d.put("if tag to_u32 bxor x 1 band bxor y 256 255")
        self.assertEqual(verify(forged)["code"], "postcondition")

    def test_inactive_cast_retains_guard_on_active_path(self):
        d = parse(
            "def f tag:bool x:u32 -> u32 effects pure post eq int result if tag int band x 255 int to_u8 x body band x 255"
        )
        proof = verify(d)
        self.assertEqual(proof["code"], "overflow")
        self.assertFalse(proof["witness"]["tag"])
        self.assertGreater(proof["witness"]["x"], 255)
