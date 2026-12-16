import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.flow import parse_flow
from axiom.flow_runtime import indices, invariant
from axiom.policy_examples import read_examples
from eval.drafts.collect import familiar, independent
from eval.drafts.grade import cost
from eval.drafts.predict import evidence, points, predictions, select, winner
from eval.drafts.report import audit
from eval.policies.materials import encode


class DraftSignals(unittest.TestCase):
    def test_compare_changes_and_hidden_fields(self):
        old = [(0, 0)] * 5
        a = [(0, 0), (0, 0), (0, 1), (1, 0), (1, 1)]
        b = [(1, 0), (1, 0), (0, 1), (0, 0), (0, 1)]
        draft = [(1, 0), (1, 0), (0, 1), (0, 0), None]
        terms, wins, losses = evidence(old, [a, b], draft)
        self.assertEqual((terms, wins, losses), ([(1, 4), (3, 3)], 3, 0))
        votes = select(terms, wins, losses, False)
        self.assertEqual([votes[m] for m in ("first", "gate", "combined")], [1, 1, 2])
        self.assertEqual(select(terms, 1, 0, False)["cautious"], 1)
        self.assertEqual(select(terms, 3, 2, False)["cautious"], 1)
        self.assertEqual(select(terms, 3, 0, True)["combined"], -1)
        self.assertEqual(select([(0, 2), (1, 1)], 5, 0, False)["cautious"], 1)
        self.assertEqual(winner([(1, 2), (2, 4)]), 1)
        self.assertEqual(winner([(0, 0), (0, 0)]), 1)
        self.assertEqual(select([], 0, 0, False)["combined"], 0)
        self.assertEqual(select([], 0, 0, True)["combined"], -1)
        with self.assertRaises(ValueError):
            evidence(old, [a, b], draft[:-1])

    def test_valid_points_and_draft_failures(self):
        sample = json.loads(Path("research/031-public.json").read_bytes())[0]
        flow = parse_flow(sample["program"])
        request, histories = read_examples(flow, encode(sample["examples"]))
        scenarios = points(flow, histories, request)
        self.assertGreater(len(scenarios), 5)
        self.assertLessEqual(len(scenarios), 384)
        self.assertEqual(len(set(scenarios)), len(scenarios))
        self.assertEqual(scenarios, points(flow, histories, request))
        for ev, cells in scenarios:
            indices(flow, ev)
            invariant(flow, cells, "old")

        def read(text):
            return familiar(flow, dict(reply=dict(output=text, stop="stop")))

        for bad in [
            "missing: True",
            "outside: return True",
            "outside: ?",
            "outside: @true",
            "outside: extra()",
            "outside: 0",
        ]:
            self.assertIsNone(read(bad))
        draft = read("outside: point // 0 > 1")
        self.assertIsNotNone(draft)
        seen = list(predictions(draft, scenarios, tolerate=True))
        self.assertIn(None, seen)
        with self.assertRaises(Fault) as e:
            list(predictions(draft, scenarios))
        self.assertEqual(e.exception.code, "zero_divisor")

    def test_grading_modules_are_not_part_of_the_selector(self):
        subprocess.run(
            [sys.executable, "-c", "from eval.drafts.collect import independent; independent()"],
            check=True,
            timeout=30,
        )
        with (
            patch.dict(sys.modules, {"eval.review.admission": None}),
            self.assertRaises(RuntimeError),
        ):
            independent()

    def test_billing_and_signal_consistency(self):
        ref = dict(
            id="id",
            study="policy-020",
            task="a",
            seed="1",
            request_ms="110",
            prep_ms="11",
            input="120",
            output="13",
        )
        row = dict(
            **ref,
            kind="diagnostic-038",
            compiler="0.1.0.dev22",
            method="combined",
            options="2",
            terms="[[0,2],[2,2]]",
            wins="2",
            losses="0",
            gate="examples",
            points="10",
            defined="2",
            selected="2",
            outcome="pass",
            checked="12",
            missed="0",
            regressions="0",
            grade_ms="67",
            common_ms="17",
            search_ms="20",
            probe_ms="34",
            vote_ms="5",
            read_ms="1",
            check_ms="3",
            locate_ms="11",
            total_ms="268",
        )
        self.assertEqual(cost(row, "first", 1), 37)
        self.assertEqual(cost(row, "direct", -1), 121)
        self.assertEqual(cost(row, "combined", -1), 142)
        self.assertEqual(cost(row, "combined", 2), 201)
        audit(row, ref, 12)
        for k, bad in [
            ("grade_ms", "-1"),
            ("total_ms", "nan"),
            ("selected", "1"),
            ("terms", "[[0,4],[2,2]]"),
            ("checked", "11"),
            ("missed", "1"),
            ("gate", "proved"),
        ]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                audit({**row, k: bad}, ref, 12)
