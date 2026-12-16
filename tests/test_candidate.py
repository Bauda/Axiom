import tempfile
import unittest
from pathlib import Path

from eval.cold import jobs
from tools.candidate_behavior import compare
from tools.candidate_check import ANSWERS, reference
from tools.candidate_cold import CANDIDATE, FRESH
from tools.candidate_stats import audit, interval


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

    def test_posthoc_counts(self):
        lesson = CANDIDATE.case("parcel")
        self.assertEqual(
            compare(lesson, lesson.source),
            dict(preserved=253, regressed=0, corrected=0, missed=3, all_names=False, same=True),
        )
        good = compare(lesson, reference(lesson).source())
        self.assertEqual((good["preserved"], good["corrected"]), (253, 3))
        with tempfile.TemporaryDirectory() as work:
            args = Path(work) / "attempts.csv"
            counts = Path(work) / "counts.csv"
            args.write_text(
                "id,task,arm,committed,inputs,native\na,parcel,goal,True,256,pass\n",
                encoding="ascii",
            )
            header = "id,regressed,corrected,missed,preserved,all_names,same\n"
            counts.write_text(header + "a,0,3,0,253,True,False\n", encoding="ascii")
            self.assertEqual(audit(args, counts, CANDIDATE)["fresh_goal"]["wrong"], 0)
            counts.write_text(header + "a,0,2,1,253,True,False\n", encoding="ascii")
            with self.assertRaisesRegex(ValueError, "invalid"):
                audit(args, counts, CANDIDATE)
            counts.write_text(header, encoding="ascii")
            with self.assertRaisesRegex(ValueError, "missing"):
                audit(args, counts, CANDIDATE)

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
