"""Protocol examples only. No workers, graders, model credentials or captured cells."""

import tempfile
import unittest
from pathlib import Path

from axiom.parse import parse
from axiom.session import Session
from axiom.store import Store
from axiom.verify import z
from eval.cold import REMINDER, feedback, guided_command, jobs, plan, review_transition
from eval.cold_review import FRESH, REVIEW
from eval.installed import begin
from tools.review_audit import inspect
from tools.review_check import ANSWERS, MUTANTS
from tools.review_stats import detail, paired


class Design(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(FRESH), 24)
        self.assertEqual(set(ANSWERS), REVIEW.fresh)
        self.assertEqual(set(MUTANTS), REVIEW.fresh)
        self.assertEqual(
            plan(REVIEW)["order"],
            "56e0ba31810d40239067bd476f6a22ab631f9de5a81dcc707a2c50f9bcb765b0",
        )
        for i in range(0, 24, 6):
            self.assertEqual(sum(r.upgrade for r in FRESH[i : i + 6]), 3)
        for t in FRESH:
            d = parse(t.source)
            self.assertNotEqual(d.put(ANSWERS[t.name]), d.put(MUTANTS[t.name]))
        self.assertEqual(len({j["id"] for j in jobs(REVIEW)}), 96)

    def test_paired_uses_tasks_once(self):
        rows = [
            {**job, "outcome": "pass" if job["arm"] == "review" else "wrong"}
            for job in jobs(REVIEW)
        ]
        self.assertEqual(paired(rows, "review", "goal"), dict(gained=24, lost=0, points=[100] * 3))
        with self.assertRaises(KeyError):
            paired(rows[:-4], "review", "goal")

    def test_first_and_commit_counts(self):
        row = dict(
            id="task",
            task="pickup",
            outcome="wrong",
            native="wrong",
            turns=5,
            patches=1,
            committed="True",
        )
        data = dict(
            id="task",
            ready=1,
            first_errors=1,
            sample=6,
            exposed=1,
            writes_after=0,
            changed_after=0,
            same_first=1,
        )
        self.assertEqual(detail(row, data)["wrong_after_exposed"], 1)
        for values in (dict(ready=0), dict(first_errors=0), dict(exposed=2), dict(changed_after=1)):
            with self.assertRaises(ValueError):
                detail(row, {**data, **values})

    def test_preserve_goal_control(self):
        state = dict(ref="example", stage="review")
        for a in REVIEW.arms:
            for cmd in ("inspect", "docs session.guide", "write return True", "verify extra"):
                self.assertNotIn("preview", guided_command(state, a, cmd))
            self.assertNotIn("preview", guided_command({**state, "stage": "check"}, a, "verify"))
            req = guided_command(state, a, " verify\n")
            self.assertEqual(bool(req.get("preview")), a in ("preview", "review"))
            self.assertEqual(
                feedback(
                    dict(status="guiding", display="update", stage="ready", action="inspect"),
                    a,
                    FRESH[0],
                    True,
                ),
                "update\nRequested behavior\n" + FRESH[0].request,
            )


@unittest.skipIf(z is None, "solver optional")
class Guided(unittest.TestCase):
    def exercise(self, arm):
        t = FRESH[0]
        events = []
        with tempfile.TemporaryDirectory() as work, Store(Path(work) / "test", create=True) as db:
            head = db.publish(db.head(), {t.binding: parse(t.source)}, create=True)
            do = Session(db, edit=[t.binding]).request
            state, _ = begin(do, t, head.summary())
            screen = do(dict(op="guide", ref=state["bindings"][0]["ref"]))
            for text in (
                "inspect",
                "verify",
                "write return kiosk and not blocked",
                "verify",
                "write return queued and (staffed or kiosk) and not blocked",
                "verify",
                "commit",
            ):
                q = guided_command(screen, arm, text)
                screen = do(q)
                shown = feedback(screen, arm, t, True)
                self.assertEqual(
                    REMINDER in shown, arm in ("reminder", "review") and review_transition(screen)
                )
                self.assertEqual(
                    "old -> edit" in shown,
                    arm in ("preview", "review") and review_transition(screen),
                )
                events.append(dict(request=q, result=screen))
            self.assertEqual(screen["status"], "committed")
            src = db.read(db.head(), t.binding).source()
        return dict(
            job={"arm": arm}, session={"events": events}, snapshot={"after": {"source": src}}
        )

    def test_first_edit_survives_review_and_correction(self):
        rows = []
        grade = {"committed": True, "native": "pass"}
        for arm in REVIEW.arms:
            cell = self.exercise(arm)
            cell["job"]["id"] = "fixture"
            fingerprint, info = inspect(cell, grade, FRESH[0])
            self.assertEqual(
                (info["ready"], info["writes_after"], info["changed_after"]), (2, 1, 1)
            )
            self.assertGreater(info["first_errors"], 0)
            self.assertGreater(info["exposed"], 0)
            rows.append((fingerprint, info))
            cell["session"]["events"][3]["request"]["preview"] = arm not in ("preview", "review")
            with self.assertRaisesRegex(ValueError, "unexpected evidence"):
                inspect(cell, grade, FRESH[0])
        self.assertEqual(rows, [rows[0]] * 4)
