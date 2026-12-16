import copy
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.defaults import Shape, validate
from axiom.modules import execute, resolve
from axiom.retire import replace_package, retire
from axiom.verify import z
from bench.default_controls import arguments
from bench.defaults import preflight


def timer():
    return {
        "format": 1,
        "entry": "client.due",
        "bindings": {
            "old.overdue": "def overdue n:u32 -> bool effects pure body ge div n 60000 15",
            "new.due": "def due threshold:u32 n:u32 -> bool effects pure body ge n threshold",
            "client.due": {
                "signature": "def due n:u32 -> bool effects pure",
                "let": [["due", "old.overdue", "n"]],
                "body": "due",
            },
        },
    }


def change(doc, path=None, ms=12000):
    return retire(doc, "old", "new", "bridge", path, timeout_ms=ms, defaults=True)


class Grants(unittest.TestCase):
    def test_strict_literal_arguments(self):
        goal = resolve(timer()).units["old.overdue"].signature
        allowed = {"new.due"}
        call = Shape("new.due", (None, 0), ("u32",)).render(goal, (3,))
        validate(call, goal, allowed)
        for args in [
            ["n", "n"],
            ["n"],
            ["n", "add 1 2"],
            ["n", "03"],
            ["n", "-0"],
            ["n", "3 "],
            ["n", "t"],
            ["n", "1", "2", "3"],
            ["false", "true"],
        ]:
            bad = copy.deepcopy(call)
            bad["let"][0][2:] = args
            with self.assertRaisesRegex(Fault, "roundtrip"):
                validate(bad, goal, allowed)
        for key, value in [
            ("body", "n"),
            ("signature", ""),
            ("tail", "n"),
            ("let", call["let"] * 2),
        ]:
            with self.assertRaisesRegex(Fault, "roundtrip"):
                validate({**call, key: value}, goal, allowed)
        with self.assertRaisesRegex(Fault, "roundtrip"):
            validate(call, goal, {"other.new"})
        for attempts in (None, [None], [[]], [["name", None, "x", "0"]]):
            with self.assertRaisesRegex(Fault, "roundtrip"):
                validate({**call, "let": attempts}, goal, allowed)

    def test_mining_order_and_fixture_hash(self):
        preflight()
        for a, b in itertools.product(range(1, 8), repeat=2):
            axes = (tuple(range(a)), tuple(range(b)))
            emitted = list(arguments(axes))
            self.assertEqual(len(emitted), a * b)
            self.assertEqual(set(emitted), set(itertools.product(*axes)))


