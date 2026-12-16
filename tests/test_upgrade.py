"""Study 044. Synthetic inputs below cannot be scored as real model evidence."""

import csv
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from axiom.verify import z
from eval import interactive
from eval.ledger import get, put
from eval.upgrade.admission import plans
from eval.upgrade.dialogue import ARMS, TURNS, Dialogue, parse_reply
from eval.upgrade.dynamic import solve
from eval.upgrade.grade import grade, tables
from eval.upgrade.prepare import verified
from eval.upgrade.public import labels
from eval.upgrade.report import describe, load, reduce_one
from eval.upgrade.study import STUDY, inventory, schedule
from eval.upgrade.tools import check


def answer(text, seed=5):
    return dict(
        seed=seed,
        output=text,
        seconds=0.0,
        stop="stop",
        visible_tokens=3,
        reasoning_present=True,
        usage=dict(
            prompt_tokens=5,
            completion_tokens=4,
            total_tokens=9,
            prompt_tokens_details=dict(cached_tokens=0),
        ),
    )


class Upgrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.menus = inventory()
        cls.order = schedule(cls.tasks, cls.menus)
        cls.t = next(iter(cls.tasks.values()))
        cls.menu = cls.menus[cls.t["id"]]

    def test_schedule_and_public_info(self):
        self.assertEqual(len(self.order), 720)
        self.assertEqual(self.order, schedule(self.tasks, self.menus))
        self.assertEqual(len(tables(self.tasks)), 40)
        for t in self.tasks.values():
            menu = self.menus[t["id"]]
            self.assertEqual(menu["axiom"]["slots"], menu["python"]["slots"])
            for arm in ARMS:
                d = Dialogue(t, arm, menu)
                q = d.next()["messages"][1]["content"]
                self.assertEqual("Approved library" in q, arm not in ("compact", "dynamic"))
                self.assertIn(t["request"], q)
                self.assertNotIn(str(t["compatibility"]), q)
                self.assertEqual(q.count("must return"), 2)
                if arm in ("compact", "dynamic", "packet"):
                    self.assertTrue(d.auto)
                    self.assertEqual(d.names, ["decision"])
        d = Dialogue(self.t, "compact", dict(axiom=dict(slots={})))
        self.assertFalse(d.auto)
        self.assertIn("Approved library", str(d.next()))
        self.assertEqual(len(d.names), 3)

    def test_exhaustive_control_strict_functions(self):
        halve = tuple(x // 2 for x in range(256))
        inc = tuple(x + 1 if x <= 127 else -1 for x in range(256))
        api = [("halve", halve), ("increase", inc)]
        self.assertEqual(
            solve(api, tuple(x // 2 + 1 for x in range(256)))[0], "api.increase(api.halve(n))"
        )
        self.assertEqual(solve(api, inc)[0], None)
        self.assertIsNone(solve([("halve", halve)], tuple(x // 64 for x in range(256)))[0])
        self.assertEqual(solve([("halve", halve)], tuple(halve))[1], 1)

    def test_edit_scope_and_repair(self):
        a, b = labels(self.t)
        d = Dialogue(self.t, "manual", self.menu)
        slots = self.menu["axiom"]["slots"]
        d.advance(d.next(), answer(f"{a} = {slots[a]}"))
        self.assertEqual(d.next()["text"], {a: slots[a]})
        d.advance(d.next(), dict(stage="format", detail="missing"))
        self.assertIn("missing", str(d.next()))
        d.advance(d.next(), answer(f"{b} = {slots[b]}\ndecision = n"))
        self.assertEqual(d.next()["text"], {**slots, "decision": "n"})
        d.advance(d.next(), dict(stage="example", detail="expected"))
        d.advance(d.next(), answer(f"decision = {a}"))
        self.assertEqual(d.next()["text"], {**slots, "decision": a})
        d.advance(d.next(), dict(stage="passed"))
        self.assertEqual(d.next()["stage"], "passed")
        self.assertEqual(d.turns, 3)
        with self.assertRaises(ValueError):
            d.advance(d.next(), answer("n"))
        for code in ("decision = 1\ndecision = 2", "hack = n", "\n", "é", "n" * 1025):
            with self.assertRaises(ValueError):
                parse_reply(code, ["decision"])
        for text in ("n if n == 7 else 0", "return n;", "decision: n"):
            self.assertIn("decision", parse_reply(text, ["decision"]))
        for arm in ARMS:
            d = Dialogue(self.t, arm, self.menu)
            for _ in range(TURNS):
                d.advance(d.next(), answer("wrong = x"))
                self.assertEqual(d.next()["text"], {})
                d.advance(d.next(), dict(stage="format"))
            self.assertEqual(d.next()["stage"], "format")
            self.assertEqual(d.edits, TURNS)

    @unittest.skipUnless(z, "verification extra")
    def test_metered_compiler_and_public_repair(self):
        result = verified(self.t)
        self.assertEqual(result["status"], "proved")
        self.assertEqual(result["slots"], self.menu["axiom"]["slots"])
        self.assertGreater(result["solver_calls"], 0)
        slots = {**result["slots"], "decision": self.t["initial"]["py"]}
        bad = check(self.t, "axiom", slots)
        self.assertEqual(bad["stage"], "example")
        self.assertTrue(bad["compatible"])
        slots["decision"] = next(plans())[0].reference("axiom", 1)["decision"]
        self.assertEqual(check(self.t, "axiom", slots)["stage"], "passed")
        slots["decision"] = "n + 1"
        self.assertEqual(check(self.t, "axiom", slots)["stage"], "verify")
        slots[labels(self.t)[0]] = "api.missing(n)"
        self.assertEqual(check(self.t, "axiom", slots)["stage"], "verify")

    def test_replay_never_promotes_a_failed_submission(self):
        record = {
            "job": {"arm": "compact"},
            "elapsed": 1.0,
            "prepare": 0.1,
            "deadline": False,
            "final": {"stage": "verify", "edit": {**self.menu["axiom"]["slots"], "decision": "n"}},
        }
        with patch(
            "eval.upgrade.grade.behavior", return_value=dict(stage="pass", seconds=0.1)
        ) as score:
            result = grade(self.t, record, None)
        self.assertEqual(score.call_count, 1)
        self.assertEqual(score.call_args.args[1], "python")
        self.assertEqual(result["stage"], "verify")
        self.assertEqual(result["transfer"]["stage"], "pass")
        self.assertFalse(result["transfer"]["matches"])

    def test_receipt_charge_and_duplicate_detection(self):
        plan = {"fixture": True, "paid_cap": 0}
        job = {
            **next(j for j in self.order if j["arm"] == "compact" and j["task"] == self.t["id"]),
            "id": "synthetic",
        }
        toy = replace(
            STUDY,
            schedule=lambda tasks, menus: [job],
            plan=lambda: plan,
            require_version=lambda: None,
        )
        client = type("Fixture", (), dict(pid=1))()
        replies = iter(["decision = n", "decision = n//2"])

        def ask(client, request, seed, timeout):
            return answer(next(replies), seed)

        def tool(task, lang, slots):
            return dict(
                stage="example" if slots["decision"] == "n" else "passed",
                compatible=True,
                detail="public only",
                wall=0.0,
                solver_calls=3,
            )

        with (
            tempfile.TemporaryDirectory() as work,
            patch("eval.interactive.model_action", ask),
            patch("eval.interactive.peak_rss", return_value=None),
        ):
            path = Path(work)
            put(path / "manifest.json", "manifest", dict(kind="empirical", plan=plan))
            args = (toy, path, job, self.t, self.menu, client, tool, "fixture")
            record = interactive.perform(*args)
            with self.assertRaises(ValueError):
                interactive.perform(*args)
            put(path / "attempts" / "synthetic.json", "attempt", record)
            stored, events = interactive.sealed(toy, path)[0]
            self.assertEqual(stored, record)
            self.assertEqual(len(events), 4)
            self.assertEqual(events[2]["result"]["seed"], job["seed"] + 1)
            g = dict(
                stage="wrong",
                inputs=512,
                missed=1,
                regressed=2,
                transfer=None,
                seconds=0.2,
                solver_calls=4,
            )
            row = reduce_one(record, events, g, self.menu)
            self.assertEqual(row["solver_queries"], self.menu["axiom"]["solver_calls"] + 10)
            summary = describe([row])
            self.assertEqual((row["calls"], row["edits"], row["fail_example"]), (2, 2, 1))
            self.assertEqual(summary["input"] + summary["output"], 18)
            self.assertEqual(summary["wrong_with_regression"], 1)
            self.assertIsNone(summary["tokens_per_pass"])
            with self.assertRaises(ValueError):
                reduce_one({**record, "kind": "fixture"}, events, g, self.menu)
            csvpath = path / "synthetic.csv"
            with csvpath.open("w", encoding="ascii", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
                writer.writerow(row)
            with self.assertRaises(ValueError):
                load(csvpath)
            first = path / "events" / job["id"] / "0.json"
            self.assertEqual(get(first, "interaction"), events[0])
            first.write_bytes(first.read_bytes().replace(b"decision = n", b"decision = 3"))
            with self.assertRaises(ValueError):
                interactive.sealed(toy, path)

    def test_reject_incomplete_or_cached_usage(self):
        valid = answer("decision = n")
        interactive.validate_call(valid, 5)
        for key, bad in (
            ("visible_tokens", -1),
            ("seed", 4),
            ("seconds", float("nan")),
            ("output", None),
        ):
            with self.assertRaises(ValueError):
                interactive.validate_call({**valid, key: bad}, 5)
        for field, bad in (("total_tokens", 99), ("prompt_tokens_details", {"cached_tokens": 1})):
            with self.assertRaises(ValueError):
                interactive.validate_call({**valid, "usage": {**valid["usage"], field: bad}}, 5)
