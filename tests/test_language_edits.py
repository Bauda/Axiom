"""Offline language study checks. No grade data is used during edit selection."""

import copy
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.flow import parse_flow
from axiom.flow_cli import edit
from eval.marv import study
from eval.marv.admit import audit
from eval.marv.choose import verify
from eval.marv.interface import ARMS, CASES, Edit, request, source
from eval.marv.recovery import allowed, attested, decide, direct, observe, render
from eval.trial import schedule


def reply(arm="infix", text="blocked: locked", stop="stop"):
    return dict(
        job={"arm": arm, "task": CASES[0].name},
        stage="generated",
        reply={"output": text, "stop": stop},
    )


class LanguageStudy(unittest.TestCase):
    def setUp(self):
        self.case = CASES[0]
        self.flow = parse_flow(self.case.public["program"])

    def test_native_admission(self):
        study.require_compiler(study.VERSION)
        with study.GATE.open(encoding="ascii") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 250)
        audit(rows)
        rows[0]["observed"] = "0" * 64
        with self.assertRaises(ValueError):
            audit(rows)

    def test_presentations_restore_the_same_program(self):
        for task in CASES:
            flow = parse_flow(task.public["program"])
            for view in ("prefix", "infix"):
                self.assertEqual(parse_flow(source(flow, view)).identity, flow.identity)
        for arm in ARMS:
            system, user = request(self.case, arm)
            self.assertEqual(user["role"], "user")
            self.assertIn(self.case.public["examples"]["request"], user["content"])
            self.assertIn("LABEL: CONDITION", system["content"])
            self.assertNotIn("Possible replacements", user["content"])
            self.assertNotIn("Possible labels", user["content"])

    def test_schedule(self):
        jobs = schedule(study)
        self.assertEqual(len(jobs), 600)
        self.assertEqual(len({j["id"] for j in jobs}), 600)
        self.assertEqual(len({j["prompt_id"] for j in jobs}), 200)
        for i in range(0, len(jobs), 5):
            self.assertEqual({j["arm"] for j in jobs[i : i + 5]}, set(ARMS))

    def test_condition_boundary(self):
        for arm in ARMS:
            for bad in (
                "blocked: True\nmore text",
                "unknown: locked",
                self.flow.rules[-1].name + ": locked",
                "blocked: ",
                "blocked: " + 2049 * "a",
            ):
                self.assertEqual(direct(self.flow, arm, reply(arm, bad)), (None, "format"))
        for arm, bad in (
            ("marv", "field_bad"),
            ("rust", "some_type(1)"),
            ("python", "x.y"),
            ("prefix", "locked"),
            ("infix", "@locked"),
        ):
            item = Edit("blocked", bad)
            self.assertFalse(allowed(self.flow, arm, item))
            with self.assertRaises(ValueError):
                attested(self.flow, arm, item)

    def test_known_guard_renders(self):
        f = edit(self.flow, "blocked", "when", "@and locked ne op 0")
        g = next(r.guard for r in f.rules if r.name == "blocked")
        expected = [
            "(locked and (op != 0))",
            "(locked && (op != 0))",
            "(locked and (op != 0))",
            "(locked and (op != 0))",
            "@and locked ne op 0",
        ]
        for arm, text in zip(ARMS, expected, strict=True):
            proposal = render(self.flow, arm, "blocked", g)
            self.assertEqual(proposal, Edit("blocked", text))
            built, lang, override = attested(self.flow, arm, proposal)
            if lang == "axiom":
                self.assertEqual(built.identity, f.identity)
                self.assertIsNone(override)
            else:
                self.assertEqual(override, ("blocked", text))

    def test_history_state_from_candidate(self):
        self.assertEqual(observe(self.flow, b"0 4 4 1\n", [0, 4]), (4, True))
        for bad in (b"0 4 7 0\n", b"1 4 4 1\n", b"0 4 4 2\n", b"0 4 4", b"0 4 4 1\n0 4 4 1\n"):
            self.assertIsNone(observe(self.flow, bad, [0, 4]))

    def test_recovery_keeps_public_success(self):
        a = reply()
        with (
            patch("eval.marv.recovery.screen", return_value="kept"),
            patch("eval.marv.recovery.first") as first,
        ):
            r = decide(self.case, a)
            first.assert_not_called()
        self.assertEqual(r["direct"], r["decision"])
        verify(a["job"], a, r)
        switched = copy.deepcopy(r)
        switched["decision"] = {"label": "blocked", "expression": "True"}
        with self.assertRaises(ValueError):
            verify(a["job"], a, switched)

    def test_only_one_choice_after_failure(self):
        for a in (reply(), reply(stop="length"), reply(text="")):
            replace = Edit("blocked", "locked and op != 0")
            data = dict(queries=9, solver_ms=0, options=3, first_id="a" * 64)
            with (
                patch("eval.marv.recovery.screen", return_value="example") as check,
                patch("eval.marv.recovery.first", return_value=(replace, data)) as first,
            ):
                r = decide(self.case, a)
                first.assert_called_once()
                self.assertEqual(check.call_count, int(r["direct"] is not None))
            self.assertEqual(r["decision"]["expression"], replace.expression)
            verify(a["job"], a, r)
            kept = study.choice_cost("infix", r)
            rescue = study.choice_cost("infix-recovery", r)
            self.assertEqual(kept["prep_queries"], 0)
            self.assertEqual(rescue["prep_queries"], 9)
            self.assertEqual(rescue["chosen"], "first")
            self.assertGreaterEqual(rescue["prep_ms"], kept["prep_ms"])

    def test_no_interrupted_choice(self):
        a = dict(job=reply()["job"], stage="deadline", reason="timeout")
        with patch("eval.marv.recovery.first") as first:
            r = decide(self.case, a)
            first.assert_not_called()
        self.assertIsNone(r["decision"])
        verify(a["job"], a, r)

    def test_missing_seal_before_loading_oracle(self):
        with tempfile.TemporaryDirectory() as work, self.assertRaises(FileNotFoundError):
            study.preselected(Path(work), [], {})