@unittest.skipUnless(z, "verification extra")
class Settings(unittest.TestCase):
    def test_public_operator_and_installed_recipe(self):
        from axiom.cli import dispatch
        from axiom.module_cli import document

        card = dispatch(["docs", "get", "recipe.defaults"])
        path = "examples/timer.axm"
        self.assertEqual(document(path), card["module"])
        self.assertEqual(timer(), document(path))
        args = ["module", "retire", path, "old", "--using", "new", "--as", "bridge"]
        self.assertEqual(dispatch(args)["status"], "unknown")
        with tempfile.TemporaryDirectory() as work:
            dest = str(Path(work) / "timer.axm")
            for bad in (
                ["--defaults", "--defaults"],
                ["--defaults", "-o"],
                ["--defaults", "--allow"],
                ["-o", dest, "--defaults"],
            ):
                with self.assertRaises(Fault):
                    dispatch([*args, *bad])
            self.assertFalse(Path(dest).exists())
            proof = dispatch([*args, "--defaults", "-o", dest])
            self.assertEqual(proof["status"], "proved", proof)
            self.assertTrue(proof.get("saved"))
            self.assertEqual(dispatch(["module", "compare", path, dest])["status"], "proved")
            for k, expected in [(899999, False), (900000, True)]:
                self.assertIs(dispatch(["module", "run", dest, str(k)])["result"], expected)
        for kwargs in ({"defaults": "true"}, {"defaults": True, "method": "single"}):
            with self.assertRaisesRegex(Fault, "usage"):
                retire(timer(), "old", "new", "bridge", **kwargs)

    def test_infer_cutoff_only_with_permission(self):
        doc = timer()
        self.assertEqual(retire(doc, "old", "new", "bridge")["status"], "unknown")
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "timer.axm"
            proof = change(doc, out)
            self.assertEqual(proof["status"], "proved", proof)
            self.assertEqual(proof["verified"], 3)
            self.assertEqual(proof["adapters"]["bridge.overdue"]["let"][0][2:], ["900000", "n"])
            graph = resolve(json.loads(out.read_bytes()))
            for n in (0, 1, 899999, 900000, 900001, 2**32 - 1):
                self.assertIs(execute(graph, (n,)), n >= 900000)
            self.assertEqual(graph.snapshot, proof["snapshot"])
            self.assertEqual(doc, timer())
            with self.assertRaisesRegex(Fault, "output_exists"):
                change(doc, out)
            self.assertEqual(change(doc, ms=0)["code"], "timeout")

    def test_old_proof_and_new_precondition(self):
        doc = timer()
        doc["bindings"]["new.due"] = (
            "def due threshold:u32 n:u32 -> bool effects pure pre lt n 4294967295 body ge n threshold"
        )
        # The candidate is perfect across all but the final input.
        self.assertEqual(change(doc)["status"], "unknown")
        doc["bindings"]["old.overdue"] = "def overdue n:u32 -> bool effects pure body gt add n 1 1"
        r = change(doc)
        self.assertEqual((r["phase"], r["status"]), ("original", "refuted"))

    def test_abstract_results_are_not_executable_failures(self):
        doc = timer()
        doc["bindings"]["old.overdue"] = (
            "def overdue n:u32 -> bool effects pure post eq result true body true"
        )
        doc["bindings"]["new.due"] = "def due flag:bool n:u32 -> bool effects pure body flag"
        proof = change(doc)
        self.assertEqual(proof["status"], "unknown", proof)
        self.assertGreater(proof["search"]["old.overdue"]["abstract"], 0)
        self.assertEqual(proof["search"]["old.overdue"]["differences"], 0)
        doc["bindings"]["new.due"] = (
            "def due flag:bool n:u32 -> bool effects pure post eq result flag body flag"
        )
        self.assertEqual(change(doc)["status"], "proved")

    def test_reloaded_program_must_still_agree(self):
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "out"
            for arg, code in (("899999", "behavior_change"), ("add 1 899999", "roundtrip")):

                def corrupt(*args, value=arg):
                    changed = replace_package(*args)
                    changed["bindings"]["bridge.overdue"]["let"][0][2] = value
                    return changed

                with patch("axiom.retire.replace_package", side_effect=corrupt):
                    proof = change(timer(), out)
                self.assertEqual(proof["code"], code, proof)
                self.assertFalse(out.exists())

    def test_non_contiguous_legal_inputs(self):
        doc = timer()
        pre = " pre or le n 2 ge n 999000"
        doc["bindings"]["old.overdue"] = (
            "def overdue n:u32 -> bool effects pure" + pre + " body ge n 999000"
        )
        doc["bindings"]["client.due"]["signature"] += pre
        proof = change(doc)
        self.assertEqual(proof["status"], "proved", proof)
        self.assertLessEqual(proof["search"]["old.overdue"]["probes"], 256)

    def test_replay_rounds_refine_a_hidden_interval(self):
        doc = timer()
        doc["bindings"]["old.overdue"] = (
            "def overdue n:u32 -> bool effects pure body and ge n 1200 lt n 4300"
        )
        doc["bindings"]["new.due"] = (
            "def due n:u32 lower:u32 upper:u32 -> bool effects pure body and gt n lower le n upper"
        )
        result = change(doc)
        self.assertEqual(result["status"], "proved", result)
        stats = result["search"]["old.overdue"]
        self.assertEqual(stats["probe_queries"], 2)
        self.assertEqual(stats["differences"], 0)
        expected = ["n", "1199", "4299"]
        self.assertEqual(result["adapters"]["bridge.overdue"]["let"][0][2:], expected)
        # With no time to ask for a neighbor the original path must still refine
        # rejected proposals and independently find both bounds.
        with patch("axiom.neighbors.PROBE_MS", 0):
            fallback = change(doc)
        self.assertEqual(fallback["status"], "proved", fallback)
        stats = fallback["search"]["old.overdue"]
        self.assertEqual(stats["probe_unknown"], 1)
        self.assertGreater(stats["differences"], 0)
        self.assertEqual(fallback["adapters"]["bridge.overdue"]["let"][0][2:], expected)
