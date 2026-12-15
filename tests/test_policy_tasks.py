"""Only public fixtures, never perform model calls or run model code in unit tests."""

import ast
import csv
import json
import sys
import unittest
from collections import Counter
from dataclasses import replace
from unittest.mock import patch

from axiom.flow import parse_flow
from axiom.flow_cli import edit
from axiom.guard_search import fits
from axiom.policy_examples import read_examples
from axiom.policy_menu import stamp
from eval.comparison import observation
from eval.policies import study
from eval.policies.admission import corpus, material
from eval.policies.apps import APPS
from eval.policies.engine import mismatches
from eval.policies.grading import condition, grade, prepare
from eval.policies.materials import encode, order
from eval.policies.prompts import ASSISTANCE, CASES
from eval.policies.render import program
from eval.trial import plan, record, schedule


class Study(unittest.TestCase):
    def test_inventory(self):
        rows = schedule(study)
        self.assertEqual(len(set(r["id"] for r in rows)), 720)
        self.assertEqual(sum(len(study.VIEWS[r["arm"]]) for r in rows), 1320)
        self.assertEqual(Counter(r["seed"] for r in rows), {s: 240 for s in study.SEEDS})
        self.assertEqual(set(Counter(t.family for t in CASES).values()), {8})
        self.assertEqual(set(Counter(t.public["app"] for t in CASES).values()), {4})
        info = plan(study)
        self.assertEqual(info["max_output_tokens"], 491520)
        self.assertEqual(
            info["id"], "692744212aae2896abd65e53b65713c9ed0a82f1ad74ee33cace293fc9faa7af"
        )

    def test_live_runs_require_frozen_menus(self):
        study.require_compiler("0.1.0.dev12")
        with self.assertRaisesRegex(ValueError, "077628d"):
            study.require_compiler("future-build")

    def test_generate_only_imports_public_tasks(self):
        import subprocess

        blocked = ("apps", "oracles", "admission", "grading")
        check = (
            "import sys; from eval.policies.study import CASES,request;"
            " request(CASES[0],'contrast');"
            f" assert not {{'eval.policies.'+name for name in {blocked!r}}}.intersection(sys.modules)"
        )
        subprocess.run([sys.executable, "-c", check], check=True)

    def test_references_and_public_material(self):
        with study.ADMISSION.open() as f:
            approved = {r["task"]: r for r in csv.DictReader(f)}
        self.assertEqual(set(approved), set(ASSISTANCE))
        self.assertEqual(sum(int(r["inputs"]) for r in approved.values()), 82016)
        self.assertEqual(sum(int(r["change"]) for r in approved.values()), 3458)
        for t in CASES:
            item = t.public
            a = next(a for a in APPS if a.name == item["app"])
            version = int(t.name[-1])
            self.assertEqual(encode(item), encode(material(a, version)))
            self.assertEqual(len(item["examples"]["histories"]), 1)
            base = parse_flow(item["program"])
            data = encode(item["examples"])
            _, examples = read_examples(base, data)
            self.assertFalse(fits(base, examples))
            change = a.changes[version - 1]
            revised = edit(base, change.rule, "when", change.desired)
            self.assertTrue(fits(revised, examples))
            self.assertEqual(base.interface, revised.interface)
            report = ASSISTANCE[t.name]["report"].copy()
            key = report.pop("menu")
            self.assertEqual(report["compiler"], "0.1.0.dev12")
            with patch("axiom.policy_menu.VERSION", report["compiler"]):
                self.assertEqual(key, stamp(base, data, report))
            with patch("axiom.policy_menu.VERSION", "future-build"):
                self.assertNotEqual(key, stamp(base, data, report))
            self.assertEqual(sorted(order(t.name, report)), [c["index"] for c in report["choices"]])
            self.assertEqual(study.request(t, "light"), study.request(t, "contrast"))
            for arm in study.VIEWS:
                msg = study.request(t, arm)
                self.assertIn(item["examples"]["request"], msg[1]["content"])
                self.assertNotIn(key, json.dumps(msg))
                self.assertNotIn(approved[t.name]["oracle"], json.dumps(msg))
                self.assertIn(program(base, arm == "rust"), msg[1]["content"])
        t = CASES[0]
        with self.assertRaises(ValueError):
            study.request(replace(t, public={}), "python")
        with self.assertRaises(ValueError):
            prepare(t, {**approved[t.name], "oracle": "wrong"})
        self.assertEqual(prepare(t, approved[t.name])[1:], corpus(APPS[0], 1)[:3])

    def test_expressions_are_one_condition(self):
        f = APPS[0].flow()
        for code in (
            "excess: op == 0 and balance + units > 6",
            "blocked: locked and not trusted",
            "deposit: op in (0,1)",
            "blocked: min(balance, units) > 4",
        ):
            label, guard = condition(f, code, "python")
            ast.parse(program(f, override=(label, guard), driver=True))
        for bad in (
            "deposit: x",
            "deposit: True # comment",
            "deposit: globals()",
            "deposit: balance.real",
            "deposit: True\nprint(2)",
            "deposit: (balance:=0)",
            "debit: True",
            "deposit: True; return 3",
            "blocked: 'string'",
        ):
            self.assertIsNone(condition(f, bad, "python"))
        for bad in (
            "blocked: include!(x)",
            "blocked: true //",
            "debit: true",
            "deposit: std::process::exit(0)",
        ):
            self.assertIsNone(condition(f, bad, "rust"))
        self.assertEqual(
            condition(f, "blocked: locked && !trusted", "rust"), ("blocked", "locked && !trusted")
        )

    def test_unchanged_and_silent_regression(self):
        old = b"0 1\n0 2\n0 3\n"
        new = b"1 0\n0 2\n0 3\n"
        self.assertEqual(mismatches(old, new, old), {"missed": 1, "regressions": 0})
        self.assertEqual(mismatches(old, new, b"1 0\n0 0\n0 3\n"), {"missed": 0, "regressions": 1})
        self.assertEqual(mismatches(old, new, b""), {})
        with self.assertRaises(ValueError):
            mismatches(b"", new, old)

    def test_budget_and_invalid_attempts(self):
        row = next(r for r in schedule(study) if r["arm"] == "located")
        t = study.LOOKUP[row["task"]]

        class Fixture:
            pid = 0

            def request(self, route, payload, timeout):
                self.seen = payload
                return {
                    "choices": [{"message": {"content": "unknown: True"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 37},
                }

        client = Fixture()
        with patch("eval.trial.peak_rss", return_value=None):
            a = record(client, row, "fixture", study)
        self.assertEqual(a["stage"], "generated")
        self.assertEqual(client.seen["seed"], row["seed"])
        self.assertFalse(client.seen["cache_prompt"])
        self.assertGreater(a["prep_ms"], 0)
        self.assertGreater(a["prep_queries"], 0)
        data = (parse_flow(t.public["program"]), b"", b"", b"")
        self.assertEqual(grade(t, "axiom-located", a, data)["outcome"], "format")
        a["reply"]["stop"] = "length"
        self.assertEqual(grade(t, "python-located", a, data)["outcome"], "truncated")
        with self.assertRaises(ValueError):
            grade(t, "rust", a, data)
        result = {
            **study.telemetry(a, {}),
            "grade_ms": 100,
            "request_ms": 200,
            "input": 10,
            "output": 2,
            "outcome": "pass",
            "regressions": 0,
            "missed": 0,
            "stop": "stop",
        }
        study.validate_row(result, row)
        self.assertAlmostEqual(observation(result)[2], 0.3 + a["prep_ms"] / 1000)
        for key in ("prep_ms", "regressions", "missed"):
            with self.assertRaises(ValueError):
                study.validate_row({**result, key: -1}, row)
