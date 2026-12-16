"""Adversarial checks for the second batch product and its bounded branch."""

import unittest
from dataclasses import replace
from itertools import product
from unittest.mock import patch

from axiom.batch_relation import EXTENSIONS, compare_batches, replay
from axiom.batch_state import Machine, choose, less_equal, unsigned_image
from axiom.core import Fault
from axiom.verify import from_bits, z
from bench.sequence_cases import U, acc, build, end, m, t
from bench.sequence_extend import ARMS, check_small, programs, schedule
from bench.sequence_lemmas import check


def bounded(stages, limit):
    return replace(build(stages, (0,)), limit=limit)


class Bounded(unittest.TestCase):
    def test_domain_ends_at_cap(self):
        for method in EXTENSIONS:
            for n in range(1, 5):
                a, b = (bounded([t(k)], n) for k in (n, n + 1))
                with patch("axiom.batch_relation.Product.induction", side_effect=AssertionError):
                    result = compare_batches(a, b, method=method)
                self.assertEqual(result["status"], "proved", result)
                self.assertEqual(result["through"], n)
                self.assertEqual(result["rounds"], 0)
                c, d = (bounded([t(k)], n + 1) for k in (n, n + 1))
                result = compare_batches(c, d, method=method)
                if n < 4:
                    self.assertEqual(result["status"], "refuted", result)
                    values = result["witness"]["records"]
                    self.assertEqual(len(values), n + 1)
                    self.assertEqual(result["witness"], replay(c, d, values))
                else:
                    self.assertEqual(result["status"], "unknown", result)
                    self.assertNotIn("witness", result)
                    self.assertNotIn("basis", result)

    def test_empty_still_checked(self):
        a, b = (bounded([end("x", k)], 2) for k in (0, 1))
        self.assertEqual(compare_batches(a, b, method="word")["witness"]["records"], [])

    def test_solver_failure_blocks_proof(self):
        a = bounded([t(3)], 2)
        for code in ("solver_unknown", "timeout"):
            with patch("axiom.batch_relation.Product.witness", side_effect=Fault(code)):
                result = compare_batches(a, a, method="word")
                self.assertEqual((result["status"], result["code"]), ("unknown", code))
                self.assertNotIn("basis", result)

    def test_identical_unsafe_sources_never_proved(self):
        for n in (2, 30):
            a = bounded([m("bxor x 3"), m("sub x 1")], n)
            r = compare_batches(a, a, method="word")
            self.assertEqual((r["status"], r["safety"][0]["status"]), ("unknown", "refuted"))

    def test_synchronized_slots(self):
        a, b = (build(xs) for xs in ([acc("max x acc", 4), U], [U, acc("max x acc", 4), U]))
        for method in ("within", "word"):
            r = compare_batches(a, b, method=method)
            self.assertEqual(r["status"], "proved", r)
            for family in ("present/", "start/", "order/"):
                self.assertTrue(any(x.startswith(family) for x in r["kept"]))
        changed = build([U, acc("max x acc", 4)])
        r = compare_batches(a, changed, method="word")
        self.assertEqual(r["status"], "refuted", r)
        self.assertEqual(len(r["attempts"]), 1)
        self.assertEqual(replay(a, changed, r["witness"]["records"]), r["witness"])

    def test_shared_time(self):
        a = build([m("bxor x 4")])
        observed = []

        def attempt(p):
            observed.append(p.budget)
            return False

        with patch("axiom.batch_relation.Product.induction", attempt):
            r = compare_batches(a, a, method="word")
            self.assertEqual(r["status"], "unknown")
        self.assertEqual(len(observed), 2)
        self.assertIs(observed[0], observed[1])


class Word(unittest.TestCase):
    def test_composed_lemmas(self):
        self.assertEqual(check()["low_bits"], 31)

    def test_guard_mathematical_intermediates(self):
        x = z.BV2Int(z.BitVec("word", 32))
        for y in (
            z.IntVal(-1),
            z.IntVal(2**32),
            z.Int("unbounded"),
            x + 1,
            z.BV2Int(z.BitVec("long", 64)),
        ):
            self.assertIsNone(unsigned_image(y))
            self.assertTrue(z.eq(choose(x < y, x, y), z.If(x < y, x, y)))
            self.assertTrue(z.eq(less_equal(y, x), y <= x))
        self.assertTrue(z.eq(unsigned_image(x), x.arg(0)))

    def test_boundary_order_and_mux(self):
        for a, b in product((0, 1, 2**31 - 1, 2**31, 2**32 - 1), repeat=2):
            x, y = [z.BV2Int(z.BitVecVal(v, 32)) for v in (a, b)]
            self.assertEqual(z.is_true(z.simplify(less_equal(x, y))), a <= b)
            for condition, expect in (
                (x < y, min(a, b)),
                (x > y, max(a, b)),
                (x != y, b if a == b else a),
            ):
                result = choose(condition, x, y)
                self.assertTrue(from_bits(result))
                self.assertEqual(z.simplify(result).as_long(), expect)

    def test_remainder_rule_and_fallback(self):
        import operator

        for d in (1, 2, 3, 4, 12, 16, 2**31, 2**32 - 1):
            a = build([m(f"mod x {d}")])
            vm = Machine(a, "src", True, True)
            x = vm.symbol("raw")
            out = vm.step(vm.start, x).value
            self.assertEqual(from_bits(out), d > 1 and d & (d - 1) == 0)
            for n in (0, 1, d - 1, d, 2**32 - 1):
                val = z.substitute(out, (x.arg(0), z.BitVecVal(n, 32)))
                self.assertEqual(z.simplify(val).as_long(), operator.mod(n, d))

    def test_public_study_guards(self):
        self.assertEqual(len(programs()), 48)
        self.assertEqual(len(set(schedule())), len(ARMS) * 96)
        with self.assertRaises(ValueError):
            check_small([])
