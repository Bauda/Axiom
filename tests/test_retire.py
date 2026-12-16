import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.modular import Engine
from axiom.module_relation import compare_modules
from axiom.modules import execute, resolve
from axiom.retire import grant, retire
from axiom.verify import z
from bench.retire import reviewed
from bench.retire_cases import CASES


def simple():
    return {
        "format": 1,
        "entry": "shop.amount",
        "bindings": {
            "old.estimate": "def estimate x:u8 -> u8 effects pure body min x 101",
            "old.v1.flag": "def flag p:u8 -> bool effects pure body eq p 37",
            "older.still": "def still n:u8 -> u8 effects pure body n",
            "rates.limit": "def limit n:u8 -> u8 effects pure body if ge n 101 101 n",
            "rates.a_flag": "def a_flag n:u8 -> bool effects pure body eq n 36",
            "rates.b_flag": "def b_flag n:u8 -> bool effects pure body eq n 37",
            "shop.amount": dict(
                signature="def amount x:u8 -> u8 effects pure",
                let=[["v", "old.estimate", "x"], ["again", "old.estimate", "x"]],
                body="v",
            ),
            "unused.audit": dict(
                signature="def audit n:u8 -> bool effects pure",
                let=[["flag", "old.v1.flag", "n"]],
                body="flag",
            ),
        },
    }


def migrate(doc, output=None, **kwargs):
    return retire(doc, "old", "rates", "fresh", output, **kwargs)


class Permissions(unittest.TestCase):
    def test_components_and_nested_targets(self):
        scope = grant(resolve(simple()), "old", "rates", "fresh")
        self.assertEqual(scope.calls, 3)
        self.assertEqual(
            scope.moves, {"old.estimate": "fresh.estimate", "old.v1.flag": "fresh.v1.flag"}
        )
        self.assertNotIn("older.still", scope.retired)
        self.assertEqual(len(scope.library), 3)

    def test_reject_ambiguous_or_empty_authority(self):
        for prefixes in [
            ("old", "old", "fresh"),
            ("old", "old.other", "fresh"),
            ("old", "rates", "rates.nested"),
            ("old", "rates", "unused"),
            ("old", "rates", "shop.amount"),
            ("shop", "rates", "fresh"),
            ("older", "rates", "fresh"),
            ("missing", "rates", "fresh"),
            ("old", "absent", "fresh"),
            ("old", "rates", "a.b.c.d.e.f.g.h"),
            ("old", "rates", "bad-namespace"),
        ]:
            with self.subTest(prefixes=prefixes), self.assertRaises(Fault):
                retire(simple(), *prefixes)
        with self.assertRaises(Fault):
            migrate(simple(), method="unchecked")

    def test_library_closure_even_for_unused_members(self):
        for target in ("older.still", "old.estimate", "shop.amount"):
            doc = simple()
            doc["bindings"]["rates.extra"] = dict(
                signature="def extra x:u8 -> u8 effects pure",
                let=[["v", target, "x"]],
                body="v",
            )
            with self.assertRaisesRegex(Fault, "unsupported") as fault:
                migrate(doc)
            self.assertEqual(fault.exception.info["dependency"], target)
        doc = simple()
        doc["bindings"]["rates.extra"] = dict(
            signature="def extra k:u8 -> u8 effects pure",
            tail=["gt k 0", "rates.extra", "sub k 1"],
            body="k",
        )
        with self.assertRaisesRegex(Fault, "unsupported"):
            migrate(doc)


