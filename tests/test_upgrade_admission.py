import csv
import unittest

from axiom.modules import execute, resolve
from axiom.verify import Budget, z
from eval.upgrade.admission import plans, row
from eval.upgrade.conventional import build_source, slots_ok
from eval.upgrade.public import ADMITTED, LANGS, READOUT, project, rows
from eval.upgrade.tools import check, meter


class PublicTasks(unittest.TestCase):
    def test_inventory_and_no_solution_in_public_inputs(self):
        tasks = rows()
        with ADMITTED.open(encoding="ascii", newline="") as stream:
            records = list(csv.DictReader(stream))
        self.assertEqual(len(records), 60)
        self.assertEqual(len(tasks), 40)
        self.assertEqual(sum(int(r["changed"]) for r in records), 6929)
        self.assertEqual(sum(int(r["masked"]) for r in records), 4688)
        for (c, v, t, old, target), r in zip(plans(), records, strict=True):
            for k, value in row(t, old, target).items():
                self.assertEqual(r[k], str(value))
            if not v:
                self.assertGreater(int(r["masked"]), 0)
                self.assertNotIn(t["id"], tasks)
                continue
            self.assertEqual(tasks[t["id"]], t)
            self.assertEqual(len(t["examples"]), 2)
            self.assertEqual(
                set(t),
                {
                    "id",
                    "family",
                    "app",
                    "description",
                    "request",
                    "examples",
                    "api",
                    "old",
                    "initial",
                    "compatibility",
                },
            )
            for lang in LANGS:
                slots = c.reference(lang, v)
                slots_ok(t, lang, slots, False)
                if lang != "axiom":
                    source = build_source(t, lang, slots, False)
                    self.assertIn("readout", source)
                    self.assertIn("decision", source)
            module = resolve(project(t))
            for n in (0, 1, 128, 255):
                self.assertEqual(execute(module, (n,), READOUT), t["compatibility"][n])
            xs, y = t["examples"][0]
            self.assertNotEqual(execute(module, xs), y)

    def test_editor_scope(self):
        c, _, task, _, _ = next(plans())
        for lang in LANGS:
            valid = c.reference(lang, 1)
            for s in (
                "n",
                "api.name(n+1)",
                "api.name(api.other(n),n)",
                "api.__extra(n)",
                "api.value(" * 33 + "n" + ")" * 33,
            ):
                with self.assertRaises(ValueError):
                    slots_ok(task, lang, {**valid, c.first.name: s}, False)
            with self.assertRaises(ValueError):
                slots_ok(task, lang, {**valid, "access": "n"}, False)
            with self.assertRaises(ValueError):
                slots_ok(task, lang, {**valid, "decision": "n\nmore"}, False)
            if lang != "axiom":
                expr = "api.value(n)" if lang == "python" else "api::value(n)"
                with self.assertRaises(ValueError):
                    slots_ok(task, lang, {**valid, "decision": expr}, False)

    @unittest.skipUnless(z, "verification extra")
    def test_meter_and_masked_change(self):
        original = Budget.query
        with meter() as count:
            self.assertIsNotNone(Budget(3000).query(z.BoolVal(True)))
        self.assertIs(Budget.query, original)
        self.assertEqual(count["solver_calls"], 1)
        self.assertGreater(count["solver_ns"], 0)
        c, _, task, old, _ = next(plans())
        t = {**task, "examples": [[[0, True], old[1]], [[1, True], old[3]]]}
        slots = c.reference("axiom", 1)
        slots.update(c.reference("axiom", 0))
        result = check(t, "axiom", slots)
        self.assertEqual(result["stage"], "passed")
        self.assertGreater(result["solver_calls"], 0)
        slots[c.first.name] = slots[c.second.name]
        result = check(t, "axiom", slots)
        self.assertEqual(result["stage"], "compatibility")
        self.assertTrue(result["feature_examples"])
        self.assertIs(Budget.query, original)
