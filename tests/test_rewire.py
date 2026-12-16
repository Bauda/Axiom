"""The model can see public tests only. A complete decision history must be replayable."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval.ledger import get
from eval.rewire.dialogue import ARMS, TURNS, Dialogue
from eval.rewire.feedback import launch
from eval.rewire.grade import behavior, grade, tables
from eval.rewire.public import current
from eval.rewire.report import reduce_one
from eval.rewire.run import perform
from eval.rewire.study import inventory, schedule
from eval.rewire.tools import expression, parse_output, python_scope, rust_scope, source


def fake_menu():
    return dict(
        seconds=0.25,
        solver=4,
        options=[dict(choice=i, expression=f"api.f{i}(stops)") for i in [1, 2]],
        decision=dict(
            tree=dict(
                args=[1, 0, False],
                branches=[
                    {"result": 4, "then": {"choice": 1}},
                    {"result": 7, "then": {"choice": 2}},
                ],
            )
        ),
    )


class Interaction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.menus = inventory()
        cls.task = next(iter(cls.tasks.values()))

    def test_schedule_and_public_inputs(self):
        order = schedule(self.tasks, self.menus)
        self.assertEqual(len(order), 720)
        self.assertEqual(order, schedule(self.tasks, self.menus))
        self.assertEqual(len({job["id"] for job in order}), len(order))
        data = tables(self.tasks)
        self.assertEqual(sum(len(x[0]) for x in data.values()), 63760)
        for t in self.tasks.values():
            self.assertNotIn("oracle", t)
            self.assertEqual(len(t["examples"]), 2)
            self.assertEqual(current(t).entry, "service.emit")
            xs, y = t["examples"][0]
            args, old, _ = data[t["id"]]
            self.assertNotEqual(old[args.index(tuple(xs))], y)
            for lang in ("python", "rust"):
                x = t["old"] if lang == "python" else t["old"].replace("api.", "api::")
                self.assertIn(x, source(t, lang, x))

    def test_hidden_type_failure_is_not_an_infrastructure_failure(self):
        record = dict(
            job=dict(arm="python"),
            elapsed=0.1,
            prepare=0.0,
            deadline=False,
            final=dict(stage="passed", edit="width - sidebar"),
        )
        task = self.tasks["viewport_2"]
        failure = dict(stage="runtime", seconds=0.05, detail="crash ValueError: out of range")
        unused = ([], [], [])
        with patch("eval.rewire.grade.evaluate", return_value=failure):
            result = grade(task, record, unused)
            self.assertEqual(
                result,
                dict(
                    stage="runtime",
                    inputs=0,
                    missed=None,
                    regressed=None,
                    seconds=0.05,
                    transfer=None,
                ),
            )
            self.assertEqual(grade(task, {**record, "elapsed": 90}, unused)["stage"], "deadline")
            # A transfer is a consistency check. It cannot fail like a candidate.
            with self.assertRaises(RuntimeError):
                behavior(task, "python", "width", unused)
            for lang in ("rust", "axiom"):
                with self.assertRaises(RuntimeError):
                    behavior(task, lang, "width", unused, submission=True)
        for detail in ("timeout", "crash", "crash ValueError: bad host input"):
            with (
                patch("eval.rewire.grade.evaluate", return_value={**failure, "detail": detail}),
                self.assertRaises(RuntimeError),
            ):
                grade(task, record, unused)

    def test_question_and_decline(self):
        for arm in ("questions", "quick"):
            d = Dialogue(self.task, arm, fake_menu())
            action = d.next()
            self.assertIn('"0"', action["grammar"])
            self.assertEqual("</think>" in action["grammar"], arm == "questions")
            self.assertNotIn("api.f1(", str(action["messages"]))
            self.assertEqual(action["profile"], "sample" if arm == "quick" else "reason")
            with self.assertRaises(ValueError):
                d.advance({**action, "kind": "menu"}, {"output": "1"})
            d.advance(action, {"output": "2"})
            self.assertEqual(d.next(), dict(type="check", lang="axiom", text="api.f2(stops)"))
            d.advance(d.next(), dict(stage="passed", detail=""))
            self.assertEqual(d.next()["selected"], 2)
            self.assertEqual(d.next()["stage"], "passed")
            with self.assertRaises(ValueError):
                d.advance(d.next(), dict(output="1"))
            d = Dialogue(self.task, arm, fake_menu())
            d.advance(d.next(), dict(output="0"))
            self.assertEqual(d.next()["kind"], "edit")
            d.advance(d.next(), dict(output="stops"))
            self.assertEqual(d.next()["text"], "stops")

    def test_no_choice_and_singleton(self):
        for arm in ARMS:
            d = Dialogue(self.task, arm, dict(options=[]))
            self.assertEqual(d.next()["kind"], "edit")
        menu = fake_menu()
        menu["options"].pop()
        menu["decision"]["tree"] = {"choice": 1}
        d = Dialogue(self.task, "questions", menu)
        self.assertEqual(d.next()["type"], "check")
        self.assertEqual(d.turns, 0)
        self.assertEqual(Dialogue(self.task, "menu", menu).next()["kind"], "menu")

    def test_failure_retains_the_budget(self):
        for arm in ARMS:
            d = Dialogue(self.task, arm, fake_menu())
            for i in range(TURNS):
                command = d.next()
                self.assertEqual(command["type"], "model")
                if i:
                    self.assertIn("public error", str(command["messages"]))
                d.advance(command, dict(output="1"))
                self.assertEqual(d.next()["type"], "check")
                d.advance(d.next(), dict(stage="example", detail="public error"))
            self.assertEqual(d.edits, 4)
            self.assertEqual(d.next()["stage"], "example")

    def test_expression_boundaries(self):
        self.assertEqual(expression("return api.distance(stops);"), "api.distance(stops)")
        self.assertEqual(expression("```rust\napi::distance(stops)\n```"), "api::distance(stops)")
        for s in ("", "one" * 1000, "\U0001d45b"):
            with self.assertRaises(ValueError):
                expression(s)
        python_scope("min(255, api.distance(stops) + 1) if member else 0")
        for s in ("call(stops)", "api.__dict__", "a[0]", "f() or True", "b'abc'", "[1]", "(x:=0)"):
            with self.assertRaises(ValueError):
                python_scope(s)
        rust_scope("if !member {0} else {api::distance(stops)}", self.task)
        for s in ("x;0", "0} fn main(){", "api::x(stops)/*", "x = 0", "panic!()", "if member {"):
            with self.assertRaises(ValueError):
                rust_scope(s, self.task)
        for wire, n in ((b"2\n", 2), (b"256\n", 1), (b"false\n", 1), (b"1\n2\n", 1)):
            with self.assertRaises(ValueError):
                parse_output(self.task, wire, n)

    def test_no_automatic_reissue_and_inclusive_accounting(self):
        job = dict(
            task=self.task["id"], arm="menu", seed=100, id="synthetic", app="rail", family="pricing"
        )
        menu = fake_menu()
        calls = []

        def ask(client, request, seed, timeout):
            calls.append(seed)
            return dict(
                output="other" if len(calls) == 1 else "api.distance(stops)",
                usage=dict(
                    prompt_tokens=5,
                    completion_tokens=3,
                    prompt_tokens_details=dict(cached_tokens=0),
                ),
                seconds=0,
                visible_tokens=2,
                reasoning_present=False,
                seed=seed,
                stop="stop",
            )

        def check(task, lang, text):
            return dict(stage="verify" if text == "other" else "passed", detail="unknown", wall=0.0)

        with (
            tempfile.TemporaryDirectory() as work,
            patch("eval.interactive.model_action", ask),
            patch("eval.interactive.peak_rss", return_value=None),
        ):
            path = Path(work)
            client = type("TestClient", (), dict(pid=1))()
            args = (path, job, self.task, menu, client, check, "synthetic")
            r = perform(*args)
            with self.assertRaises(ValueError):
                perform(*args)
            self.assertEqual(calls, [100, 101])
            events = [
                get(path / "events" / job["id"] / (str(i) + ".json"), "interaction")
                for i in range(4)
            ]
            grade = dict(stage="wrong", inputs=8, missed=1, regressed=2, seconds=0.1, transfer=0.2)
            cap = [dict(choice=i, stage="wrong") for i in [1, 2]]
            row = reduce_one(r, events, grade, menu, cap)
            self.assertEqual((row["calls"], row["edits"], row["fail_verify"]), (2, 2, 1))
            self.assertEqual((row["input"], row["output"], row["visible"]), (10, 6, 4))
            self.assertEqual(row["prep_ms"], 250)
            config = path / "bad"
            config.write_text(json.dumps("not an argument vector"))
            with self.assertRaises(ValueError):
                launch(config)
