import json
import tempfile
import unittest
from pathlib import Path

from axiom.parse import parse
from axiom.session import Session
from axiom.store import Store
from axiom.verify import z
from eval.cold import ARMS, dispatch, indicators, installed_doc, jobs, packet, plan
from eval.installed import begin
from eval.onboarding import LESSONS, READ_NAME, READ_SOURCE


class ColdDesign(unittest.TestCase):
    def test_inventory(self):
        rows = jobs()
        self.assertEqual(len({j["id"] for j in rows}), len(ARMS) * len(LESSONS))
        self.assertEqual(plan()["paid_cap"], 0)
        self.assertEqual(jobs(), rows)
        for t in LESSONS:
            self.assertCountEqual([j["arm"] for j in rows if j["task"] == t.name], ARMS)

    def test_migration_reply_size(self):
        requests = []
        size = 4300

        def ask(req):
            requests.append(req)
            if "budget" in req and req["budget"] == size:
                return {"changes": ["complete"]}
            return {"code": "context_overflow", "required_bytes": size}

        self.assertEqual(installed_doc(ask, action="changes", since="a")["changes"], ["complete"])
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1], {**requests[0], "budget": size})
        for size in (1, 4096, 262145, "4300", None):
            requests.clear()
            with self.subTest(required=size), self.assertRaisesRegex(ValueError, "bootstrap size"):
                installed_doc(ask, action="changes", since="a")
            self.assertEqual(len(requests), 1)
        with self.assertRaisesRegex(ValueError, "invalid bootstrap"):
            installed_doc(lambda req: {"code": "context_overflow", "required_bytes": 4352})

    def test_isolated_tool(self):
        do = Session(None).request
        for bad in [
            "echo ok",
            '{"op":"hello"}\n{"op":"begin"}',
            '{"op":"hello","op":"begin"}',
            '{"op":"hello","budget":NaN}',
        ]:
            self.assertEqual(
                dispatch(do, "lookup", {"stop": "stop", "output": bad})[1]["code"], "request"
            )
        self.assertEqual(
            dispatch(do, "help", {"stop": "stop", "output": '{"op":"docs"}'})[1]["code"],
            "feature_disabled",
        )
        self.assertEqual(
            dispatch(do, "lookup", {"stop": "length", "output": '{"op":"commit"}'})[1]["code"],
            "truncated",
        )
        extra = json.loads(packet(do, "packet", True))
        self.assertEqual(extra[2]["since"], "0.1.0.dev1")
        self.assertEqual(
            {doc["id"] for doc in extra[3:]},
            {"session." + key for key in extra[0]["operations"]}
            | {"edit." + key for key in extra[0]["modes"]},
        )

    @unittest.skipIf(z is None, "solver optional")
    def test_every_seed(self):
        for lesson in LESSONS:
            with (
                self.subTest(lesson=lesson.name),
                tempfile.TemporaryDirectory() as work,
                Store(Path(work) / "test", create=True) as db,
            ):
                admission = lesson.admission()
                head = db.publish(
                    db.head(),
                    {lesson.binding: parse(lesson.source), READ_NAME: parse(READ_SOURCE)},
                    create=True,
                )
                do = Session(db, edit=[lesson.binding], read=[READ_NAME]).request
                state, failure = begin(do, lesson, head.summary())
                self.assertEqual(failure["code"], admission["seed"])
                self.assertEqual(do({"op": "commit"})["code"], "unverified")
                self.assertEqual(db.head(), head)
                self.assertEqual(len(state["bindings"]), 2)

    def test_failed_proof_and_fresh_proof_are_distinct(self):
        cell = dict(
            job={"task": "channel"},
            initial={"bindings": [dict(name="office.channel", ref="a")]},
            session={"initial_tokens": 4, "events": []},
            snapshot={"before": {"revision": 1}, "after": {"revision": 2}},
        )

        def event(req, res):
            cell["session"]["events"].append(
                dict(
                    request=req,
                    result=res,
                    tool_tokens=2,
                    tool_s=0.1,
                    reply={
                        "stop": "stop",
                        "usage": {"prompt_tokens": 12, "completion_tokens": 8},
                        "seconds": 0.2,
                    },
                )
            )

        event(dict(op="context", ref="a"), {})
        event(dict(op="verify", ref="a"), dict(code="overflow"))
        event(dict(op="patch", ref="a"), dict(ref="b", changed=True))
        event(dict(op="verify", ref="a"), dict(status="error", code="stale_ref"))
        flags = indicators(cell)
        self.assertTrue(flags["diagnosed"] and flags["inspected"])
        self.assertFalse(flags["verified"])
        self.assertEqual(flags["stale"], 1)
        event(dict(op="verify", ref="b"), dict(status="proved"))
        self.assertTrue(indicators(cell)["verified"])
        event(dict(op="patch", ref="b"), dict(ref="c", changed=True))
        self.assertFalse(indicators(cell)["verified"])
