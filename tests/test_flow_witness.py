import csv
import itertools
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.flow_verify import verify_flow
from axiom.flow_witness import Witnesses
from axiom.verify import Budget, word, z
from bench.flow_witness import KINDS, selector, validate


@unittest.skipUnless(z, "verification extra")
class WitnessTest(unittest.TestCase):
    def setUp(self):
        self.parent = Budget(3000)
        self.w = Witnesses(self.parent)
        self.x, self.other = z.Ints("x unrelated")
        self.bits = word(self.x, 32, self.w.bridges)

    def test_full_replay_including_every_conjunct(self):
        class Wrong(Witnesses):
            def prepare(self, original):
                return (x == 1,)

        x = self.x
        w = Wrong(self.parent)
        w.bridges = self.w.bridges
        self.assertFalse(w.exists(x == 0, self.bits == 1))
        self.assertEqual(w.summary(), dict(probes=1, confirmed=0, fallbacks=1, refuted=0))
        self.assertEqual(self.parent.calls, 2)

    def test_unrelated_counter_can_remain_large(self):
        self.assertTrue(self.w.exists(self.bits == 3, self.other == 2**32 - 1))
        self.assertEqual(self.w.hits, 1)
        self.assertEqual(self.parent.calls, 1)
        self.assertFalse(self.w.exists(self.other > 1, self.other <= 1))
        self.assertEqual(self.w.probes, 1)
        self.assertEqual(self.parent.calls, 2)

    def test_high_bits_and_empty_region_fall_back(self):
        self.assertTrue(self.w.exists(self.bits == 2**31, self.x == 2**31))
        self.assertFalse(self.w.exists(self.bits == 4, self.x == 2))
        self.assertEqual(self.w.summary(), dict(probes=2, confirmed=0, fallbacks=2, refuted=0))
        self.assertEqual(self.parent.calls, 4)

    def test_short_budget_failure_is_charged(self):
        normal = Budget.query
        observed = []

        def attempt(budget, *terms):
            observed.append(budget.timeout_ms)
            if budget is not self.parent:
                budget.calls += 1
                raise Fault("solver_unknown")
            return normal(budget, *terms)

        self.parent.timeout_ms = 240
        with patch.object(Budget, "query", attempt):
            self.assertTrue(self.w.exists(self.x == 1, self.bits == 1))
        self.assertTrue(1 <= observed[0] <= 60)
        self.assertEqual(observed[1:], [240])
        self.assertEqual(self.parent.calls, 2)
        self.assertEqual(self.w.summary()["fallbacks"], 1)
        self.parent.timeout_ms = 0
        with self.assertRaisesRegex(Fault, "timeout"):
            self.w.exists(self.x == 1, self.bits == 1)

    def test_word_construction_is_unchanged(self):
        for i in range(40):
            for width in (8, 32):
                x = z.If(self.other == i, self.x + i, self.x)
                self.assertTrue(word(x, width).eq(word(x, width, self.w.bridges)))
        self.assertEqual(len(self.w.bridges), 16)

    def test_a_witness_is_only_a_hint_for_one_rule(self):
        self.assertTrue(self.w.exists(self.bits == 2, self.x == 2))
        self.assertIsNone(self.w.possible_failure(self.x == 3, self.x != 2))
        self.assertIsNone(self.w.possible_failure(self.x == 2, self.x != 2))
        self.assertTrue(self.w.exists(self.x == 2))
        self.assertIsNotNone(self.w.possible_failure(self.x == 2, self.x != 2))
        self.assertIsNone(self.w.possible_failure(self.x == 2, self.x != 2))
        self.assertTrue(self.w.exists(self.x == 2))
        self.assertFalse(self.w.exists(self.x == 1, self.x == 3))
        self.assertIsNone(self.w.possible_failure(self.x == 2, self.x != 2))

    def test_postcondition_refutation_must_replay_or_use_full_solver(self):
        from axiom.flow_verify import check_counterexample

        called = []

        def missed_first(*args):
            called.append(args[-1])
            return len(called) > 1 and check_counterexample(*args)

        with patch("axiom.flow_verify.check_counterexample", missed_first):
            result = verify_flow(selector(400700, "post"))
        self.assertEqual(result["code"], "postcondition")
        self.assertEqual(called, ["postcondition", "postcondition"])
        self.assertEqual(result["witness_search"]["refuted"], 0)
        self.assertTrue(result["replayed"])

    def test_preserve_full_solver_for_rare_failure(self):
        for seed in (400700, 400701):
            result = verify_flow(selector(seed, "rare"))
            self.assertEqual(result["code"], "postcondition")
            self.assertTrue(result["replayed"])
            self.assertEqual(result["witness"]["slot"], 7 if seed % 2 == 0 else 31)
            self.assertEqual(result["witness"]["packed"], 1 << result["witness"]["slot"])
            self.assertEqual(result["witness_search"]["refuted"], 0)

    def test_failed_400717_proof_independently_replays(self):
        result = verify_flow(selector(400717, "post"))
        self.assertEqual(result["code"], "postcondition")
        self.assertEqual(result["at"], "rule/0/ensures")
        self.assertEqual(result["witness_search"]["refuted"], 1)
        self.assertTrue(result["replayed"])

    def test_exact_lookup_for_both_widths(self):
        for width, n in itertools.product((8, 32), range(4)):
            with self.subTest(width=width, n=n):
                w = Witnesses(self.parent)
                term = word(self.x, width, w.bridges)
                self.assertTrue(w.exists(term == n, self.x == n))
                self.assertEqual(w.hits, 1)
                self.assertFalse(w.exists(term != n, self.x == n))

    def test_selector_rare_and_impossible_branches(self):
        for seed, (kind, error) in itertools.product((400700, 400701), KINDS.items()):
            with self.subTest(seed=seed, kind=kind):
                result = verify_flow(selector(seed, kind))
                self.assertEqual(result["status"], "refuted" if error else "proved")
                self.assertEqual(result.get("code", ""), error)
                stats = result["witness_search"]
                if kind in ("empty", "high"):
                    self.assertGreater(stats["fallbacks"], 0)
                if kind == "shift":
                    self.assertEqual(stats["probes"], 0)
                if error in ("postcondition", "shift_range"):
                    self.assertTrue(result["replayed"])


class WitnessChecks(unittest.TestCase):
    def test_schedule_and_tampered_measurements(self):
        for study, system in itertools.product(("040", "041"), ("windows", "linux")):
            file = Path(__file__).resolve().parents[1] / "research" / f"{study}-{system}.csv"
            with file.open(encoding="ascii", newline="") as stream:
                rows = list(csv.DictReader(stream))
            validate(rows, study == "041")
            self.assertEqual(len(rows), 396 if study == "040" else 685)
        for k, v in (
            ("calls", "-1"),
            ("confirmed", "-5"),
            ("method", "not-run"),
            ("ms", "nan"),
            ("refuted", "3"),
        ):
            with self.subTest(field=k), self.assertRaises(ValueError):
                validate([dict(rows[0], **{k: v}), *rows[1:]], True)
