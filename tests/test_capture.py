"""Interactions between inferred widths, source scopes and mathematical projection."""

import itertools
import unittest

from axiom.core import Fault
from axiom.evaluate import run
from axiom.familiar import captured, contract, revise
from axiom.grammar import delta_grammar
from axiom.parse import parse, parse_expr
from axiom.projection import exact, infix
from axiom.synthesis import solve
from axiom.verify import verify, z


def routine(body="x"):
    return parse(f"def f x:u32 b:bool -> u32 effects pure body {body}")


class Capture(unittest.TestCase):
    def test_numeric_context(self):
        for ty in ("u8", "u32", "i64"):
            for body in ("0", "if b 1 0", "if b 1 add 2 3", "max 1 5", "sub 3 2", "min x 9"):
                d = parse(f"def f x:{ty} b:bool -> {ty} effects pure body {body}")
                child = captured(d)
                text = child.text(d.names)
                self.assertEqual(parse_expr(text, d.params, ty), child)
                goal = contract(d, "return previous if b else 2", delta=True)
                self.assertEqual(parse(goal.source()), goal)
                for args in itertools.product((0, 1, 7, 255), (True, False)):
                    self.assertEqual(run(d, args), run(d.put(text), args))

    def test_grammar_shadow(self):
        for name in ("previous", "yield", "class"):
            d = parse(f"def t {name}:u32 -> u32 effects pure body {name}")
            with self.assertRaisesRegex(Fault, "grammar_types"):
                delta_grammar(d)

    def test_membership_limits(self):
        for expr in (
            "x in ()",
            "x in (x,2)",
            "x in (1,True)",
            "x in [1,x]",
            "x in {1,x}",
            "x in {1:2}",
            "x in (1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17)",
        ):
            with self.assertRaises(Fault):
                contract(routine(), f"return 1 if {expr} else 2")

    def test_checked_shift_has_no_constant_exception(self):
        d = infix(routine(), "1 << 32")
        with self.assertRaisesRegex(Fault, "shift_range"):
            run(d, (0, True))
        with self.assertRaises(Fault):
            parse("def f x:u8 -> u8 effects pure body to_u8 int x")


@unittest.skipIf(z is None, "solver optional")
class CapturedProof(unittest.TestCase):
    def test_assignment_shadow_is_path_local(self):
        base = routine("min x 4")
        code = "old=x\nif b:\n    x+=1\n    x=min(x, 100)\nreturn x if b else min(previous, old)"
        d, _ = revise(base, code, delta=True)
        for x, b in itertools.product((0, 32, 2**32 - 1), (True, False)):
            self.assertEqual(run(d, (x, b)), min(x + 1, 100) if b else min(x, 4))
        for code in (
            "previous = 1\nreturn previous",
            "previous += 1\nreturn x",
            "abs=x\nreturn abs",
        ):
            with self.assertRaisesRegex(Fault, "bad_name"):
                contract(base, code, delta=True)
        with self.assertRaisesRegex(Fault, "intent_unproved"):
            revise(base, "x=1//x\nreturn previous", delta=True)

    def test_boolean_membership(self):
        d, _ = revise(routine(), "if x not in (2,4): return 1\nreturn 0")
        for x in range(10):
            self.assertEqual(run(d, (x, True)), int(x not in (2, 4)))
        with self.assertRaisesRegex(Fault, "intent_unproved"):
            revise(routine(), "return 0 if 2 // x in (2,4) else 7")

    def test_math_words(self):
        for lower in (exact, revise):
            for source, oracle in [
                ("(x // 16) & 15", lambda x, b: (x // 16) & 15),
                ("x | (8 if b else 0)", lambda x, b: x | (8 if b else 0)),
                ("min(x, (1 << 32)-1)", lambda x, b: x),
                ("(x % 8) << 1", lambda x, b: 2 * (x % 8)),
                ("(x - 1) & 7 if x > 0 else 0", lambda x, b: (x - 1) & 7 if x > 0 else 0),
            ]:
                d, _ = lower(routine(), source)
                self.assertEqual(verify(d)["status"], "proved")
                for x, b in itertools.product((0, 12, 250, 2**32 - 1), (False, True)):
                    self.assertEqual(run(d, (x, b)), oracle(x, b))
            for bad in ("(x+1)&1", "(x-1)&1", "x >> 32", "(1 << 63)-1", "int(x/2)"):
                with self.assertRaises(Fault):
                    lower(routine(), bad)

    def test_narrow_checks_before_mask(self):
        base = "def f x:u8 -> u8 effects pure post eq result band to_u8 add int x 1 0 body 0"
        d = parse(base)
        r = verify(d)
        self.assertEqual((r["code"], r["at"], r["witness"]), ("overflow", "post/1/0", {"x": 255}))
        with self.assertRaisesRegex(Fault, "overflow"):
            run(d, (255,))
        self.assertEqual(solve(d.put("?"))["code"], "impossible_at")
        d = parse("def f x:u8 -> u8 effects pure post eq result shr 1 x body ?")
        self.assertEqual(solve(d)["code"], "impossible_at")

    def test_numeric_prior_remains_checked(self):
        d = routine("if b add 4294967295 1 2")
        with self.assertRaisesRegex(Fault, "intent_unproved") as e:
            revise(d, "return previous if b else 0", delta=True)
        self.assertEqual(e.exception.info["detail"]["code"], "overflow")
