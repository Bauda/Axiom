import json
import tempfile
import unittest
from pathlib import Path

from axiom.verify import z
from eval.change_judge import clean, declaration
from eval.change_protocol import VIEWS
from eval.changes import CASES
from eval.comparison import paired, validate
from eval.envelope import python_body, rust_body
from eval.fixture import sample
from eval.ledger import claim, get, put, writer
from eval.trial import plan, schedule


class Ledger(unittest.TestCase):
    def test_exactly_once(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            j = schedule()[0]
            key = root / "job"
            with writer(root):
                self.assertTrue(claim(key, j))
            with writer(root):
                self.assertFalse(claim(key, j))
                with self.assertRaises(ValueError):
                    claim(key, schedule()[1])
            with self.assertRaises(FileExistsError):
                put(key, "started", {})
            with self.assertRaises(ValueError):
                get(key, "attempt")
            data = json.loads(key.read_text())
            data["body"]["job"]["arm"] = "fake"
            key.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                get(key, "started")

    def test_fixture_ineligible(self):
        with self.assertRaises(ValueError):
            validate([{"kind": "fixture", "outcome": "pass"}])
        with self.assertRaises(ValueError):
            validate([])
        if z is not None:
            row = sample()
            self.assertFalse(row["eligible"])
            self.assertEqual(row["outcome"], "pass")
            with self.assertRaises(ValueError):
                validate([row])

    def test_schedule(self):
        rows = schedule()
        self.assertEqual(plan()["paid_cap"], 0)
        self.assertEqual(len(rows), 200)
        for t in CASES:
            self.assertEqual({r["arm"] for r in rows if r["task"] == t.name}, set(VIEWS))
        self.assertEqual(len(set(r["id"] for r in rows)), len(rows))
        self.assertEqual(rows, schedule())

    def test_normalization(self):
        t = CASES[0]
        d = t.augmented()
        full = declaration(t) + "\n    if locked:\n        return owner\n    return previous"
        for variant in (
            full,
            "```python\n" + full + "\n```",
            "\n    if locked:\n        return owner\n    return previous\n",
        ):
            self.assertEqual(
                python_body(d, clean(variant)), "if locked:\n    return owner\nreturn previous"
            )
        self.assertEqual(rust_body(d, clean(declaration(t, True) + " { previous }")), "previous")
        self.assertEqual(clean("```axiom\nif locked: return owner\n```"), "if locked: return owner")
        self.assertIn("extra", clean("```py\nreturn owner\n```\nextra"))

    def test_pairing(self):
        studies = {"constant": [((1, 10, 5), (1, 20, 10))], "other": [((1, 10, 5), (0, 20, 10))]}
        r = paired(studies, repeats=5)
        self.assertEqual(r["points"], [50] * 3)
        self.assertEqual(r["tokens_per_pass_ratio"], [0.25] * 3)
        self.assertEqual(r["seconds_per_pass_ratio"], [0.25] * 3)
        r = paired({"x": [((1, 1, 1), (0, 1, 1))]}, repeats=5)
        self.assertEqual(r["tokens_per_pass_ratio"], [None] * 3)

    def test_decoding_arms(self):
        from eval import decoding
        from eval.sampling import complete

        p = plan(decoding)
        self.assertEqual(p["calls"], 320)
        self.assertEqual(p["max_output_tokens"], 122880)
        for t in CASES:
            for profile in ("greedy", "sample"):
                edit = profile + "-edit"
                typed = profile + "-typed"
                self.assertEqual(decoding.request(t, edit), decoding.request(t, typed))
                self.assertIsNone(decoding.grammar(t, edit))
                self.assertIn("root ::=", decoding.grammar(t, typed))
            self.assertNotIn("reason-typed", decoding.VIEWS)

        class Fake:
            def request(self, route, payload, timeout):
                return {
                    "choices": [
                        {
                            "message": {"content": "1", "reasoning_content": "private-test-string"},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 37},
                }

        r = complete(Fake(), [], "reason")
        self.assertTrue(r["reasoning_present"])
        self.assertNotIn("private-test-string", str(r))
        self.assertEqual(r["usage"]["completion_tokens"], 37)
