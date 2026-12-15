"""Checks for bounded guard synthesis and data integrity in the public diagnostic."""

import csv
import json
import unittest
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.flow import parse_flow
from axiom.flow_cli import edit
from axiom.guard_patch import Test as Fact
from axiom.guard_patch import clauses, negate, numbers, stem
from axiom.policy_examples import read_examples, suggestions
from axiom.verify import z
from bench.repair_study import report, tasks, validate
from eval.policies.materials import encode


class RepairStudy(unittest.TestCase):
    def test_ledger(self):
        with Path("research/026-search.csv").open() as f:
            rows = list(csv.DictReader(f))
        data = report(rows)
        for label, good, covered in (
            ("plain", 3, 9),
            ("current", 5, 15),
            ("shape", 1, 13),
            ("narrow", 18, 34),
        ):
            self.assertEqual((data[label]["first"], data[label]["capacity"]), (good, covered))
        with self.assertRaises(ValueError):
            report(rows[:-1])
        with self.assertRaises(ValueError):
            report(rows + rows[:1])
        with self.assertRaises(ValueError):
            report([dict(rows[0], first="6", options="2"), *rows[1:]])

    def test_seal(self):
        cases = tasks()
        rows = [dict(task=c["name"], method="plain", choices=[]) for c in cases]
        data = dict(
            version=VERSION, tasks=digest("repair-tasks", cases), methods=["plain"], rows=rows
        )
        seal = digest("repair-choices", data)
        self.assertEqual(validate(dict(data, key=seal))[0], seal)
        data["rows"].pop()
        with self.assertRaisesRegex(ValueError, "source changed"):
            validate(dict(data, key=seal))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            validate(dict(data, key=digest("repair-choices", data)))

    def test_bounded_clauses(self):
        self.assertEqual(numbers({"ten", "010", "first", "4294967296"}), [1, 10])
        self.assertEqual(stem("entries"), "entry")
        f = parse_flow(tasks()[0]["program"])
        x = f.rules[0].guard
        self.assertEqual(negate(negate(x)), x)
        a, b = (Fact(g, 1, 1, ("same",)) for g in (x, negate(x)))
        self.assertEqual(list(clauses([a, b], 1, False)), [(1, b.expr), (1, x)])
        self.assertEqual(list(clauses([a], 3, True)), [(7, x)])

    @unittest.skipIf(z is None, "solver optional")
    def test_fresh_checks_agree_on_typed_exceptions(self):
        from axiom.guard_search import fits

        for name in ("credits_2", "credits_4"):
            case = next(c for c in tasks() if c["name"] == name)
            f = parse_flow(case["program"])
            data = encode(case["examples"])
            _, examples = read_examples(f, data)
            first, baseline = [
                suggestions(f, data, variant="narrow", screen=flag) for flag in (True, False)
            ]
            self.assertTrue(first["choices"])
            self.assertEqual(
                [x["id"] for x in first["choices"]], [x["id"] for x in baseline["choices"]]
            )
            for c in first["choices"]:
                new = edit(f, c["rule"], "when", c["when"])
                self.assertEqual(new.identity, c["id"])
                self.assertEqual(new.interface, f.interface)
                self.assertTrue(fits(new, examples))
            self.assertEqual(
                first["choices"][0]["operation"], "exclude" if name.endswith("_2") else "expand"
            )
            self.assertIn("trusted", json.dumps(first["choices"][0]["when"]))
