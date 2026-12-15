import csv
import unittest
from pathlib import Path

from eval.adoption import counts, markers
from eval.sampling import config
from eval.session_report import boards, generation


class MeterTest(unittest.TestCase):
    def test_worker_settings(self):
        new = config()
        self.assertIn("--no-cache-prompt", new)
        self.assertIn("--no-cache-idle-slots", new)
        i = new.index("--cache-ram")
        self.assertEqual(new[i + 1], "0")
        self.assertEqual(new[:i] + new[i + 3 :], config(legacy=True))

    def test_device_gaps_and_unknowns(self):
        def row(s, w, device=0):
            return f"2026/01/02 10:11:{s:02d}.000, {device}, {w}, 2841, 23\n"

        stats = boards([row(0, 20), row(1, 30, 1), row(1, 40), row(2, "N/A"), row(5, 80)])
        first, second = stats["devices"]
        self.assertEqual(stats["malformed"], 1)
        self.assertEqual(first["samples"], 3)
        self.assertEqual(first["skipped_seconds"], 4)
        self.assertEqual(first["mean_board_w"], 30)
        self.assertAlmostEqual(first["board_wh"], 30 / 3600, places=5)
        self.assertIsNone(second["board_wh"])
        self.assertEqual(boards([])["devices"], [])
        with self.assertRaises(ValueError):
            boards([row(8, 29), row(7, 42)])

    def test_distinct_generation(self):
        a = dict(id="1", input="12", output="3", cached="1", request_ms="50.7")
        b = dict(a, id="2")
        result = generation([a, b, b, a])
        self.assertEqual(result["requests"], 2)
        self.assertEqual(result["input"], 24)
        self.assertEqual(result["output"], 6)
        self.assertEqual(result["cached"], 2)
        self.assertEqual(result["request_seconds"], 0.101)
        for change in (dict(input=15), dict(request_ms="nan"), dict(cached="13")):
            with self.assertRaises(ValueError):
                generation([a, {**a, **change}])


class AdoptionTest(unittest.TestCase):
    def test_surface_patterns(self):
        self.assertEqual(markers("priority(abc)")["prior"], 0)
        self.assertEqual(markers("return prior (rate=7)")["prior"], 1)
        self.assertEqual(markers("def f():\n    return original(n)")["declaration"], 1)
        self.assertEqual(markers("return previous")["previous"], 0)

    def test_recorded_aggregate_and_duplicate(self):
        root = Path(__file__).resolve().parents[1] / "research"
        with (root / "014-attempts.csv").open(encoding="ascii") as f:
            receipts = list(csv.DictReader(f))
        with (root / "014-markers.csv").open(encoding="ascii") as f:
            flags = list(csv.DictReader(f))
        report = counts(receipts, flags)
        self.assertEqual(report["surface_markers"]["prior"]["prior"], 0)
        self.assertEqual(report["shared_answer_losses"]["prior"]["lost"], 12)
        self.assertEqual(generation(receipts)["input"], 122142)
        with self.assertRaises(ValueError):
            counts(receipts, flags[:-1])
        with self.assertRaises(ValueError):
            counts(receipts, [*flags, flags[0]])
