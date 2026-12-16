import itertools
import unittest
from unittest.mock import patch

from axiom.core import Fault
from axiom.evaluate import run
from axiom.parse import parse
from axiom.verify import corners, verify, z
from bench.product_cases import CASES
from bench.product_follow import FRESH


class Bounds(unittest.TestCase):
    def test_all_endpoint_pairs_including_negative_and_zero(self):
        intervals = tuple(itertools.combinations_with_replacement(range(-6, 7), 2))
        for (a, b), (c, d) in itertools.product(intervals, repeat=2):
            values = [x * y for x in range(a, b + 1) for y in range(c, d + 1)]
            self.assertEqual(corners((a, b), (c, d)), (min(values), max(values)))

    def test_expectations_have_executable_endpoints(self):
        self.assertEqual(len(CASES), 48)
        self.assertEqual(sum(c.limits() for c in CASES), 36)
        for c in CASES:
            d = c.definition()
            found = False
            for xs in itertools.product(*c.axes):
                try:
                    actual = run(d, xs)
                except Fault as e:
                    self.assertEqual((e.at, e.code), ("body", "overflow"))
                    found = True
                else:
                    self.assertEqual(c.oracle(*xs), actual)
            self.assertEqual(found, not c.limits())


@unittest.skipUnless(z, "verification extra")
class Proofs(unittest.TestCase):
    def test_width(self):
        d = parse(
            "def apply stride:u8 x:u8 margin:u8 -> u8 effects pure pre and le x 50 and le margin 10 le stride 4 body mul stride add x margin"
        )
        r = verify(d)
        self.assertEqual(r["status"], "proved", r)
        self.assertEqual(
            [o["factors"] for o in r["obligations"] if "factors" in o], [[[0, 4], [0, 60]]]
        )
        self.assertEqual(run(d, (4, 50, 10)), 240)

    def test_invalid_or_too_narrow_guesses_are_never_proof(self):
        d = parse("def f x:u8 y:u8 -> u8 effects pure pre and eq x 16 eq y 16 body mul x y")
        for guess in ((0, 1), (255, 2), (False, True), (1,), (0, 1, 2), (-1, 15)):
            with patch("axiom.verify.factor_bounds", return_value=guess):
                r = verify(d)
            self.assertEqual((r["status"], r["at"], r["code"]), ("refuted", "body", "overflow"))
            self.assertTrue(r["replayed"])
            self.assertEqual(r["witness"], {"x": 16, "y": 16})

    def test_inactive_and_nested_guards(self):
        for suffix, expected in [
            ("pre and le x 5 le y 5 body if false mul x add y 255 3", "proved"),
            ("pre and eq x 0 eq y 255 body mul x add y 1", "overflow"),
            ("pre and eq x 0 eq y 0 body mul x div 11 y", "zero_divisor"),
            ("pre and le x 5 le y 5 post eq result 1 body mul x y", "postcondition"),
            ("pre and eq x 0 eq x 1 body mul x y", "vacuous"),
            ("pre or le x 2 le y 2 body mul x y", "overflow"),
        ]:
            result = verify(parse("def f x:u8 y:u8 -> u8 effects pure " + suffix))
            self.assertEqual(result.get("code", result["status"]), expected, result)
            if "witness" in result:
                self.assertTrue(result["replayed"])

    def test_signed_corners_and_exact_paths(self):
        sig = "def f x:i64 y:i64 -> i64 effects pure "
        lo = -(2**63)
        for k, expected in [(-1, "refuted"), (1, "proved"), (0, "proved")]:
            result = verify(parse(sig + f"pre and eq x {lo} eq y {k} body mul y x"))
            self.assertEqual(result["status"], expected, result)
        # A narrower suggestion can legitimately hold only on the active path.
        with patch("axiom.verify.factor_bounds", return_value=(0, 5)):
            result = verify(
                parse(sig + "body if and and ge x 0 le x 5 and ge y 0 le y 5 mul x y 1")
            )
        self.assertEqual(result["status"], "proved", result)
        self.assertTrue(any(g.get("method") == "product_bounds" for g in result["obligations"]))

    def test_unreachable_and_replayed_extremes(self):
        d = parse("def f x:u8 -> u8 effects pure pre le x 12 body mul x sub 12 x")
        # Use a range wider than the true one to force an unreachable corner.
        with patch("axiom.verify.factor_bounds", return_value=(0, 30)):
            proof = verify(d)
        self.assertEqual(proof["status"], "proved", proof)
        guard = next(o for o in proof["obligations"] if o["at"] == "body")
        self.assertTrue(guard["checked_extremes"])
        self.assertEqual(guard["method"], "product_exact")
        bad = parse("def f x:u8 y:u8 -> u8 effects pure pre and le x 16 le y 15 body mul x add y 1")
        result = verify(bad)
        self.assertEqual(result["status"], "refuted", result)
        self.assertTrue(result["replayed"])
        self.assertEqual(result["witness"], {"x": 16, "y": 15})
        self.assertEqual(result["obligations"][-1]["method"], "product_extreme")

    def test_followup_paths_and_boundaries(self):
        for c in FRESH:
            d = c.definition()
            r = verify(d)
            self.assertEqual(r["status"], "proved" if c.limits() else "refuted", (c.name, r))
            if not c.limits():
                self.assertTrue(r["replayed"])
