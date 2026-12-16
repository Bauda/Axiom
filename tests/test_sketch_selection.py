"""Deterministic checks. No recorded or synthetic response is eligible as a live attempt."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval.ledger import claim, put
from eval.sketches.choose import decide, draft, language, load_decision, short
from eval.sketches.export import CHARGES, check_billing, validate
from eval.sketches.feedback import candidate_error, public_check
from eval.sketches.grade import behavior, grade
from eval.sketches.report import decision
from eval.sketches.study import branches, inventory, plan, schedule


def first(text):
    return dict(elapsed=1.5, request=dict(type="model", kind="edit"), result=dict(output=text))


class Plans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.menus = inventory()
        cls.jobs = schedule(cls.tasks, cls.menus)
        cls.derived = branches(cls.jobs)

    def test_exact_roster(self):
        p = plan()
        self.assertEqual(p["attempts"], 480)
        self.assertEqual(p["decisions"], 640)
        self.assertEqual(p["paid_cap"], 0)
        self.assertEqual(
            p["order"], "978dbd3d0baee3a251a6df6ce28249d6e36203f209393e30f6457a355f97b9f8"
        )
        self.assertEqual(len({j["id"] for j in self.jobs + self.derived}), 1120)
        self.assertEqual(sum(not d["source"] for d in self.derived), 40)
        self.assertEqual(sum(d["arm"] == "guided" for d in self.derived), 120)
        self.assertEqual(
            [language(k) for k in ("dynamic", "guided", "literal", "rust")],
            ["python", "axiom", "python", "rust"],
        )
        with self.assertRaises(ValueError):
            language("other")

    def test_first_visible_only(self):
        d = next(x for x in self.derived if x["arm"] == "guided")
        src = next(j for j in self.jobs if j["id"] == d["source"])
        e = first("not a program")
        direct = {src["id"]: (dict(job=src, prepare=0, final="late answer"), [e, first("better")])}
        self.assertIs(draft(d, direct), e)
        for k, bad in (("seed", 5), ("arm", "from_calls"), ("start", "new")):
            with self.assertRaises(ValueError):
                draft({**d, k: bad}, direct)
        self.assertIsNone(draft(next(j for j in self.derived if j["arm"] == "first"), {}))

    def test_no_names_and_empty_options(self):
        for k, t in self.tasks.items():
            pair = self.menus[k]
            for a, m in [("guided", "axiom"), ("dynamic", "dynamic")]:
                opts = pair[m]["options"]
                choice = short(t, a, pair, "...")
                expected = (opts[0]["expression"], 1, 0) if opts else (None, None, 0)
                self.assertEqual(choice, expected)
                if opts:
                    self.assertGreater(short(t, a, pair, opts[-1]["expression"])[2], 0)

    def test_all_branches_choose_one_unmodified_edit(self):
        key = "empties_1"
        text = "api.refund(count)"
        t, menus = self.tasks[key], self.menus[key]
        edit = dict(stage="example", detail="example mismatch", solver_calls=0, solver_ns=0)
        with (
            tempfile.TemporaryDirectory() as work,
            patch("eval.sketches.choose.public_check", return_value=edit),
        ):
            root = Path(work)
            jobs = [d for d in self.derived if d["task"] == key and d["arm"] != "expanded"]
            for d in jobs:
                f = first(text) if d["source"] else None
                r = decide(d, t, menus, f)
                self.assertTrue(claim(root / "branch-claims" / d["id"], d))
                put(root / "selections" / (d["id"] + ".json"), "selection", r)
                current, events = load_decision(root, d, f, t, menus)
                self.assertEqual(current, r)
                self.assertEqual(events[-1]["request"]["text"], r["final"]["edit"])
                if d["source"]:
                    self.assertGreaterEqual(r["elapsed"], 1.5)
                    with self.assertRaisesRegex(ValueError, "identity"):
                        load_decision(root, d, first("changed"), t, menus)
                if d["arm"] == "literal":
                    self.assertEqual(r["final"]["edit"], text)
                    self.assertEqual(r["prepare"], 0)
                if d["arm"] == "guided":
                    self.assertEqual(r["prepare"], menus["axiom"]["seconds"])

    def test_fixture_cannot_enter_loader(self):
        with self.assertRaisesRegex(ValueError, "wrong job"):
            validate(self.jobs[0], dict(kind="fixture"), {}, {}, {})


class Checks(unittest.TestCase):
    def test_candidate_or_infrastructure(self):
        for lang, msg in (
            ("python", 'crash File "/candidate", line 7 ZeroDivisionError: by zero'),
            ("rust", "crash thread 'main' panicked at /unit.rs:4:2: attempt to divide by zero"),
        ):
            r = dict(stage="runtime", detail=msg, seconds=0.1)
            self.assertTrue(candidate_error(lang, r))
            self.assertFalse(candidate_error("axiom", r))
            with patch("eval.sketches.grade.evaluate", return_value=r):
                self.assertEqual(
                    behavior({"id": "fixture"}, lang, "x", ([], [], []), submission=True)["stage"],
                    "runtime",
                )
                with self.assertRaises(RuntimeError):
                    behavior({"id": "fixture"}, lang, "x", ([], [], []))
            with (
                patch("eval.sketches.feedback.check", return_value={**r, "detail": "crash"}),
                self.assertRaises(RuntimeError),
            ):
                public_check({}, lang, "x")

    def test_preservation_and_changes_count_separately(self):
        t = dict(id="fixture", examples=[[[1], 2]])
        data = ([(1,), (2,), (3,)], [1, 1, 3], [2, 2, 3])
        with patch(
            "eval.sketches.grade.evaluate",
            return_value=dict(stage="executed", outputs=[2, 1, 4], seconds=0.1),
        ):
            v = behavior(t, "rust", "x", data)
        self.assertEqual((v["stage"], v["missed"], v["regressed"]), ("wrong", 1, 1))

    def test_grade_deadline_and_transfer(self):
        a = dict(
            job=dict(arm="guided"),
            elapsed=88.95,
            prepare=1,
            deadline=False,
            final=dict(stage="passed", edit="x"),
        )
        done = dict(stage="pass", seconds=0.1, digest="a")
        with patch("eval.sketches.grade.behavior", return_value=done.copy()):
            self.assertEqual(grade({}, a, [])["stage"], "deadline")
        with (
            patch(
                "eval.sketches.grade.behavior", side_effect=[done.copy(), {**done, "digest": "b"}]
            ),
            self.assertRaisesRegex(RuntimeError, "changed meaning"),
        ):
            grade({}, a, [])

    def test_charges_bound_to_first_generation(self):
        src = dict(first_id="fixed", first_ms=100, calls=1, **dict.fromkeys(CHARGES, 1))
        row = {**src, "source": "job"}
        check_billing(row, src, {})
        for alter in (dict(first_id="other"), dict(first_ms=99), dict(input=0), dict(output=2)):
            with self.assertRaisesRegex(ValueError, "generation mismatch"):
                check_billing({**row, **alter}, src, {})
        longer = {**src, "calls": 2, "output": 4}
        facts = {}
        check_billing(row, longer, facts)
        with self.assertRaisesRegex(ValueError, "inconsistent shared costs"):
            check_billing({**row, "output": 2}, longer, facts)

    def test_primary_before_attribution(self):
        yes = dict(points=[5, 0.1, 10], tokens_per_pass_ratio=[0.6], seconds_per_pass_ratio=[1])
        no = {**yes, "points": [5, 0, 10]}
        self.assertTrue(decision(dict(rust=yes, python=yes, dynamic=yes))["implementation"])
        self.assertEqual(
            decision(dict(rust=yes, python=yes, dynamic=no)),
            dict(advance=True, implementation=False),
        )
        for bad in (
            no,
            {**yes, "seconds_per_pass_ratio": [1.01]},
            {**yes, "tokens_per_pass_ratio": [None]},
        ):
            self.assertFalse(decision(dict(rust=bad, python=yes, dynamic=yes))["advance"])
