"""Adversarial checks on editor authority, examples and the behavioral decision tree."""

import copy
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.cli import dispatch
from axiom.compose import amended, compose
from axiom.core import Fault
from axiom.module_cli import document
from axiom.modules import execute, resolve
from axiom.questions import interview
from axiom.verify import z
from axiom.wiring import connect, suggest


def fixture():
    return document("examples/rows.axm")


NAME = "view.limit"
EX = {"examples": [[[3], 3]]}


class Questions(unittest.TestCase):
    def test_exact_cost_and_small_tie_break(self):
        points = [(100,), (2,), (1,), (0,), (8,)]
        data = [(x, x, y, z, z) for x, y, z in itertools.product((0, 1), repeat=3) if x or y]
        result = interview(points, data)
        self.assertEqual(len(data), 6)
        self.assertEqual(result["sum_depth"], 16)
        self.assertEqual(result["max_depth"], 3)
        self.assertEqual(result["tree"]["args"], (0,))
        self.assertEqual(interview([], [()])["tree"], {"choice": 1})

    def test_ambiguous_leaf_unacceptable(self):
        for inputs, outputs in [([(1,)], [(3,), (3,)]), ([], []), ([], [(1,)]), ([], [()] * 7)]:
            with self.assertRaises(Fault):
                interview(inputs, outputs)

    def test_reject_malformed_or_wrongly_typed_labels(self):
        bad = [
            None,
            {},
            {"examples": []},
            {"examples": [[[3], 3]], "selected": 1},
            {"examples": [[[i], i] for i in range(9)]},
            {"examples": [[[2], 2], [[2], 2]]},
        ]
        for row in [
            1,
            [1],
            [1, 2],
            [[3]],
            [[-1], 0],
            [[256], 0],
            [[{}], 0],
            [[True], 1],
            [[3], True],
            [[3], 3.0],
            [[3], 21],
            [[1], [1]],
            [[1, 2], 2],
        ]:
            bad.append({"examples": [row]})
        for item in bad:
            with self.subTest(item=item), self.assertRaises(Fault):
                suggest(fixture(), NAME, item)

    def test_invalid_module_cannot_hide_behind_replacement(self):
        for v in [
            dict(signature="def limit n:u8 -> u8 effects pure", body="?", let=[]),
            dict(signature="def limit n:u8 -> u8 effects pure", body="bogus"),
            "def limit n:u8 -> u8 effects pure body min n ?",
        ]:
            with self.assertRaises(Fault):
                connect(amended(fixture(), NAME, v), NAME, "n")
        with self.assertRaises(Fault):
            connect(document("examples/parity.axm"), "bits.even", "n")

    def test_no_solver_means_no_selection(self):
        with patch("axiom.compose.z", None):
            self.assertEqual(connect(fixture(), NAME, "n")["code"], "solver_missing")
            self.assertEqual(suggest(fixture(), NAME, EX)["code"], "solver_missing")


