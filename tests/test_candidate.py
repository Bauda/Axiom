import unittest

from eval.cold import jobs
from tools.candidate_check import ANSWERS, reference
from tools.candidate_cold import CANDIDATE, FRESH
from tools.candidate_stats import interval


class CandidateTest(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(jobs(CANDIDATE)), 60)
        self.assertEqual(len(CANDIDATE.fresh), 12)
        self.assertEqual(sum(t.upgrade for t in FRESH), 6)
        self.assertEqual(set(ANSWERS), CANDIDATE.fresh)
        for lesson in FRESH:
            with self.subTest(name=lesson.name):
                self.assertEqual(lesson.admission()["task"], lesson.name)
                self.assertEqual(reference(lesson).name, lesson.name)

    def test_matched_effect(self):
        rows = [
            {
                "task": t.name,
                "arm": arm,
                "upgrade": str(t.upgrade),
                "outcome": "pass" if t.upgrade == (arm == "guide") else "wrong",
            }
            for t in FRESH
            for arm in CANDIDATE.arms
        ]

        def analyze():
            return interval(rows, CANDIDATE.fresh, "guide", "packet")

        self.assertEqual(analyze(), {"gained": 6, "lost": 6, "points": 0, "interval": [0, 0]})
        rows.append(rows[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            analyze()
        rows.pop()
        rows.pop(0)
        with self.assertRaisesRegex(ValueError, "missing"):
            analyze()
