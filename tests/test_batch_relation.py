"""Paired batch proofs have one observable result for every complete input prefix."""

import unittest
from dataclasses import replace
from unittest.mock import patch

from axiom.batch import parse_batch
from axiom.batch_relation import METHODS, compare_batches, replay, slope
from axiom.batch_state import observed
from axiom.core import Fault
from bench.sequence_cases import U, acc, build, end, m, t, w


class StreamProof(unittest.TestCase):
    def compare(self, left, right, want):
        a, b = build(left), build(right)
        out = compare_batches(a, b)
        self.assertEqual(out["status"], want, out)
        if want == "proved":
            self.assertEqual([x["status"] for x in out["safety"]], ["proved", "proved"])
            self.assertGreater(out["rounds"], 0)
        if want == "refuted":
            evidence = out["witness"]
            self.assertEqual(evidence, replay(a, b, evidence["records"]))
            self.assertNotEqual(evidence["before_hex"], evidence["after_hex"])
        return out

    def test_map_reassociation(self):
        for method in METHODS:
            a, b = build([m("add x 8")]), build([m("add x 2"), m("add x 6")])
            self.assertEqual(compare_batches(a, b, method=method)["status"], "proved")

    def test_empty_reduction(self):
        self.assertEqual(self.compare([], [end("x")], "refuted")["witness"]["records"], [])
        self.assertEqual(
            self.compare([end("x")], [end("x", 5)], "refuted")["witness"]["records"], []
        )

    def test_only_the_last_reduction_is_observable(self):
        self.compare([w("gt x 0"), end("max acc x")], [end("max acc x")], "proved")
        self.compare([w("gt x 0"), end("x")], [end("x")], "refuted")

    def test_filter_pauses_later_state(self):
        a = [w("ne x 0"), U]
        b = [U, w("ne x 0")]
        out = self.compare(a, b, "refuted")
        self.assertEqual(len(out["witness"]["records"]), 3)
        self.assertEqual(observed(build(a), [4, 0]), {1: 4})
        self.assertIsNone(observed(build(a), [0])[1])

    def test_limit_has_real_input(self):
        out = self.compare([t(3)], [t(2)], "refuted")
        self.assertEqual(len(out["witness"]["records"]), 3)

    def test_long_unreachable_pair_is_not_refutation(self):
        a, b = (replace(build([t(k)]), limit=6) for k in (6, 7))
        result = compare_batches(a, b)
        self.assertEqual(result["status"], "unknown")
        self.assertNotIn("witness", result)

    def test_deferred_sort_and_interface(self):
        a = build([])
        for b in (
            build([{"sort": "asc"}]),
            build([dict(group="@x", groups=256)]),
            replace(a, input="u16be"),
            replace(a, limit=900),
        ):
            self.assertEqual(compare_batches(a, b)["status"], "unsupported")

    def test_arithmetic_does_not_gain_approval(self):
        a, b = build([]), build([m("sub x 1")])
        r = compare_batches(a, b)
        self.assertEqual((r["status"], r["code"]), ("unknown", "unverified"))
        self.assertEqual(r["safety"][-1]["status"], "refuted")

    def test_missing_solver_and_limits(self):
        a = build([])
        with patch("axiom.batch_relation.z", None):
            self.assertEqual(compare_batches(a, a)["code"], "solver_missing")
        with self.assertRaises(Fault):
            compare_batches(a, a, 0)
        with patch("axiom.batch_relation.Product.induction", side_effect=Fault("timeout")):
            self.assertEqual(compare_batches(a, a)["status"], "unknown")

    def test_failure_to_replay_blocks_result(self):
        a = build([])
        with (
            patch("axiom.batch_relation.Product.induction", return_value=False),
            patch("axiom.batch_relation.Product.witness", return_value=[2]),
        ):
            self.assertEqual(compare_batches(a, a)["status"], "inconsistent")

    def test_sample_is_not_enough(self):
        a = build([m("if eq x 75 28 x")])
        b = build([])
        self.assertEqual(a.sample, b.sample)
        self.assertEqual(compare_batches(a, b)["witness"]["records"], [75])

    def test_injective_permutation(self):
        perm = m("if eq x 8 9 if eq x 9 8 x")
        result = self.compare([U, perm], [perm, U], "proved")
        self.assertTrue(any(s.startswith("projection") for s in result["kept"]))
        self.compare([U, m("mod x 2")], [m("mod x 2"), U], "refuted")

    def test_every_prefix_matches(self):
        a = [acc("max acc x"), w("gt x 1")]
        b = [acc("max acc x"), w("ge x 2")]
        r = self.compare(a, b, "proved")
        self.assertEqual(
            r["key"],
            compare_batches(parse_batch(build(a).source()), parse_batch(build(b).source()))["key"],
        )

    def test_affine_is_only_a_suggestion(self):
        self.assertEqual(slope([None, 1, 3, 7], [None, 8, 6, 2]), (-1, 1, 1, 8))
        self.assertIsNone(slope([1, 4, 7], [0, 2, 99]))
        self.assertIsNone(slope([1, 1, 1], [0, 2, 99]))
        self.assertIsNone(slope([1, 2], [4, 5]))
