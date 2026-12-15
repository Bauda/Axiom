import ast
import unittest
from collections import Counter
from dataclasses import replace
from unittest.mock import patch

from eval import reapply as study
from eval.change_judge import grade_one
from eval.comparison import task_means
from eval.reapply_wrappers import python_program, rust_program
from eval.trial import plan, record, schedule


class Reapply(unittest.TestCase):
    def test_inventory(self):
        rows = schedule(study)
        self.assertEqual(len(rows), 600)
        self.assertEqual(len({r["id"] for r in rows}), 600)
        self.assertEqual(len({r["task"] for r in rows}), 40)
        self.assertEqual(sum(len(study.VIEWS[r["arm"]]) for r in rows), 960)
        self.assertEqual(Counter(r["seed"] for r in rows), {s: 200 for s in study.SEEDS})
        self.assertEqual(set(Counter((t.category, t.family) for t in study.CASES).values()), {4})
        self.assertEqual(plan(study)["max_output_tokens"], 399360)
        self.assertEqual(
            plan(study)["id"], "f6049d37bb2e1d1e922ccbc2b651f39682327e1266084dd455327ef9aa6ee030"
        )
        with patch.object(study, "SEEDS", (1, 1)), self.assertRaisesRegex(ValueError, "duplicate"):
            schedule(study)

    def test_prompt_boundaries(self):
        for t in study.CASES:
            self.assertEqual(study.request(t, "light"), study.request(t, "prior"))
            for arm in study.VIEWS:
                msg = study.request(t, arm)
                self.assertEqual(len(msg), 2)
                self.assertIn(t.request, msg[1]["content"])
                self.assertIn(t.original_rust if arm == "rust" else t.prior, msg[1]["content"])
                self.assertEqual("prior(" in msg[0]["content"], arm in ("light", "prior"))
                self.assertEqual("original(" in msg[1]["content"], arm in ("python", "rust"))
            with self.assertRaises(ValueError):
                study.request(replace(t, rust="secret"), "rust")

    def test_wrapper(self):
        t = study.CASES[0]
        for view in ("python", "python-prior", "python-light", "python-reuse"):
            source = python_program(t, view, "return previous")
            ast.parse(source)
            self.assertEqual("def original(" in source, view == "python")
            self.assertEqual("def prior(" in source, view in ("python-prior", "python-light"))
            self.assertNotIn(t.rust, source)
        self.assertIn("fn original(", rust_program(t, "previous"))
        answer = {"stage": "generated", "reply": {"stop": "stop", "output": "return prior()"}}
        self.assertEqual(
            grade_one(t, "axiom-reuse", answer, ([], [], []))["outcome"], "helper_disabled"
        )

    def test_seed_selection(self):
        class Fixture:
            pid = 0
            seen = None

            def request(self, route, payload, timeout):
                self.seen = payload
                return {
                    "choices": [{"message": {"content": "1"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 37},
                }

        rows = schedule(study)
        with patch("eval.trial.peak_rss", return_value=None):
            for seed in study.SEEDS:
                client = Fixture()
                row = next(r for r in rows if r["seed"] == seed and r["arm"] == "prior")
                a = record(client, row, "fixture", study)
                self.assertEqual(a["stage"], "generated")
                self.assertEqual(client.seen["seed"], seed)
                self.assertFalse(client.seen["cache_prompt"])

    def test_task_is_sampling_unit(self):
        rows = [
            dict(task="a", view="b", outcome=x, input=12, output=8, request_ms=80, grade_ms=20)
            for x in ("pass", "wrong", "pass")
        ]
        self.assertEqual(task_means(rows), {("a", "b"): (2 / 3, 20, 0.1)})
