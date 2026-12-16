import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.cli import dispatch
from axiom.core import Fault
from axiom.module_relation import compare_modules
from axiom.modules import execute, resolve
from axiom.verify import z
from bench.equiv_cases import CASES, MODES, graph, oracle
from bench.equivalence import read, validate


def document(source, entry="main"):
    return {"format": 1, "entry": entry, "bindings": source}


def direct(body, *, pre="true", post="true"):
    return resolve(
        document({"main": f"def main x:u8 -> u8 effects pure pre {pre} post {post} body {body}"})
    )


def nested(expr, *, call="x", body="value", domain="le x 10", key="api.route"):
    return document(
        {
            key: f"def route p:u8 -> u8 effects pure pre le p 20 body {expr}",
            "main": dict(
                signature=f"def main x:u8 -> u8 effects pure pre {domain}",
                let=[["value", key, call]],
                body=body,
            ),
        }
    )


def cycle(expr):
    return resolve(
        document(
            {
                "helper": "def helper a:u8 -> bool effects pure body " + expr,
                "main": dict(
                    signature="def main x:u8 -> bool effects pure",
                    tail=["gt x 0", "second", "sub x 1"],
                    body="false",
                ),
                "second": dict(
                    signature="def second n:u8 -> bool effects pure",
                    let=[["v", "helper", "n"]],
                    tail=["gt n 0", "main", "sub n 1"],
                    body="v",
                ),
            }
        )
    )


