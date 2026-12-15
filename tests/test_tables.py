"""Regression checks for the native comparison appendix."""

import tempfile
import unittest
from pathlib import Path

from bench.tables import allocations, interval, replications, select, table


class Appendix(unittest.TestCase):
    def test_replication(self):
        data = {"geomean": [1, 1, 1.10], "example-wide-1-step": [1, 1, 1.35], "example": [1, 1, 2]}
        result = {"paired": {"matched": {"step": data}}}
        self.assertEqual(list(replications(result)), [])
        data.update({"geomean": [1, 1, 1.101], "example-wide-1-step": [1, 1, 1.351]})
        self.assertEqual(
            list(replications(result)),
            [
                ("matched", "step", "geomean", 1.101),
                ("matched", "step", "example-wide-1-step", 1.351),
            ],
        )

    def test_call_counts(self):
        with tempfile.TemporaryDirectory() as work:
            f = Path(work) / "counts.csv"
            f.write_bytes(b"case,arm,events,allocation_calls\nabc-10-kernel,axiom,30,18\n")
            info = {"inputs": {"abc-10-kernel": {"repeats": 3}}}
            self.assertEqual(allocations(f, info), {("abc-10-kernel", "axiom"): 6})
            info["inputs"]["abc-10-kernel"]["repeats"] = 2
            with self.assertRaises(ValueError):
                allocations(f, info)

    def test_format(self):
        self.assertEqual(interval([0.75, 0.5, 1.1, 1, 1.3]), "0.750 [0.500, 1.100]")
        with self.assertRaises(ValueError):
            list(table(["A", "B"], [[1]]))
        with self.assertRaises(ValueError):
            select({"study": "foreign"})
