"""Protocol fixtures exercise bookkeeping. They cannot enter an empirical report."""

import tempfile
import time
import unittest
from pathlib import Path

from axiom.parse import parse
from axiom.session import Session
from axiom.store import Store
from axiom.verify import z
from eval.cold import converse, grade, indicators, jobs, plan
from eval.guided import FRESH, GUIDED
from eval.installed import begin
from eval.onboarding import READ_NAME, READ_SOURCE, Lesson


class Script:
    def __init__(self):
        self.lines = iter(["inspect", "verify", "write return x // 2", "verify", "commit"])
        self.prompts = []
        self.grammars = []

    def request(self, route, data):
        if route == "apply-template":
            return {"prompt": "fixed"}
        if route == "tokenize":
            return {"tokens": [0, 1, 2]}
        raise AssertionError(route)

    def chat(self, messages, *, grammar, **kwargs):
        self.grammars.append(grammar)
        self.prompts.append(messages[-1]["content"])
        return dict(
            stop="stop",
            output=next(self.lines),
            seconds=0.1,
            usage={
                "prompt_tokens": 3,
                "completion_tokens": 2,
                "prompt_tokens_details": {"cached_tokens": 0},
            },
        )


class GuidedStudy(unittest.TestCase):
    def test_inventory(self):
        rows = jobs(GUIDED)
        self.assertEqual(len({j["id"] for j in rows}), 64)
        self.assertEqual(plan(GUIDED)["paid_cap"], 0)
        self.assertEqual(len(GUIDED.fresh), 8)
        self.assertTrue(set(x["id"] for x in jobs()).isdisjoint(x["id"] for x in rows))
        for task in GUIDED.lessons:
            self.assertCountEqual([j["arm"] for j in rows if j["task"] == task.name], GUIDED.arms)

    @unittest.skipIf(z is None, "solver optional")
    def test_seeds(self):
        for lesson in FRESH:
            with self.subTest(lesson=lesson.name):
                self.assertEqual(lesson.admission()["seed"], lesson.diagnostic)

    @unittest.skipIf(z is None, "solver optional")
    def test_fixture_workflow(self):
        from dataclasses import replace

        lesson = Lesson(
            "def sample x:u8 -> u8 effects pure post le result 130 body 0",
            "add x 1",
            "overflow",
            "Halve x.",
            lambda x: x // 2,
        )
        design = replace(GUIDED, lessons=(lesson,), fresh=frozenset([lesson.name]))
        for arm in ("guide", "grammar", "goal"):
            with (
                self.subTest(arm=arm),
                tempfile.TemporaryDirectory() as work,
                Store(Path(work) / "test", create=True) as db,
            ):
                head = db.publish(
                    db.head(),
                    {lesson.binding: parse(lesson.source), READ_NAME: parse(READ_SOURCE)},
                    create=True,
                )
                do = Session(db, edit=[lesson.binding], read=[READ_NAME]).request
                state, _ = begin(do, lesson, head.summary())
                client = Script()
                flow = converse(client, do, lesson, arm, state, time.monotonic(), design)
                self.assertEqual(flow["stop"], "committed")
                fixture = dict(
                    kind="fixture",
                    job=dict(task=lesson.name, arm=arm),
                    initial=state,
                    session=flow,
                    snapshot=dict(before=head.summary(), after=db.head().summary()),
                )
                flags = indicators(fixture, design)
                for k in ("inspected", "diagnosed", "verified", "committed"):
                    self.assertTrue(flags[k], k)
                self.assertEqual(flags["patches"], 1)
                self.assertEqual(flags["docs"], 18)
                self.assertEqual(flags["grammar_bytes"] > 0, arm == "grammar")
                self.assertEqual(
                    sum(lesson.request in s for s in client.prompts), 5 if arm == "goal" else 1
                )
                self.assertEqual(any(client.grammars), arm == "grammar")
                if arm == "grammar":
                    self.assertIn('"commit"', client.grammars[-1])
                    self.assertNotIn('"commit"', client.grammars[-2])
                with self.assertRaisesRegex(ValueError, "fixture"):
                    grade(fixture, design)
