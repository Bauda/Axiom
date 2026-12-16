import itertools
import unittest
from unittest.mock import patch

from axiom.core import BOUNDS, Expr, Fault
from axiom.evaluate import evaluate
from axiom.parse import parse
from axiom.verify import division_bounds, verify, z
from bench.division import overflow
from bench.division_cases import CASES, REGRESSIONS


class Bounds(unittest.TestCase):
    def test_machine_ranges_on_independent_interpreter(self):
        for ty, (low, high) in BOUNDS.items():
            numerators = sorted({low, low + 1, 0, 1, max(-1, low), high - 1, high})
            divisors = sorted({low, low + 1, -3, -2, -1, 1, 2, 3, 7, high - 1, high})
            if ty == "u8":
                numerators = divisors = range(256)
            for op, k in itertools.product(("div", "mod"), divisors):
                if not k or k < low:
                    continue
                e = Expr(op, ty, (Expr("var", ty, value=0), Expr("lit", ty, value=k)))
                a, b = division_bounds(e)
                for x in numerators:
                    if x == -(2**63) and k == -1:
                        with self.assertRaises(Fault):
                            evaluate(e, (x,))
                    else:
                        self.assertTrue(a <= evaluate(e, (x,)) <= b)

    def test_matrix_has_distinct_definitions_and_real_failures(self):
        self.assertEqual(len({c.definition().identity for c in CASES}), 48)
        self.assertEqual(len({c.group for c in CASES}), 12)
        self.assertEqual(sum(bool(c.failure) for c in CASES), 12)
        for c in CASES:
            if c.failure:
                overflow(c.definition(), c.failure)


@unittest.skipUnless(z, "verification extra")
class Proofs(unittest.TestCase):
    def test_prior_timeouts(self):
        for case in REGRESSIONS:
            proof = verify(case.definition())
            self.assertEqual(proof["status"], "proved", proof)
            self.assertEqual(proof["obligations"][-2]["method"], "operand_ranges")

    def test_preserve_nested_faults_and_conditional_execution(self):
        sig = "def f x:i64 y:i64 -> i64 effects pure "
        for suffix, code, at in [
            ("body add div add x 1 2 div y 2", "overflow", "body/0/0"),
            ("body sub div x 2 div y 0", "zero_divisor", "body/1"),
            ("body mul mod x -1 mod y 3", "overflow", "body/0"),
            ("body mul mod x -2 mod y 3", None, None),
            ("body if false mul mod x 0 mod y 3 2", None, None),
            ("body if eq x -9223372036854775808 0 mul mod x -1 mod y 3", None, None),
            ("post eq result 1 body add div x 2 div y 2", "postcondition", "post"),
            ("body add div x -2 div y -2", "overflow", "body"),
        ]:
            proof = verify(parse(sig + suffix))
            if code:
                self.assertEqual(
                    (proof["status"], proof.get("code"), proof.get("at")),
                    ("refuted", code, at),
                    proof,
                )
                self.assertTrue(proof.get("replayed"))
            else:
                self.assertEqual(proof["status"], "proved", proof)

    def test_guesses_cannot_justify_an_overflow(self):
        d = parse("def f x:u8 y:u8 -> u8 effects pure body mul div x 2 mod y 4")
        for guess in ((0, 1), (255, 2), (False, True), (1,), (0, 1, 2), None):
            with patch("axiom.verify.division_bounds", return_value=guess):
                proof = verify(d)
            self.assertEqual(
                (proof["status"], proof["at"], proof["code"]), ("refuted", "body", "overflow")
            )
            self.assertTrue(proof["replayed"])

    def test_nonliteral_divisor_and_cast_remain_exact(self):
        sig = "def f x:u8 y:u8 -> u8 effects pure "
        for suffix, expected in (
            ("pre ge y 2 body add div x y div y 2", "proved"),
            ("body to_u8 add div to_u32 x 1 div to_u32 y 1", "refuted"),
        ):
            proof = verify(parse(sig + suffix))
            self.assertFalse(
                any(
                    g.get("method") == "operand_ranges" and g.get("at") == "body"
                    for g in proof["obligations"]
                )
            )
            self.assertEqual(proof["status"], expected, proof)
        self.assertEqual((proof["code"], proof["at"]), ("overflow", "body"))
