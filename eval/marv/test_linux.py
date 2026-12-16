"""Live judge tests. Run explicitly with MARV pointing to the release executable."""

import unittest

from ..policies.admission import corpus
from ..policies.apps import credits
from .policy import tested


class LiveControl(unittest.TestCase):
    def evaluate(self, predicate):
        raw, target, old, _ = corpus(credits, 1)
        return tested(credits.flow(), raw, target, ("blocked", predicate), previous=old)

    def test_correct_label(self):
        self.assertEqual(self.evaluate("locked and op != 0")["outcome"], "pass")

    def test_wrong_but_well_typed(self):
        answer = self.evaluate("false")
        self.assertEqual(answer["outcome"], "wrong")
        self.assertGreater(answer["regressions"], 0)
        self.assertEqual(answer["missed"], 0)

    def test_malformed(self):
        self.assertEqual(self.evaluate("locked and")["outcome"], "compile_error")
