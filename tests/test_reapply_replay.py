import csv
import unittest
from pathlib import Path

from eval.reapply_replay import analyze


class Audit(unittest.TestCase):
    def test_summary_rejects_relabelled_rows(self):
        with Path("research/021-replay.csv").open(encoding="ascii") as f:
            rows = list(csv.DictReader(f))
        part = analyze(rows)
        self.assertEqual(part["all_points"], [6.38889, 2.5, 10.55556])
        self.assertEqual(part["axiom-prior"]["gains"], 12)
        self.assertEqual(part["axiom-reuse"]["losses"], 0)
        self.assertEqual(part["axiom-light"]["joint"], 15)
        with self.assertRaises(ValueError):
            analyze(rows[:-1])
        with self.assertRaises(ValueError):
            analyze([*rows, rows[0]])
        with self.assertRaises(ValueError):
            analyze([{**rows[0], "kind": "empirical"}, *rows[1:]])
        with self.assertRaises(ValueError):
            analyze([{**r, "checked": "1"} for r in rows])
