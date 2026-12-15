import unittest

from eval.analysis import paired, report
from eval.envelope import python_body, rust_body
from eval.tasks import sketch, tasks


class Methods(unittest.TestCase):
    def test_strata(self):
        self.assertEqual(paired({"a": [1, 1], "b": [0, 0]}, 20), [50, 50, 50])
        self.assertEqual(paired({"a": [-1], "b": [1]}, 20), [0, 0, 0])
        with self.assertRaises(ValueError):
            paired({})
        with self.assertRaises(ValueError):
            report([{"task": "quota", "view": "math"}] * 2)

    def test_complete_wrappers(self):
        d = sketch(tasks()[0])
        self.assertEqual(
            python_body(d, "def debit(amount: int, debit: int) -> int:\n  return amount - debit"),
            "return amount - debit",
        )
        self.assertEqual(python_body(d, "max(0, amount-debit)"), "return max(0, amount - debit)")
        self.assertEqual(
            rust_body(d, "fn debit(amount:u32,debit:u32)->u32 { amount.saturating_sub(debit) }"),
            "amount.saturating_sub(debit)",
        )
        for text in [
            "def other(amount,debit): return 1",
            "def debit(debit,amount): return 0",
            "def debit(amount,debit=0): return amount",
        ]:
            self.assertEqual(python_body(d, text), text)
        for text in ["fn any() -> u32 { 0 }", "fn debit(amount:u32,debit:u32)->bool { false }"]:
            self.assertEqual(rust_body(d, text), text)
