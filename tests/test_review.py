"""The registered public comparison must remain reproducible after compiler upgrades."""

import csv
import json
import subprocess
import sys
import unittest
from collections import Counter
from dataclasses import replace
from unittest.mock import patch

from axiom.core import digest
from axiom.flow import parse_flow
from axiom.flow_cli import edit
from axiom.policy_menu import stamp
from eval.marv.check import replacement
from eval.policies.materials import encode
from eval.review import study
from eval.review.admission import APPS, check_examples, material, prepare
from eval.review.grading import marv_condition
from eval.trial import schedule


class Review(unittest.TestCase):
    def test_cells(self):
        rows = schedule(study)
        self.assertEqual(
            digest("order", rows),
            "efa2673b7a7233b4e963cca820828a888d024580a270dbb03ef8e2e9b4b07c7c",
        )
        self.assertEqual(len(set(r["id"] for r in rows)), 720)
        self.assertEqual(sum(len(study.VIEWS[r["arm"]]) for r in rows), 960)
        self.assertEqual(Counter(r["seed"] for r in rows), {s: 240 for s in study.SEEDS})
        self.assertEqual(set(Counter(t.family for t in study.CASES).values()), {8})
        self.assertEqual(set(Counter(t.public["app"] for t in study.CASES).values()), {4})
        study.require_compiler("0.1.0.dev19")
        with self.assertRaises(ValueError):
            study.require_compiler("unfrozen")

    def test_separation(self):
        blocked = (
            "editing",
            "play",
            "catalog",
            "scheduling",
            "data",
            "oracles",
            "admission",
            "grading",
        )
        check = (
            "import sys; from eval.review import study; from eval.trial import schedule;"
            " schedule(study);"
            f" assert not {{'eval.review.'+n for n in {blocked!r}}}.intersection(sys.modules)"
        )
        subprocess.run([sys.executable, "-c", check], check=True)

    def test_public_evidence(self):
        with study.ADMISSION.open() as f:
            rows = {r["task"]: r for r in csv.DictReader(f)}
        self.assertEqual(set(rows), set(study.ASSISTANCE))
        self.assertEqual(sum(int(r["inputs"]) for r in rows.values()), 46816)
        apps = {a.name: a for a in APPS}
        for t in study.CASES:
            version = int(t.name[-1])
            app = apps[t.public["app"]]
            self.assertEqual(encode(t.public), encode(material(app, version)))
            original = parse_flow(t.public["program"])
            change = app.changes[version - 1]
            new = edit(original, change.rule, "when", change.desired)
            check_examples(original, new, t.public)
            option = replacement(original, change)
            self.assertEqual(marv_condition(original, ": ".join(option)), option)
            info = study.ASSISTANCE[t.name]
            report = info["report"].copy()
            key = report.pop("menu")
            with patch("axiom.policy_menu.VERSION", "0.1.0.dev19"):
                self.assertEqual(key, stamp(original, encode(t.public["examples"]), report))
            self.assertEqual(study.request(t, "quick"), study.request(t, "ranked"))
            self.assertEqual(study.choices(t, "ranked"), sorted(study.choices(t, "shuffled")))
            for arm in study.VIEWS:
                msg = study.request(t, arm)
                self.assertIn(t.public["examples"]["request"], msg[1]["content"])
                self.assertIn("Example 2 starts", msg[1]["content"])
                self.assertNotIn(key, json.dumps(msg))
                self.assertNotIn(rows[t.name]["oracle"], json.dumps(msg))
                if arm not in study.CHOOSERS:
                    self.assertIn("Possible labels", msg[1]["content"])
                    self.assertNotIn("Proposed replacements", msg[1]["content"])
                self.assertEqual(
                    bool(study.grammar(t, arm)), arm == "quick" and bool(study.choices(t, arm))
                )
        with self.assertRaises(ValueError):
            prepare(t, {**rows[t.name], "oracle": "wrong"})
        with self.assertRaises(ValueError):
            study.request(replace(t, public={}), "ranked")

    def test_scope_and_charges(self):
        t = study.CASES[0]
        flow = parse_flow(t.public["program"])
        for bad in (
            "outside: unknown",
            "advance: true",
            "advance",
            "outside: true\nnext",
            "outside: point == 1 //",
        ):
            self.assertIsNone(marv_condition(flow, bad))
        for arm in study.VIEWS:
            prep = study.assistance(t, arm)
            self.assertGreater(prep["prep_ms"], 0)
            self.assertGreater(prep["prep_queries"], 0)
            job = {"task": t.name, "arm": arm}
            row = {
                **prep,
                "outcome": "format",
                "grade_ms": 0,
                "solver_ms": prep["prep_solver_ms"],
                "selected": "",
                "grammar_bytes": len(study.grammar(t, arm) or ""),
            }
            study.validate_row(row, job)
            for overwrite in (dict(selected="7"), dict(prep_queries=0), dict(grammar_bytes=100000)):
                with self.assertRaises(ValueError):
                    study.validate_row({**row, **overwrite}, job)