@unittest.skipUnless(z, "verification extra")
class Equality(unittest.TestCase):
    def assert_change(self, a, b):
        result = compare_modules(a, b)
        self.assertEqual(
            (result["status"], result.get("code")), ("refuted", "behavior_change"), result
        )
        self.assertTrue(result["replayed"])
        inputs = tuple(result["witness"][n] for n in a.units[a.entry].signature.names)
        for side, module in zip(("before", "after"), (a, b), strict=True):
            self.assertEqual(execute(module, inputs), result[side])
        self.assertNotEqual(result["before"], result["after"])
        return result

    def test_renaming_and_memoization(self):
        a, b = [resolve(nested("p", key=n)) for n in ("api.route", "version.route")]
        self.assertNotEqual(a.snapshot, b.snapshot)
        self.assertEqual(a.identity, b.identity)
        self.assertEqual(compare_modules(a, b)["work"]["identical"], 1)
        self.assertEqual(compare_modules(a, b, method="inline")["work"]["hits"], 1)
        self.assertNotEqual(compare_modules(a, b)["key"], compare_modules(b, a)["key"])

    def test_boundary_inputs_and_different_caller_scope(self):
        a = resolve(nested("p"))
        for expr in ("if eq p 20 1 p", "add p 0"):
            b = resolve(nested(expr))
            self.assertEqual(compare_modules(a, b)["status"], "proved")
        self.assert_change(a, resolve(nested("if eq p 10 0 p")))
        # An input that fails inside the private binding must be translated
        # through a changed actual argument before it can fail at the entry.
        u, v = [resolve(nested(e, call="add x 10")) for e in ("p", "if eq p 20 0 p")]
        result = self.assert_change(u, v)
        self.assertEqual(result["witness"], {"x": 10})
        self.assertEqual(result["work"]["lifted"], 0)

    def test_dead_result_and_weak_contracts(self):
        a, b = [resolve(nested(e, body="0")) for e in ("p", "add p 1")]
        r = compare_modules(a, b)
        self.assertEqual(r["status"], "proved")
        self.assertGreaterEqual(r["work"]["queries"], 2)
        self.assert_change(resolve(nested("p")), resolve(nested("add p 1")))

    def test_different_declaration_or_unverified_operand(self):
        old = direct("x")
        for after in (direct("x", pre="ge x 1"), direct("x", post="eq x result")):
            r = compare_modules(old, after)
            self.assertEqual((r["status"], r["code"]), ("unsupported", "interface_change"))
        for side in ("before", "after"):
            bad = direct("add x 1")
            r = compare_modules(bad, old) if side == "before" else compare_modules(old, bad)
            self.assertEqual(r["code"], "unverified_operand")
            self.assertEqual(r["side"], side)
        broken = resolve(
            document(
                {
                    "main": "def main x:u8 -> u8 effects pure body x",
                    "unused": "def unused n:u8 -> u8 effects pure body sub n 1",
                }
            )
        )
        self.assertEqual(compare_modules(old, broken)["code"], "unverified_operand")

    def test_verified_mutual_cycle_and_changed_private_calls(self):
        a, b = cycle("eq a 0"), cycle("le a 0")
        self.assertEqual(compare_modules(a, b)["status"], "proved")
        self.assertEqual(compare_modules(a, b, method="inline")["status"], "unsupported")
        # A change in the second member must never be overlooked. This
        # example has no accepted change of the entry's result at x=0.
        changed = cycle("false")
        self.assertNotEqual(execute(a, (1,)), execute(changed, (1,)))
        self.assertNotEqual(compare_modules(a, changed)["status"], "proved")
        self.assertEqual(compare_modules(a, a)["status"], "proved")

    def test_no_proof_for_a_missed_limit_or_bad_replay(self):
        a, b = direct("x"), direct("0")
        self.assertEqual(compare_modules(a, b, timeout_ms=0)["status"], "unknown")
        with patch("axiom.module_relation.CALLS", 1):
            self.assertEqual(compare_modules(a, b)["code"], "limit")
        with patch("axiom.module_relation.NODES", 1):
            self.assertEqual(compare_modules(a, b)["code"], "limit")
        with patch("axiom.module_relation.execute", return_value=1):
            self.assertEqual(compare_modules(a, b)["status"], "inconsistent")

    def test_small_observations_and_deep_equal_pair(self):
        for c in CASES:
            for kind in MODES:
                for side in (True, False):
                    mod = graph(c, kind, 0, side)
                    for args, y in oracle(c, kind, 0, side):
                        self.assertEqual(execute(mod, args), y)
        x, y = (graph(CASES[5], "masked", 11, b) for b in (False, True))
        r = compare_modules(x, y)
        self.assertEqual(r["status"], "proved")
        self.assertEqual(r["work"]["congruence"], 11)
        self.assertLess(r["work"]["expanded"], 10)

    def test_installed_equivalence_recipe(self):
        old = dispatch(["docs", "get", "language.module"])["module"]
        new = dispatch(["docs", "get", "recipe.equivalence"])["module"]
        self.assertEqual(compare_modules(resolve(old), resolve(new))["status"], "proved")
        new["bindings"]["caps.fee"] = new["bindings"]["caps.fee"][:-1] + "4"
        self.assert_change(resolve(old), resolve(new))
        a = "examples/parcel.axm"
        b = "examples/parcel-refactor.axm"
        self.assertEqual(dispatch(["module", "compare", a, b])["status"], "proved")
        for value in (0, 194, 195, 196, 255):
            self.assertEqual(
                [dispatch(["module", "run", f, str(value)])["result"] for f in (a, b)],
                [min(value, 195) + 20] * 2,
            )

    def test_command_pins_actual_operands(self):
        with tempfile.TemporaryDirectory() as work:
            a, b = [Path(work) / name for name in ("left.axm", "right.axm")]
            a.write_text(json.dumps(nested("p")), encoding="ascii")
            b.write_text(json.dumps(nested("add p 0")), encoding="ascii")
            command = ["module", "compare", str(a), str(b)]
            self.assertEqual(dispatch(command)["status"], "proved")
            b.write_text(json.dumps(nested("add p 1")), encoding="ascii")
            self.assertEqual(dispatch(command)["code"], "behavior_change")
            for invalid in (["module", "compare", "-", "-"], [*command, "--proof", "token"]):
                with self.assertRaises(Fault):
                    dispatch(invalid)


class ComparisonAudit(unittest.TestCase):
    def test_correctness_receipts_are_required(self):
        path = Path(__file__).resolve().parents[1] / "research"
        rows = read(path / "042-linux.csv")
        native = read(path / "042-native.csv")
        validate(rows, native)
        with self.assertRaises(ValueError):
            validate(rows[:-1], native)
        with self.assertRaises(ValueError):
            validate(rows, [dict(native[0], match="0" * 64), *native[1:]])
        with self.assertRaises(ValueError):
            validate([dict(rows[0], status="unknown", code="invented"), *rows[1:]], native)
        changed = next(i for i, r in enumerate(rows) if r["status"] == "refuted")
        rows[changed]["witness"] = "12"
        with self.assertRaises(ValueError):
            validate(rows, native)
