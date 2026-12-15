import unittest

from test_scalars import example

from axiom.core import Fault
from axiom.evaluate import run
from axiom.grammar import gbnf
from axiom.parse import parse
from axiom.projection import exact, infix
from axiom.verify import z


class Projections(unittest.TestCase):
    def test_infix(self):
        d = example("midpoint")
        for text in ["lo + (hi - lo)//2", "return lo+(hi-lo)//2"]:
            self.assertEqual(infix(d, text), d)
        for text in [
            "import os",
            "os.system(1)",
            "lo;hi",
            "f(lo)",
            "(hi := 1)",
            "hi # comment",
            "x",
            "hi<<2.0",
            "[]",
            "lo ** hi",
            "lo and hi",
            "?",
        ]:
            with self.subTest(text=text), self.assertRaises(Fault):
                infix(d, text)

    def test_grammar(self):
        m = example("midpoint")
        self.assertIn("root ::= n5", gbnf(m))
        self.assertIn('"4294967295"', gbnf(m))
        self.assertNotIn("result", gbnf(m))
        self.assertNotIn("?", gbnf(m))
        with self.assertRaises(Fault):
            gbnf(m, 6)
        with self.assertRaises(Fault):
            gbnf(parse("def f x:u8 -> u32 effects pure body ?"))

    @unittest.skipIf(z is None, "solver optional")
    def test_exact_intent(self):
        d = example("midpoint")
        lowered, evidence = exact(d, "return (lo+hi)//2")
        self.assertEqual(lowered.interface, d.interface)
        self.assertEqual(run(lowered, (2**32 - 1, 2**32 - 1)), 2**32 - 1)
        self.assertEqual(evidence["intent"]["status"], "proved")
        with self.assertRaises(Fault) as ctx:
            exact(d, "lo")
        self.assertEqual(ctx.exception.code, "contract_unproved")
        for source, formula in [
            ("def f x:u32 -> u32 effects pure body ?", "x+1"),
            ("def f x:i64 -> i64 effects pure body ?", "abs(x)"),
            ("def f x:u32 -> bool effects pure body ?", "x * x >= 0"),
        ]:
            with self.subTest(formula=formula), self.assertRaises(Fault) as ctx:
                exact(parse(source), formula)
            self.assertEqual(ctx.exception.code, "intent_unproved")

    @unittest.skipIf(z is None, "solver optional")
    def test_nested(self):
        d = parse("def f x:u32 y:u32 p:bool -> bool effects pure body ?")
        out, _ = exact(d, "not p or (x <= y <= x+7 and x != 0)")
        for a, b in [(0, 1), (3, 8), (3, 11), (2**32 - 1, 2**32 - 1)]:
            for p in (False, True):
                self.assertEqual(run(out, (a, b, p)), not p or (a <= b <= a + 7 and a != 0))

    @unittest.skipIf(z is None, "solver optional")
    def test_signed_floor_repair(self):
        source = parse("def f x:i64 -> i64 effects pure body ?")
        for b in (-7, 2, 7):
            for op in ("//", "%"):
                lowered, proof = exact(source, f"x {op} {b}")
                self.assertEqual(proof["lowering"], "floor")
                for x in (-(2**63), -13, -1, 0, 1, 13, 2**63 - 1):
                    self.assertEqual(run(lowered, (x,)), x // b if op == "//" else x % b)
        with self.assertRaises(Fault):
            exact(source, "x // -1")