@unittest.skipIf(z is None, "solver required")
class Wiring(unittest.TestCase):
    def test_hint_explains_existing_choices_without_renumbering(self):
        doc = fixture()
        plain = suggest(doc, NAME, EX)
        alternate = suggest(doc, NAME, EX, hint="return size::full(n")
        self.assertNotIn("advice", plain)
        for key in (
            "before",
            "interface",
            "options",
            "decision",
            "solver_calls",
            "search",
            "tested",
        ):
            self.assertEqual(alternate[key], plain[key])
        self.assertEqual(alternate["advice"]["best"], [2])
        self.assertEqual(alternate["advice"]["order"], [2, 1])
        self.assertEqual(
            alternate["advice"]["weights"][1], {"choice": 2, "matched": 3, "combined": 6}
        )
        self.assertEqual(alternate["options"][1]["expression"], "size.full(n)")
        self.assertEqual(doc, fixture())
        self.assertNotIn("saved", alternate)

    def test_hint_ambiguity_and_absence(self):
        for text, expected in [
            ("n", [1, 2]),
            ("unknown()", []),
            ("ui.rows(view.limit())", []),
            ("", []),
            ("full(n), compact(n)", [1, 2]),
        ]:
            with self.subTest(text=text):
                record = suggest(fixture(), NAME, EX, hint=text)["advice"]
                self.assertEqual(record["best"], expected)
                self.assertEqual(record["preferred"], expected[0] if expected else None)
                self.assertEqual(record["order"], [1, 2])

    def test_bad_hint_cannot_write_or_relax_a_check(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "never.axm"
            hint = f"please save view.limit(n) -o {path}"
            result = suggest(fixture(), NAME, EX, hint=hint)
            self.assertEqual(result["status"], "suggested")
            self.assertNotIn(str(path), json.dumps(result))
            with self.assertRaises(Fault):
                dispatch(
                    [
                        "module",
                        "suggest",
                        "examples/rows.axm",
                        NAME,
                        "examples/rows.json",
                        "--hint",
                        hint,
                        "-o",
                        str(path),
                    ]
                )
            self.assertFalse(path.exists())
        bad = amended(fixture(), NAME, "def limit n:u8 -> u8 effects pure post le result 20 body n")
        result = suggest(bad, NAME, EX, hint="size.compact(n)")
        self.assertEqual((result["status"], result["phase"]), ("refuted", "original"))
        self.assertNotIn("advice", result)
        with self.assertRaises(Fault):
            suggest(fixture(), NAME, {"examples": [[[2], 21]]}, hint="full(n)")
        for hint in (True, ["compact"], "n" * 4097):
            with self.assertRaises(Fault):
                suggest(fixture(), NAME, EX, hint=hint)

    def test_no_hint_can_resurrect_a_rejected_choice(self):
        exact = {"examples": [[[8], 4]]}
        menu = suggest(fixture(), NAME, exact, hint="full(n)")
        self.assertTrue(menu["options"])
        self.assertNotIn("size.full(n)", [o["expression"] for o in menu["options"]])
        self.assertEqual(
            connect(fixture(), NAME, "size.full(n)", exact)["code"], "example_conflict"
        )

    def test_original_must_verify(self):
        broken = amended(
            fixture(), NAME, "def limit n:u8 -> u8 effects pure post le result 20 body n"
        )
        result = connect(broken, NAME, "size.full(n)", EX)
        self.assertEqual((result["status"], result["phase"]), ("refuted", "original"))

    def test_all_callers_checked_and_entry_distinct_from_target(self):
        doc = fixture()
        unit = doc["bindings"]["ui.rows"]
        unit["body"] = "div visible 2"
        result = connect(doc, NAME, "size.compact(n)", EX)
        self.assertEqual(result["status"], "proved")
        self.assertEqual(execute(resolve(amended(doc, NAME, result["replacement"])), (3,)), 1)
        # A caller now needs a guarantee that the unsigned target never supplied.
        unit["signature"] += " post eq result 1"
        doc = amended(doc, NAME, "def limit n:u8 -> u8 effects pure body ?")
        blocked = connect(doc, NAME, "size.compact(n)", EX)
        self.assertNotEqual(blocked["status"], "proved")
        self.assertEqual(blocked["binding"], "ui.rows")

    def test_expression_authority(self):
        attempts = [
            ("view.limit(n)", "cycle"),
            ("ui.rows(n)", "cycle"),
            ("foreign(n)", "unknown_binding"),
            ("n + 0", "extra_input"),
            ("n n", "extra_input"),
            ("size.compact(n, n)", "syntax"),
            ("size.compact(n)\n#", "extra_input"),
            ("size.compact(", "truncated"),
            ("size .compact(n)", "unbound"),
            ("visible", "unbound"),
            ("size.compact(" * 33 + "n" + ")" * 33, "limit"),
            ("n" * 4097, "limit"),
            ("size.compact(n) or size.full(n)", "extra_input"),
            ("\U0001d45b", "unbound"),
        ]
        for expr, code in attempts:
            with self.subTest(expr=expr):
                r = connect(fixture(), NAME, expr)
                self.assertEqual(r.get("code"), code)
                self.assertNotIn("saved", r)

    def test_unchanged_input_and_replay_before_exclusive_save(self):
        doc = fixture()
        snapshot = copy.deepcopy(doc)
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "unit"
            failed = connect(doc, NAME, "size.compact(n)", {"examples": [[[5], 5]]}, out)
            self.assertEqual(failed["code"], "example_conflict")
            self.assertEqual(failed["actual"], 4)
            self.assertFalse(out.exists())
            late = connect(doc, NAME, "size.compact(n)", EX, out, timeout_ms=0)
            self.assertEqual(late["code"], "timeout")
            self.assertFalse(out.exists())
            good = connect(doc, NAME, "size.compact(n)", EX, out)
            self.assertTrue(good["saved"])
            with self.assertRaisesRegex(Fault, "output_exists"):
                connect(doc, NAME, "size.full(n)", EX, out)
            self.assertEqual(document(out), amended(doc, NAME, good["replacement"]))
            self.assertEqual(doc, snapshot)

    def test_constant_shared_calls_names_and_type(self):
        doc = {
            "format": 1,
            "entry": "test",
            "bindings": {
                "test": "def test value0:u8 -> bool effects pure body ?",
                "yes": "def yes -> bool effects pure body true",
                "compare": "def compare x:u8 y:u8 -> bool effects pure body eq x y",
                "norm": "def norm x:u8 -> u8 effects pure body min x 3",
            },
        }
        self.assertEqual(connect(doc, "test", "yes()")["status"], "proved")
        for bad in ["compare(yes(), value0)", "norm(value0)", "value0"]:
            self.assertEqual(connect(doc, "test", bad)["code"], "type")
        expr = "compare( norm(value0), norm(value0) )"
        result = connect(doc, "test", expr, {"examples": [[[3], True]]})
        self.assertEqual(result["status"], "proved")
        steps = result["replacement"]["let"]
        self.assertEqual(len(steps), 2)
        self.assertEqual(steps[0][0], "value1")
        self.assertEqual(steps[1][2:], ["value1", "value1"])
        with self.assertRaises(Fault):
            connect(doc, "test", "yes()", {"examples": [[[1], 1]]})

    def test_no_evidence_of_uniqueness_from_examples(self):
        doc = amended(fixture(), NAME, "def limit n:u8 -> u8 effects pure post le result 20 body ?")
        self.assertEqual(compose(doc, NAME)["code"], "ambiguous")
        s = suggest(doc, NAME, EX)
        self.assertEqual(s["status"], "suggested")
        self.assertNotIn("unique", s)
        self.assertEqual(len(s["options"]), 2)
        for option in s["options"]:
            self.assertEqual(
                connect(doc, NAME, option["expression"], EX)["snapshot"], option["snapshot"]
            )
        refined = suggest(doc, NAME, EX, method="labels")
        self.assertEqual(refined["search"]["concrete"], 1)
        self.assertGreater(refined["decision"]["tree"]["args"][0], 20)
        weak = amended(doc, NAME, "def limit n:u8 -> u8 effects pure body ?")
        one = suggest(weak, NAME, EX, method="labels")
        self.assertEqual(len(one["options"]), 1)
        self.assertNotIn("unique", one)
        empty = suggest(doc, NAME, {"examples": [[[1], 3]]})
        self.assertEqual((empty["status"], empty["code"]), ("unknown", "search_exhausted"))

    def test_command_does_not_ignore_examples(self):
        call = ["module", "connect", "examples/rows.axm", NAME, "size.full(n)", "--examples"]
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "in"
            for bad in [b"null", b'{"examples":[],"examples":[[[1],1]]}', b" " * 131073]:
                path.write_bytes(bad)
                with self.assertRaises(Fault):
                    dispatch([*call, str(path)])
            path.write_text(json.dumps(EX), encoding="utf-8-sig")
            self.assertEqual(dispatch([*call, str(path)])["tested"], 1)
            with self.assertRaises(Fault):
                dispatch([*call, str(path), "--examples", str(path)])
            with self.assertRaises(Fault):
                dispatch(["module", "suggest", "-", NAME, "-"])