@unittest.skipUnless(z, "verification extra")
class Retirement(unittest.TestCase):
    def test_all_or_nothing_including_unreachable_clients(self):
        original = simple()
        doc = copy.deepcopy(original)
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "saved"
            result = migrate(doc, output)
            self.assertEqual(result["status"], "proved", result)
            self.assertEqual(result["calls"], 3)
            self.assertTrue(result["saved"])
            self.assertEqual(doc, original)
            data = json.loads(output.read_bytes())
            self.assertEqual(data["bindings"]["older.still"], doc["bindings"]["older.still"])
            self.assertEqual(data["bindings"]["unused.audit"]["let"][0][1], "fresh.v1.flag")
            after = resolve(data)
            self.assertEqual(after.snapshot, result["snapshot"])
            self.assertEqual(len(after.units), result["verified"])
            self.assertEqual(Engine().verify(after)["status"], "proved")
            self.assertFalse(any(n.startswith("old.") for n in after.units))
            self.assertEqual(compare_modules(resolve(doc), after)["status"], "proved")
            for x in range(256):
                self.assertEqual(execute(after, (x,)), min(x, 101))
                self.assertIs(execute(after, (x,), "unused.audit"), x == 37)
            existing = output.read_bytes()
            with self.assertRaisesRegex(Fault, "output_exists"):
                migrate(doc, output)
            self.assertEqual(output.read_bytes(), existing)
            self.assertEqual(list(Path(work).iterdir()), [output])

    def test_insufficient_provider_and_wrong_late_change(self):
        doc = simple()
        del doc["bindings"]["rates.b_flag"]
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "missing"
            r = migrate(doc, out)
            self.assertEqual(r["target"], "old.v1.flag")
            self.assertEqual(r["code"], "search_exhausted")
            self.assertNotIn("adapters", r)
            self.assertFalse(out.exists())
            self.assertEqual(len(r["search"]), 2)
            self.assertTrue(any(x.get("code") == "behavior_change" for x in r["events"]))
            # A change in the old copy must invalidate an existing successful mapping.
            doc["bindings"]["old.v1.flag"] = "def flag p:u8 -> bool effects pure body eq p 36"
            self.assertEqual(migrate(doc, out)["status"], "proved")

    def test_unchanged_weak_contract_and_witness_refinement(self):
        fixed = migrate(simple(), method="observed")
        self.assertEqual(fixed["status"], "unknown")
        solved = migrate(simple(), method="adaptive")
        self.assertEqual(solved["status"], "proved")
        self.assertGreaterEqual(solved["search"]["old.v1.flag"]["differences"], 1)
        self.assertEqual(solved["adapters"]["fresh.v1.flag"]["let"][0][1], "rates.b_flag")

    def test_replay_does_not_authorize_an_invalid_candidate(self):
        doc = simple()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "out"
            with patch(
                "axiom.retire.render",
                return_value={
                    "signature": "def estimate x:u8 -> u8\neffects pure\npre true\npost true",
                    "let": [["s", "old.estimate", "x"]],
                    "body": "s",
                },
            ):
                result = migrate(doc, path)
                self.assertEqual(result["status"], "inconsistent")
                self.assertFalse(path.exists())
            self.assertEqual(migrate(doc, path, timeout_ms=0)["code"], "timeout")
            self.assertFalse(path.exists())
            doc["bindings"]["older.still"] = "def still n:u8 -> u8 effects pure body add n 1"
            self.assertEqual(migrate(doc, path)["phase"], "original")
            self.assertFalse(path.exists())

    def test_nonliteral_domain_and_contract_strength(self):
        doc = simple()
        doc["bindings"]["old.estimate"] = (
            "def estimate x:u8 -> u8 effects pure pre eq x 78 post lt result 40 body 7"
        )
        doc["bindings"]["shop.amount"]["signature"] += " pre eq x 78"
        doc["bindings"]["rates.a_weak"] = "def a_weak x:u8 -> u8 effects pure body 7"
        doc["bindings"]["rates.z_ok"] = "def z_ok x:u8 -> u8 effects pure post le result 9 body 7"
        r = migrate(doc, method="adaptive")
        self.assertEqual(r["status"], "proved", r)
        self.assertGreaterEqual(r["search"]["old.estimate"]["abstract"], 1)
        self.assertEqual(r["adapters"]["fresh.estimate"]["let"][0][1], "rates.z_ok")

    def test_safety_of_second_adapter_after_publication_checks(self):
        from axiom.retire import replace_package

        def wrong(*args):
            doc = replace_package(*args)
            # A plausible faulty target still passes its unconstrained postcondition.
            doc["bindings"]["fresh.v1.flag"]["let"][0][1] = "rates.a_flag"
            return doc

        with (
            tempfile.TemporaryDirectory() as work,
            patch("axiom.retire.replace_package", side_effect=wrong),
        ):
            out = Path(work) / "out"
            r = migrate(simple(), out)
            self.assertEqual((r["phase"], r["code"]), ("comparison", "behavior_change"))
            self.assertFalse(out.exists())

    def test_real_call_required_even_for_observed_identity(self):
        doc = simple()
        doc["bindings"]["old.estimate"] = "def estimate x:u8 -> u8 effects pure body x"
        doc["bindings"]["rates.keep"] = "def keep n:u8 -> u8 effects pure body n"
        r = migrate(doc)
        self.assertEqual(r["status"], "proved")
        self.assertEqual(r["adapters"]["fresh.estimate"]["let"][0][1], "rates.keep")

    def test_owner_cli_and_installed_recipe(self):
        from axiom.cli import dispatch
        from axiom.module_cli import document

        card = dispatch(["docs", "get", "recipe.retire"])
        path = "examples/points.axm"
        self.assertEqual(document(path), card["module"])
        args = ["module", "retire", path, "loyalty", "--using", "points", "--as", "bridge"]
        with tempfile.TemporaryDirectory() as work:
            saved = str(Path(work) / "saved.axm")
            preview = dispatch(args)
            self.assertNotIn("saved", preview)
            self.assertEqual(preview["status"], "proved")
            result = dispatch([*args, "-o", saved])
            self.assertEqual(result["snapshot"], preview["snapshot"])
            self.assertEqual(result["calls"], 3)
            self.assertEqual(dispatch(["module", "compare", path, saved])["status"], "proved")
            self.assertEqual(dispatch(["module", "run", saved, "40"])["result"], 100)
            edited = resolve(document(saved))
            for n in range(256):
                self.assertEqual(execute(edited, (n,)), min(n, 30) * 3 + n // 4)
                self.assertEqual(execute(edited, (n,), "receipt.stamp"), min(n, 30) * 3)
            for bad in (args[:-1], [*args, "--trust"], [*args, "-o", saved, "-o", saved]):
                with self.assertRaises(Fault):
                    dispatch(bad)
            draft = card["module"]
            del draft["bindings"]["points.triple"]
            self.assertEqual(retire(draft, "loyalty", "points", "bridge")["status"], "unknown")

    def test_no_out_of_scope_change_even_with_equal_results(self):
        from axiom.retire import replace_package

        def wrong(*args):
            doc = replace_package(*args)
            doc["bindings"]["shop.amount"]["body"] = "again"
            return doc

        with (
            tempfile.TemporaryDirectory() as work,
            patch("axiom.retire.replace_package", side_effect=wrong),
        ):
            out = Path(work) / "out"
            r = migrate(simple(), out)
            self.assertEqual((r["status"], r["code"]), ("inconsistent", "roundtrip"))
            self.assertFalse(out.exists())

    def test_study_scope_validator(self):
        c = CASES[0]
        r = retire(c.document("named"), "retired", "current", "compat")
        reviewed(c, "named", r["adapters"])
        r["adapters"]["compat.counter"]["let"][0][1] = "retired.counter"
        with self.assertRaisesRegex(ValueError, "outside scope"):
            reviewed(c, "named", r["adapters"])
