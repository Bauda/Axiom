"""An example vector only proposes a tree. The entire graph must verify."""

import copy
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.compose import amended, compose
from axiom.core import Fault
from axiom.modular import Engine
from axiom.modules import execute, resolve
from axiom.verify import z
from bench.assembly_cases import CASES, TARGET

STRONG = (
    "def exact x:u8 -> u8 effects pure pre lt x 255 post eq int result add int x 1 body add x 1"
)
WEAK = "def broad x:u8 -> u8 effects pure pre lt x 255 post le result 255 body add x 1"
GAP = "def price x:u8 -> u8 effects pure pre lt x 255 post eq int result add int x 1 body ?"


def fixture(goal=GAP):
    return {
        "format": 1,
        "entry": "price",
        "bindings": {"price": goal, "a.broad": WEAK, "b.exact": STRONG},
    }


@unittest.skipIf(z is None, "solver required")
class Assembly(unittest.TestCase):
    def test_equal_output_is_not_equal_contract(self):
        doc = fixture()
        plain = compose(doc, "price", strategy="observed")
        self.assertEqual(plain["code"], "search_exhausted")
        result = compose(doc, "price", strategy="adaptive")
        self.assertEqual(result["status"], "proved")
        self.assertTrue(result["unique"])
        self.assertEqual(result["search"]["abstract"], 1)
        event = result["events"][0]
        self.assertTrue(event["refined"])
        self.assertNotEqual(event["actual"], event["permitted"])
        self.assertEqual(event["binding"], "a.broad")
        self.assertEqual(result["replacement"]["let"][0][1], "b.exact")
        program = resolve(amended(doc, "price", result["replacement"]))
        self.assertEqual([execute(program, (x,)) for x in range(255)], list(range(1, 256)))

    def test_internal_difference_survives_later_calls(self):
        doc = fixture(GAP.replace("lt x 255", "lt x 254").replace("int x 1", "int x 2"))
        r = compose(doc, "price", strategy="adaptive")
        self.assertEqual(r["status"], "proved")
        self.assertEqual([s[1] for s in r["replacement"]["let"]], ["b.exact"] * 2)
        self.assertEqual(r["events"][0]["at"], "let/0")

    def test_replay_precondition(self):
        restricted = STRONG.replace("exact", "broad").replace("lt x 255", "and lt x 255 ne x 137")
        doc = amended(fixture(), "a.broad", restricted)
        r = compose(doc, "price")
        self.assertEqual(r["status"], "proved")
        self.assertEqual(r["events"], [dict(kind="concrete", code="precondition", inputs=(137,))])

    def test_replay_postcondition_on_identity(self):
        src = "def price x:u8 -> u8 effects pure pre le x 12 post eq result min x 11 body ?"
        doc = {
            "format": 1,
            "entry": "price",
            "bindings": {
                "price": src,
                "clip": "def clip x:u8 -> u8 effects pure post eq result min x 11 body min x 11",
            },
        }
        r = compose(doc, "price")
        self.assertEqual(r["status"], "proved")
        self.assertEqual(r["events"], [dict(kind="concrete", code="postcondition", inputs=(12,))])
        self.assertEqual(r["replacement"]["let"][0][1], "clip")

    def test_ambiguity_impossibility_vacuity_and_unsafe_precondition(self):
        prefix = "def price x:u8 -> u8 effects pure "
        for req, code in [
            ("post ge result 4", "ambiguous"),
            ("post false", "search_exhausted"),
            ("pre false", "vacuous"),
            ("pre eq add x 1 4", "overflow"),
        ]:
            doc = fixture(prefix + req + " body ?")
            r = compose(doc, "price")
            self.assertEqual(r["code"], code)
            self.assertNotIn("replacement", r)
            if code == "ambiguous":
                a, b = r["alternatives"]
                self.assertTrue(a >= 4 and b >= 4 and a != b)

    def test_library_and_all_callers(self):
        unsafe = amended(fixture(), "a.broad", WEAK.replace("lt x 255", "true"))
        self.assertEqual(compose(unsafe, "price")["phase"], "library")
        doc = fixture()
        doc["bindings"]["caller"] = {
            "signature": "def caller x:u8 -> u8 effects pure",
            "let": [["n", "price", "x"]],
            "body": "n",
        }
        r = compose(doc, "price")
        self.assertEqual(r["search"]["filtered"], 2)
        self.assertEqual((r["phase"], r["binding"], r["code"]), ("full", "caller", "precondition"))
        self.assertNotIn("replacement", r)

    def test_disabled_no_placeholder_use_or_overwrite(self):
        with self.assertRaisesRegex(Fault, "usage"):
            compose(fixture(), "b.exact")
        with self.assertRaisesRegex(Fault, "hole"):
            compose(
                amended(fixture(), "b.exact", STRONG.replace("body add x 1", "body ?")), "price"
            )
        doc = fixture()
        del doc["bindings"]["b.exact"]
        self.assertEqual(compose(doc, "price")["status"], "unknown")
        orig = copy.deepcopy(doc)
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "out"
            with patch("axiom.compose.z", None):
                self.assertEqual(compose(doc, "price", out)["code"], "solver_missing")
            self.assertEqual(compose(doc, "price", out, timeout_ms=0)["code"], "timeout")
            self.assertFalse(out.exists())
            out.write_bytes(b"keep")
            with self.assertRaisesRegex(Fault, "output_exists"):
                compose(fixture(), "price", out)
            self.assertEqual(out.read_bytes(), b"keep")
        self.assertEqual(doc, orig)

    def test_freshness_and_nonempty_seed(self):
        src = "def price value0:u8 -> u8 effects pure pre eq value0 42 post eq result 43 body ?"
        doc = fixture(src)
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "answer"
            r = compose(doc, "price", out)
            new = json.loads(out.read_bytes())
        self.assertEqual(r["snapshot"], resolve(new).snapshot)
        self.assertEqual(new["bindings"]["price"]["let"][0][0], "value1")
        self.assertEqual(execute(resolve(new), (42,)), 43)
        self.assertEqual(new["bindings"]["b.exact"], STRONG)

    def test_identity_and_noarg(self):
        doc = {
            "format": 1,
            "entry": "price",
            "bindings": {"price": "def price x:u8 -> u8 effects pure post eq result x body ?"},
        }
        r = compose(doc, "price")
        self.assertEqual(r["replacement"]["body"], "x")
        self.assertEqual(r["replacement"]["let"], [])
        doc["bindings"] = {
            "price": "def price -> bool effects pure post result body ?",
            "enabled": "def enabled -> bool effects pure post result body true",
        }
        answer = compose(doc, "price")
        self.assertEqual(answer["replacement"]["let"][0][1:], ["enabled"])

    def test_time_bound_does_not_cache_partial_proofs(self):
        mod = resolve(amended(fixture(), "price", GAP.replace("body ?", "body add x 1")))
        verifier = Engine()
        self.assertEqual(verifier.verify(mod, deadline=time.monotonic() - 1)["code"], "timeout")
        proof = verifier.verify(mod)
        self.assertEqual(proof["checked"], 2)
        self.assertEqual(proof["status"], "proved")

    def test_fixed_computations_include_internal_and_branching_calls(self):
        for case in (CASES[0], CASES[4], CASES[-1]):
            draft = case.draft("plain")
            result = compose(draft, TARGET)
            self.assertEqual(result["status"], "proved")
            m = resolve(amended(draft, TARGET, result["replacement"]))
            self.assertEqual(m.entry, "app.quote")
            self.assertGreaterEqual(len(m.units[TARGET].steps), 2)
            for args, val in case.table():
                self.assertEqual(execute(m, args), val)
