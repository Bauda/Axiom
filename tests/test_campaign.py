"""Offline accounting fixtures. Temporary synthetic schedules are ineligible for a report."""

import json
import tempfile
import time
import unittest
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from axiom.core import digest
from eval.frontier import account, broker, campaign, capture, conversation, schedule
from eval.frontier.analysis import compare, report
from eval.frontier.providers import ANTHROPIC, DATE, OPENAI, Meter, ProviderError, Request
from eval.upgrade.feedback import contract
from eval.upgrade.study import inventory


def synthetic(req, status="completed"):
    meter = dict(ordinary=30, read=7, short_write=0, long_write=0, generated=11, reasoning=2)
    return dict(
        model=req.model,
        status=status,
        answer="decision = n" if status == "completed" else "",
        estimated_nanousd=Meter(**meter).cost(req.model),
        meter=meter,
        rates_as_of=DATE,
    )


def child_reply(req, output):
    output.value = json.dumps(synthetic(req)).encode()


def child_stall(req, output):
    time.sleep(20)


class Fixture:
    def __init__(self):
        self.hello = {"handshake": contract(), "environment": {"kind": "fixture"}}
        self.calls = 0

    def __call__(self, task, lang, text):
        self.calls += 1
        return dict(stage="passed" if self.calls % 2 == 0 else "format", detail="fixture", wall=0.0)


@contextmanager
def bridge():
    yield Fixture()


def subset(plan, jobs):
    spec = {
        **plan.spec,
        "attempts": len(jobs),
        "fixture": True,
        "allocation": digest("hosted-development-order", jobs),
    }
    budget = replace(plan.budget, plan=digest("hosted-development-plan", spec))
    return schedule.Campaign(spec, jobs, budget)


