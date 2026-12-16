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

    def test_decisions_and_grades(self):
        from . import study
        from .admit import expected
        from .choose import verify
        from .recovery import decide

        task = study.CASES[0]
        data = study.prepare_grade(task, expected()[task.name])
        for arm in study.ARMS:
            wrong = "blocked: @locked" if arm == "prefix" else "blocked: locked"
            a = dict(
                job=dict(task=task.name, arm=arm),
                stage="generated",
                reply=dict(output=wrong, stop="stop"),
            )
            r = verify(a["job"], a, decide(task, a))
            self.assertEqual(r["trigger"], "example")
            for view in study.VIEWS[arm]:
                g = study.grade_one(task, view, a, data, r)
                self.assertEqual(g["outcome"], "wrong" if view == arm else "pass")
                g.update(study.choice_cost(view, r))
                trial = study.telemetry(a, g)
                study.validate_row(
                    dict(**trial, view=view, outcome=g["outcome"], stop="stop", grade_ms=1000),
                    a["job"],
                )
