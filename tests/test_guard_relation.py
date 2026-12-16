import itertools
import json
import tempfile
import unittest
from pathlib import Path

from axiom.cli import dispatch
from axiom.core import Expr, Fault
from axiom.evaluate import evaluate
from axiom.flow import expression, parse_flow
from axiom.flow_cli import edit
from axiom.flow_runtime import transition
from axiom.flow_verify import verify_flow
from axiom.guard_patch import Test as Fact
from axiom.guard_patch import clauses
from axiom.guard_relation import constant_under_tag, distance, roots
from axiom.policy_examples import suggestions
from axiom.policy_menu import stamp
from axiom.verify import z
from bench.relative import read, service_report, validate
from eval.policies.materials import encode

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "examples/flows/gap.axf"
EXAMPLES = FLOW.with_suffix(".json")
WATCH = FLOW.read_text(encoding="utf-8")


class Quantities(unittest.TestCase):
    def test_related_spellings(self):
        for a, b in (
            ("locked", "lock"),
            ("exchanged", "exchange"),
            ("returning", "returns"),
            ("member", "nonmember"),
            ("tag_names", "name"),
        ):
            self.assertTrue(roots([a]) & roots([b]))
        self.assertFalse(roots(["sample"]) & roots(["safe"]))

    def test_single_tag_makes_only_related_siblings_constant(self):
        scope = (("mode", "u8"), ("ready", "bool"))
        tags = {Expr("var", "u8", value=0)}
        for text, expected in [
            ("mode != 2 or ready", None),
            ("not (mode != 2)", True),
            ("mode == 3 and ready", False),
            ("mode == 2 or not ready", True),
            ("ready", None),
        ]:
            term = expression(text, scope, "bool", "when")
            self.assertIs(constant_under_tag(term, (2, True), tags), expected)

    def test_fourth_fact_is_explicit(self):
        facts = [Fact(Expr("var", "bool", value=i), 1, 1 << i, ("field", i)) for i in range(4)]
        self.assertEqual(len(list(clauses(facts, 15, True))), 14)
        for needed in (False, True):
            all_four = min(clauses(facts, 15, needed, factors=4), key=lambda p: p[0])
            self.assertEqual(all_four[0], 4)
            for ctx in itertools.product((False, True), repeat=4):
                self.assertEqual(evaluate(all_four[1], ctx, "when"), all(ctx) == needed)

    def test_distance_does_not_wrap(self):
        a, b = [Expr("var", "u32", value=i) for i in range(2)]
        for x, y in itertools.product([0, 1, 2**31, 2**32 - 1], repeat=2):
            self.assertEqual(evaluate(distance(a, b), (x, y), "when"), abs(x - y))

    @unittest.skipUnless(z, "verification extra")
    def test_relative_menu_has_to_replay(self):
        with tempfile.TemporaryDirectory() as working:
            folder = Path(working)
            menu, out = folder / "menu", folder / "out"
            args = ["flow", "suggest", str(FLOW), str(EXAMPLES), "--relative"]
            self.assertEqual(dispatch(args)["strategy"], "relative")
            for invalid in ("--local", "--relative", "--typo"):
                with self.assertRaises(Fault):
                    dispatch([*args, invalid])
            offered = dispatch([*args, "-o", str(menu)])
            self.assertEqual(offered["strategy"], "relative")
            self.assertIn("max(left, right)", offered["choices"][0]["display"])
            original = menu.read_bytes()
            pick = ["flow", "pick", str(FLOW), str(EXAMPLES), str(menu), "1", "-o", str(out)]
            for strategy in ("paths", "local", "relations", ["relative"], None):
                changed = dict(offered, strategy=strategy)
                del changed["menu"]
                changed["menu"] = stamp(parse_flow(WATCH), EXAMPLES.read_bytes(), changed)
                menu.write_text(json.dumps(changed), encoding="utf-8")
                with self.assertRaisesRegex(Fault, "flow_menu"):
                    dispatch(pick)
                self.assertFalse(out.exists())
            menu.write_bytes(original)
            self.assertEqual(dispatch(pick)["status"], "saved")
            compare = ["flow", "compare", str(FLOW), str(out)]
            self.assertEqual(dispatch(compare)["status"], "refuted")
            preserved = dispatch([*compare, "--except", "locked and abs(left - right) >= 3"])
            self.assertEqual(preserved["status"], "proved")
            with self.assertRaisesRegex(Fault, "output_exists"):
                dispatch(pick)

    @unittest.skipUnless(z, "verification extra")
    def test_proof_and_both_directions(self):
        original = parse_flow(WATCH)
        for request, relation in [
            (
                "Signal a gap of at least three. Keep the existing limit.",
                lambda a, b, c: abs(a - b) >= 3,
            ),
            (
                "Signal a gap of at least three when the lock is active. Keep limit checks.",
                lambda a, b, c: c and abs(a - b) >= 3,
            ),
            ("Signal whenever left is more than two units above right.", lambda a, b, c: a > b + 2),
        ]:
            with self.subTest(request=request):
                data = encode(
                    {
                        "request": request,
                        "histories": [[[[4, 1, True], [1]]], [[[4, 4, True], [0]]]],
                    }
                )
                report = suggestions(original, data, variant="relations")
                selected = report["choices"][0]
                self.assertLessEqual(report["search"]["checks"], 24)
                self.assertLessEqual(report["search"]["examined"], 16384)
                self.assertLessEqual(len(report["choices"]), 6)
                candidate = edit(original, selected["rule"], "when", selected["when"])
                self.assertEqual(candidate.interface, original.interface)
                self.assertEqual(verify_flow(candidate)["status"], "proved")
                for x, y, f in itertools.product(
                    [0, 1, 2, 3, 4, 253, 254, 255], [0, 1, 2, 3, 4, 253, 254, 255], [False, True]
                ):
                    wanted = x == 255 or y == 255 or relation(x, y, f)
                    self.assertEqual(transition(candidate, (x, y, f), ())[1], (int(wanted),))


class Measurement(unittest.TestCase):
    def test_validate_rejects_missing_and_invalid_records(self):
        rows = read(ROOT / "research/039-grades.csv")
        validate(rows)
        self.assertEqual(len(rows), 240)
        with self.assertRaises(ValueError):
            validate(rows[:-1])
        for k, v in (
            ("method", "relative"),
            ("count", "16385"),
            ("truncated", "9"),
            ("ms", "inf"),
            ("answers", "110"),
            ("native_cases", "-1"),
            ("regressed", "-1"),
        ):
            with self.subTest(field=k), self.assertRaises(ValueError):
                validate([dict(rows[0], **{k: v}), *rows[1:]])

    def test_service_baseline_order_is_frozen(self):
        rows = read(ROOT / "research/039-services.csv")
        self.assertEqual(service_report(rows)["ground"]["first"], 5)
        with self.assertRaises(ValueError):
            service_report(rows[1:])
        for k, v in (("order", "00" * 32), ("position", "0"), ("checked", "25")):
            with self.subTest(field=k), self.assertRaises(ValueError):
                service_report([dict(rows[0], **{k: v}), *rows[1:]])