class Campaign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(schedule, "SOURCES", contract()):
            cls.p = schedule.plan(ceiling=schedule.amount("100"))
        cls.tiny = subset(cls.p, cls.p.jobs[:2])
        cls.tasks, cls.menus = inventory()

    def test_schedule_no_credentials_or_live_authority(self):
        plan = self.p
        self.assertEqual(len(plan.jobs), 120)
        self.assertEqual(len({j["paired_local"] for j in plan.jobs}), 120)
        self.assertEqual(plan.spec["scenario"]["requests"], 240)
        self.assertFalse(plan.describe()["authorized"])
        self.assertNotIn("api.", json.dumps(plan.describe()))
        self.assertEqual(schedule.amount("0.000000001"), 1)
        for bad in ("1e3", "1.0000000001", "01", "-5", "1,50", "1.0 ", "inf", ""):
            with self.assertRaises(ValueError):
                schedule.amount(bad)
        with (
            patch.object(broker, "bounded", side_effect=AssertionError("network")),
            patch.object(capture, "bridge", side_effect=AssertionError("tools")),
        ):
            args = campaign.parser().parse_args(
                ["plan", "--model", ANTHROPIC, "--matrix", "controls"]
            )
            result = campaign.execute(args)
            self.assertEqual(result["ceiling_usd"], "0.000000000")
            self.assertEqual(result["attempts"], 480)
            with tempfile.TemporaryDirectory() as work:
                root = Path(work) / "private"
                args = campaign.parser().parse_args(
                    ["run", str(root), "--authorize-paid", result["plan_and_cap_digest"]]
                )
                with self.assertRaises(account.Blocked):
                    campaign.execute(args)
                self.assertFalse(root.exists())
                with self.assertRaises(account.Blocked):
                    capture.capture(root, plan, "a" * 64, resume=False)
                with self.assertRaises(account.Blocked):
                    capture.private(Path.cwd() / "not-private")
        plan.authorize(plan.budget.identity)
        for changed in (
            replace(plan, budget=replace(plan.budget, ceiling_nanousd=1)),
            replace(plan, spec={**plan.spec, "turns": 8}),
            replace(plan, jobs=plan.jobs[::-1]),
        ):
            with self.assertRaises(account.Blocked):
                changed.authorize(plan.budget.identity)

    def test_broker_deadline_using_an_offline_child(self):
        req = Request(OPENAI, "fixture", "unit test", 64, 15)
        with patch.object(broker, "_send", child_reply):
            self.assertEqual(broker.bounded(req), synthetic(req))
        with patch.object(broker, "_send", child_stall), self.assertRaises(ProviderError):
            broker.bounded(replace(req, timeout=1))

    def test_record_grade_resume_and_no_duplicate_spend(self):
        tiny = self.tiny
        billed = []

        def offline(req):
            billed.append(req)
            return synthetic(req, "refusal" if len(billed) == 3 else "completed")

        def verdict(task, r, data):
            passed = r["final"]["stage"] == "passed"
            return dict(
                stage="pass" if passed else r["final"]["stage"],
                inputs=512 if passed else 0,
                seconds=0.01,
            )

        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(capture, "bridge", bridge),
            patch.object(capture, "require_version"),
            patch.object(broker, "bounded", offline),
            patch("eval.frontier.providers._post_once", side_effect=AssertionError("network")),
        ):
            root = Path(work) / "synthetic"
            received = capture.capture(root, tiny, tiny.budget.identity, resume=False)
            self.assertEqual(received["settled"], 3)
            self.assertIn("fixture", billed[1].task)
            self.assertEqual(
                capture.capture(root, tiny, tiny.budget.identity, resume=True), received
            )
            self.assertEqual(len(billed), 3)
            with self.assertRaises(account.Blocked):
                capture.restore(root)
            with self.assertRaises(FileExistsError):
                capture.capture(root, tiny, tiny.budget.identity, resume=False)
            with (
                patch.object(capture, "make_plan", return_value=tiny),
                patch("eval.trial.grade_environment", return_value={"kind": "fixture"}),
                patch("eval.upgrade.grade.grade", verdict),
                patch("eval.upgrade.grade.tables", return_value=dict.fromkeys(self.tasks)),
            ):
                self.assertEqual(capture.score(root)["graded"], 2)
                self.assertEqual(capture.score(root)["graded"], 2)
                export = root / "fixture.json"
                summary = report(root, output=export)["arms"]["python"]
                self.assertEqual(summary["passed"], 1)
                self.assertEqual(summary["outcomes"]["provider_refusal"], 1)
                self.assertEqual(summary["input"], 3 * 37)
                self.assertEqual(summary["tokens_per_pass"], 3 * 48)
                self.assertEqual(
                    summary["estimated_usd_per_pass"], received["estimated_nanousd"] / 1e9
                )
                self.assertNotIn("decision = n", export.read_text())
                self.assertEqual(len(billed), 3)
            log = conversation.event(root, tiny.jobs[0], 0)
            log.write_bytes(log.read_bytes().replace(b"model", b"trial"))
            with self.assertRaises(ValueError):
                capture.capture(root, tiny, tiny.budget.identity, resume=True)
            self.assertEqual(len(billed), 3)

    def test_partial_prefix_resumes_only_the_unclaimed_suffix(self):
        tiny = self.tiny
        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(capture, "bridge", bridge),
            patch.object(capture, "require_version"),
            patch.object(broker, "bounded", side_effect=lambda req: synthetic(req, "empty")) as ask,
            patch("eval.frontier.providers._post_once", side_effect=AssertionError("network")),
        ):
            root = Path(work) / "synthetic"

            def stop_before_claim(root, plan, job, *args):
                if job == tiny.jobs[1]:
                    raise KeyboardInterrupt
                return conversation.perform(root, plan, job, *args)

            with (
                patch.object(capture, "perform", stop_before_claim),
                self.assertRaises(KeyboardInterrupt),
            ):
                capture.capture(root, tiny, tiny.budget.identity, resume=False)
            first = conversation.attempt_file(root, tiny.jobs[0]).read_bytes()
            self.assertFalse(conversation.claim_file(root, tiny.jobs[1]).exists())
            with self.assertRaises(account.Blocked):
                capture.sealed(root, tiny)
            self.assertEqual(ask.call_count, 1)
            capture.capture(root, tiny, tiny.budget.identity, resume=True)
            self.assertEqual(ask.call_count, 2)
            self.assertEqual(first, conversation.attempt_file(root, tiny.jobs[0]).read_bytes())
            with self.assertRaises(account.Blocked):
                capture.capture(root, self.p, self.p.budget.identity, resume=True)
            self.assertEqual(ask.call_count, 2)

    def test_interruption_blocks_new_calls(self):
        tiny = self.tiny
        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(capture, "bridge", bridge),
            patch.object(capture, "require_version"),
            patch.object(broker, "bounded", side_effect=ProviderError("fixture")) as ask,
            patch("eval.frontier.providers._post_once", side_effect=AssertionError("network")),
        ):
            root = Path(work) / "synthetic"
            with self.assertRaises(ProviderError):
                capture.capture(root, tiny, tiny.budget.identity, resume=False)
            with self.assertRaises(account.Blocked):
                capture.capture(root, tiny, tiny.budget.identity, resume=True)
            with self.assertRaises(account.Blocked):
                capture.sealed(root, tiny)
            self.assertEqual(ask.call_count, 1)
            balance = account.balance(root / conversation.PAYMENTS, tiny.budget)
            self.assertEqual(balance["pending"], 1)
            self.assertEqual(balance["held_nanousd"], tiny.spec["reserve_per_call"])

    def test_exact_matching_with_project_weights(self):
        hosted = []
        local = []
        for job in self.p.jobs:
            r = dict(
                **job, kind=conversation.KIND, outcome="pass", input=100, output=5, seconds=1.0
            )
            hosted.append(r)
            for name in ("compact", "python"):
                local.append(
                    dict(
                        **{**r, "kind": "empirical", "arm": name, "id": r["paired_local"]},
                        prep_ms=0,
                        grade_ms=200,
                        active_ms=800,
                    )
                )
        paired = compare(hosted, local)
        self.assertEqual(paired["all_projects"]["points"], [0, 0, 0])
        self.assertIsNone(paired["all_in_cost_ratio"])
        with self.assertRaises(account.Blocked):
            compare(hosted, local[:-1])
        hosted[-1]["start"] = "foreign"
        with self.assertRaises(account.Blocked):
            compare(hosted, local)
