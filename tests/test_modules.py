import copy
import json
import random
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.cli import dispatch
from axiom.core import Fault
from axiom.modular import Engine
from axiom.module_cli import impact, read
from axiom.module_native import build_module, compile_module
from axiom.modules import execute, resolve
from axiom.native import llvm
from axiom.verify import z


def source(name):
    return json.loads(Path(f"examples/{name}.axm").read_bytes())


def rename(doc, old, new):
    newdoc = json.loads(json.dumps(doc).replace(old, new))
    oldleaf, newleaf = old.split(".")[-1], new.split(".")[-1]
    return json.loads(json.dumps(newdoc).replace("def " + oldleaf + " ", "def " + newleaf + " "))


def simple(steps, body="value"):
    return {
        "format": 1,
        "entry": "outer",
        "bindings": {
            "outer": {"signature": "def outer x:u8 -> u8 effects pure", "let": steps, "body": body},
            "inner": "def inner a:u8 -> u8 effects pure pre gt a 0 body a",
        },
    }


class ModuleShapes(unittest.TestCase):
    def test_strict_call(self):
        m = resolve(simple([["value", "inner", "x"]], "1"))
        with self.assertRaisesRegex(Fault, "precondition"):
            execute(m, (0,))
        self.assertEqual(execute(m, (1,)), 1)
        self.assertEqual(dispatch(["module", "run", "examples/parcel.axm", "250"])["result"], 215)
        with self.assertRaisesRegex(Fault, "input"):
            execute(m, (False,))

    def test_denials(self):
        for steps, code in [
            ([["value", "outer", "x"]], "cycle"),
            ([["value", "unknown", "x"]], "unknown_binding"),
            ([["x", "inner", "x"]], "duplicate"),
            ([["value", "inner"]], "arity"),
            ([["value", "inner", "false"]], "type"),
            ([["value", "inner", "value"]], "unbound"),
            ([["value", "inner", "?"]], "hole"),
            ([["value", "inner", "1"], ["value", "inner", "2"]], "duplicate"),
            ([["value", "inner", "1"], ["next", "outer", "x"]], "cycle"),
            (["bad"], "module_shape"),
        ]:
            with self.subTest(steps=steps), self.assertRaisesRegex(Fault, code):
                resolve(simple(steps))
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "bad.axm"
            path.write_text('{"entry":"a","entry":"b"}')
            with self.assertRaisesRegex(Fault, "module_shape"):
                read(path)
        doc = source("parity")
        del doc["bindings"]["bits.even"]["tail"]
        with self.assertRaisesRegex(Fault, "cycle"):
            resolve(doc)
        doc = source("parity")
        for rule in doc["bindings"].values():
            rule["signature"] = rule["signature"].replace("u8", "u32")
        with self.assertRaisesRegex(Fault, "tail_signature"):
            resolve(doc)

    def test_cycles_and_expansion(self):
        doc = {
            "format": 1,
            "entry": "f0",
            "bindings": {"f0": "def f0 x:u8 -> u8 effects pure body x"},
        }
        for i in range(1, 21):
            last = f"f{i - 1}"
            doc["bindings"][f"f{i}"] = {
                "signature": f"def f{i} x:u8 -> u8 effects pure",
                "let": [["one", last, "x"], ["two", last, "one"]],
                "body": "two",
            }
        with self.assertRaisesRegex(Fault, "limit"):
            resolve(doc)

    def test_rename_and_permute(self):
        for filename, old, new in [
            ("parity", "bits.even", "m.left"),
            ("parcel", "rules.base", "tariff.floor"),
        ]:
            doc = source(filename)
            a = resolve(doc)
            newdoc = rename(doc, old, new)
            newdoc["bindings"] = dict(reversed(newdoc["bindings"].items()))
            b = resolve(newdoc)
            self.assertNotEqual(a.snapshot, b.snapshot)
            self.assertEqual(a.identity, b.identity)
            self.assertEqual(a.linked[old], b.linked[new])
            self.assertEqual(a.units[old].identity, b.units[new].identity)
        for i in range(256):
            self.assertEqual(execute(a, (i,)), execute(b, (i,)))


