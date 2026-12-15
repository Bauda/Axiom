import unittest

from eval.tasks import ORACLES, grade, sketch, tasks


class Smoke(unittest.TestCase):
    def test_public_inputs(self):
        self.assertEqual(len(tasks()), 12)
        self.assertEqual({sketch(t).name for t in tasks()}, set(ORACLES))

    def test_mutations(self):
        debit = tasks()[0]
        self.assertEqual(grade(debit, "max sub amount debit 0")["outcome"], "overflow")
        self.assertEqual(grade(debit, "amount")["outcome"], "wrong")
        self.assertEqual(grade(debit, "if ge amount debit sub amount debit 0")["outcome"], "pass")
        for bad in ["?", "0 body amount", "if true 1", "print(0)"]:
            self.assertNotEqual(grade(debit, bad)["outcome"], "pass")
