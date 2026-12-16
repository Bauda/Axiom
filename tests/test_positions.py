import unittest

from bench.positions import load, position
from eval.review import study


class DisplayedChoice(unittest.TestCase):
    def test_correct_after_shuffling(self):
        rows = load("attempts")
        table = {r["task"]: r["answers"] for r in load("capacity")}
        count = 0
        for r in rows:
            if r["view"] == "axiom-shuffled" and r["selected"]:
                grades = table[r["task"]]
                _, _, _, digit, right = position(r, grades)
                order = study.choices(study.LOOKUP[r["task"]], "shuffled")
                self.assertEqual(order[digit - 1], int(r["selected"]))
                self.assertEqual(digit in right, r["outcome"] == "pass")
                count += int(int(r["selected"]) != digit)
                with self.assertRaises(ValueError):
                    position(r, "")
                with self.assertRaises(ValueError):
                    position(dict(r, outcome="wrong" if digit in right else "pass"), grades)
        self.assertGreater(count, 0)