@unittest.skipIf(z is None, "solver optional")
class ModularProofs(unittest.TestCase):
    def test_contract_versus_implementation(self):
        doc = source("parcel")
        md = resolve(doc)
        doc["bindings"]["rules.base"] = doc["bindings"]["rules.base"].replace("195", "175")
        after = resolve(doc)
        delta = impact(md, after)
        self.assertEqual(delta["status"], "proved")
        self.assertEqual(delta["checked"], 1)
        self.assertEqual(delta["reused"], 2)
        self.assertEqual(delta["local"], ["rules.base"])
        self.assertEqual(delta["relink"], ["rules.base", "shipping.total"])
        self.assertEqual(execute(md, (210,)), 215)
        self.assertEqual(execute(after, (210,)), 195)
        doc["bindings"]["rules.base"] = doc["bindings"]["rules.base"].replace("200", "201")
        weakened = resolve(doc)
        res = impact(after, weakened)
        self.assertIn("shipping.total", res["local"])
        self.assertEqual(res["status"], "unknown")
        self.assertEqual(res["code"], "insufficient_contract")
        self.assertFalse(res["detail"]["replayed"])
        self.assertEqual(res["detail"]["obligation"], "precondition")
        self.assertEqual(res["detail"]["abstract_results"]["let/0"], 201)

    def test_no_stale_success(self):
        e = Engine()
        m = resolve(source("parcel"))
        first = e.verify(m)
        self.assertEqual(first["status"], "proved")
        self.assertEqual(e.verify(m)["checked"], 0)
        broken = source("parcel")
        broken["bindings"]["rules.base"] = broken["bindings"]["rules.base"].replace("195", "201")
        fail = e.verify(resolve(broken))
        self.assertEqual((fail["status"], fail["code"]), ("refuted", "postcondition"))
        self.assertTrue(fail["detail"]["replayed"])
        self.assertEqual(e.verify(m)["key"], first["key"])
        with patch("axiom.modular.module_policy", return_value="other"):
            self.assertEqual(e.verify(m)["reused"], 0)
        self.assertEqual(Engine(0).verify(m)["code"], "timeout")

    def test_invalid_call_witness(self):
        for expr, code in (
            ("x", "precondition"),
            ("add x 1", "overflow"),
            ("div 1 0", "zero_divisor"),
        ):
            m = resolve(simple([["value", "inner", expr]], "0"))
            p = Engine().verify(m)
            self.assertEqual((p["status"], p["code"]), ("refuted", code))
            self.assertTrue(p["detail"]["replayed"])
            with self.assertRaisesRegex(Fault, code):
                execute(m, (p["detail"]["witness"]["x"],))

    def test_tail_induction(self):
        doc = source("parity")
        m = resolve(doc)
        engine = Engine()
        result = engine.verify(m)
        self.assertEqual(result["status"], "proved")
        for i in range(256):
            self.assertEqual(execute(m, (i,)), i % 2 == 0)
            self.assertEqual(execute(m, (i,), "bits.odd"), i % 2 == 1)
        for value in ("n", "add n 1"):
            bad = copy.deepcopy(doc)
            bad["bindings"]["bits.odd"]["tail"][2] = value
            p = engine.verify(resolve(bad))
            self.assertEqual(
                (p["status"], p["code"]), ("refuted", "decrease" if value == "n" else "overflow")
            )
        bad = copy.deepcopy(doc)
        bad["bindings"]["bits.odd"]["body"] = "true"
        self.assertNotEqual(engine.verify(resolve(bad))["status"], "proved")
        self.assertEqual(engine.verify(m)["key"], result["key"])

    def test_random_edits_match_clean(self):
        rng = random.Random(3108)
        engine = Engine()
        doc = source("parcel")
        for _ in range(12):
            new = rng.randrange(145, 241)
            doc["bindings"]["rules.base"] = (
                f"def base units:u8 -> u8 effects pure post le result 200 body min units {new}"
            )
            m = resolve(doc)
            fast, clean = engine.verify(m), Engine().verify(m)
            self.assertEqual((fast["status"], fast.get("key")), (clean["status"], clean.get("key")))
            self.assertEqual(fast["status"] == "proved", new <= 200)
            if new <= 200:
                self.assertEqual(
                    [execute(m, (x,)) for x in range(256)], [min(x, new) + 20 for x in range(256)]
                )


@unittest.skipIf(z is None or llvm is None, "native optional")
class ModuleNative(unittest.TestCase):
    def test_reject_before_link(self):
        m = resolve(simple([["value", "inner", "x"]]))
        with self.assertRaisesRegex(Fault, "unverified"):
            compile_module(m)

    def test_abi(self):
        parity = source("parity")
        parity["bindings"]["check"] = {
            "signature": "def check n:u8 -> bool effects pure post result",
            "let": [["e", "bits.even", "n"], ["o", "bits.odd", "n"]],
            "body": "ne e o",
        }
        parity["entry"] = "check"
        signed = {
            "format": 1,
            "entry": "compare",
            "bindings": {
                "floor": "def floor -> i64 effects pure post eq result -9223372036854775808 body -9223372036854775808",
                "compare": {
                    "signature": "def compare n:i64 -> bool effects pure",
                    "let": [["lowest", "floor"]],
                    "body": "gt n lowest",
                },
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            for i, (doc, xs, oracle) in enumerate(
                (
                    (source("parcel"), range(256), lambda x: min(x, 195) + 20),
                    (source("parity"), range(256), lambda x: x % 2 == 0),
                    (parity, range(256), lambda x: True),
                    (signed, [-(2**63), -1, 0, 2**63 - 1], lambda x: x > -(2**63)),
                )
            ):
                m = resolve(doc)
                for opt in (0, 3):
                    path = Path(tmp) / f"module{i}_{opt}.exe"
                    data = build_module(m, path, opt)
                    self.assertEqual(data["object"]["inputs"]["linked"], m.identity)
                    p = subprocess.run(
                        [path, "--batch"],
                        input="".join(f"{n}\n" for n in xs),
                        capture_output=True,
                        check=True,
                        text=True,
                        timeout=10,
                    )
                    self.assertEqual(p.stdout.splitlines(), [str(oracle(n)).lower() for n in xs])
                    if i != 3:
                        self.assertEqual(
                            subprocess.run(
                                [path, "256"], capture_output=True, timeout=5
                            ).returncode,
                            2,
                        )
