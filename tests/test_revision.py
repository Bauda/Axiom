"""Check incremental relinking, recomputation and the owner-controlled output boundary."""

import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault, digest
from axiom.modular import Engine
from axiom.modules import execute, resolve
from axiom.revision import Editor
from axiom.session import MAX_LINE, encoded
from axiom.verify import z


def source(name="parcel"):
    return json.loads(Path(f"examples/{name}.axm").read_bytes())


@unittest.skipIf(z is None, "solver optional")
class LiveEditor(unittest.TestCase):
    def test_isolation_and_conflicts(self):
        doc = source()
        editor = Editor(doc, "rules.base")
        do = editor.request
        doc["bindings"].clear()
        editor.document()["bindings"].clear()
        first = do(dict(op="head"))
        self.assertEqual(first["fanout"], 1)
        self.assertFalse(first["can_save"])
        for request, code in [
            (dict(op="edit", base=True, body="0"), "conflict"),
            (dict(op="edit", base=0, body="0", name="shipping.total"), "request"),
            (dict(op="edit", base=0, body="cost"), "unbound"),
            (dict(op="edit", base=0, body="?"), "hole"),
            (dict(op="edit", base=0, body=False), "module_shape"),
            (dict(op="edit", base=0, body="true"), "type"),
            (dict(op="edit", base=0, body="201"), "postcondition"),
            (dict(op="edit", base=0, body="add units 1"), "overflow"),
            (dict(op="save", base=0), "permission"),
            (dict(op="restore", base=0, revision=-1), "request"),
            (dict(op="event", revision=True), "request"),
            (dict(op="head", base=0), "request"),
            (dict(op="edit", base=0, body="1", proof="yes"), "request"),
            ({"op": []}, "request"),
        ]:
            with self.subTest(req=request):
                self.assertEqual(do(request)["code"], code)
                self.assertEqual(do(dict(op="head")), first)
        self.assertEqual(
            do(dict(op="edit", base=0, body=" min  units 195 "))["status"], "unchanged"
        )
        result = do(dict(op="edit", base=0, body="min units 175"))
        self.assertEqual((result["checked"], result["reused"], result["relinked"]), (1, 2, 2))
        self.assertEqual(result["parent"], first["event"])
        self.assertEqual(execute(editor.module, (212,)), 195)
        self.assertEqual(do(dict(op="edit", base=0, body="0"))["code"], "conflict")
        final = do(dict(op="restore", base=1, revision=0))
        self.assertEqual(editor.document(), source())
        for key in ("snapshot", "proof", "linked"):
            self.assertEqual(final[key], first[key])
        self.assertEqual(editor.revision, 2)
        self.assertEqual(final["parent"], result["event"])
        rec = do(dict(op="event", revision=1))
        rec.pop("status")
        self.assertEqual(rec.pop("event"), digest("module-event", rec))

    def test_cycle_and_external_parents(self):
        doc = source("parity")
        doc["bindings"]["outer"] = {
            "signature": "def outer n:u8 -> bool effects pure",
            "let": [["value", "bits.even", "n"]],
            "body": "value",
        }
        doc["bindings"]["root"] = {
            "signature": "def root n:u8 -> bool effects pure",
            "let": [["value", "outer", "n"]],
            "body": "not value",
        }
        doc["bindings"]["unrelated"] = "def unrelated -> bool effects pure body true"
        doc["entry"] = "root"
        editor = Editor(doc, "bits.odd")
        original = editor.module
        doc["bindings"]["root"]["let"].clear()
        result = editor.request(dict(op="edit", base=0, body="gt n 0"))
        self.assertEqual(result["status"], "proved")
        self.assertEqual((result["relinked"], result["checked"]), (4, 1))
        clean = resolve(editor.document())
        self.assertEqual(editor.module, clean)
        self.assertEqual(Engine().verify(clean)["key"], result["proof"])
        for name, value in original.linked.items():
            self.assertEqual(clean.linked[name] == value, name == "unrelated")
        for n in range(256):
            self.assertEqual(execute(editor.module, (n,)), n % 2 == 1)
        self.assertEqual(
            editor.request(dict(op="edit", base=1, body="true"))["code"], "postcondition"
        )
        self.assertEqual(editor.module, clean)

    def test_compare_to_clean_after_edits(self):
        rng = random.Random(10331)
        editor = Editor(source(), "shipping.total")
        for amount in rng.sample(range(1, 40), 15):
            r = editor.request(dict(op="edit", base=editor.revision, body=f"add cost {amount}"))
            if amount <= 20:
                self.assertEqual(r["status"], "proved")
                self.assertEqual(r["relinked"], 1)
            else:
                self.assertIn(r["status"], ("unknown", "refuted"))
            rebuilt = resolve(editor.document())
            self.assertEqual(editor.module, rebuilt)
            self.assertEqual(
                editor.request(dict(op="head"))["proof"], Engine().verify(rebuilt)["key"]
            )

    def test_fail_closed(self):
        with self.assertRaisesRegex(Fault, "unverified"):
            Editor(source(), "rules.base", timeout_ms=0)
        with self.assertRaisesRegex(Fault, "unknown_binding"):
            Editor(source(), "missing")
        editor = Editor(source(), "rules.base")
        with patch("axiom.revision.MAX_CHANGES", 0):
            self.assertEqual(editor.request(dict(op="edit", base=0, body="0"))["code"], "limit")
        with patch("axiom.revision.MAX_MODULE_BYTES", 4):
            self.assertEqual(editor.request(dict(op="edit", base=0, body="0"))["code"], "limit")
        self.assertEqual(editor.document(), source())

    def test_fresh_save_and_interrupted_output(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "saved.axm"
            editor = Editor(source(), "rules.base", path)
            do = editor.request
            self.assertEqual(do(dict(op="edit", base=0, body="0"))["status"], "proved")
            save = dict(op="save", base=1)
            with patch("axiom.revision.os.fsync", side_effect=OSError):
                self.assertEqual(do(save)["code"], "io")
            self.assertFalse(list(Path(work).iterdir()))
            with patch(
                "axiom.revision.Engine.verify", return_value={"status": "proved", "key": "wrong"}
            ):
                self.assertEqual(do(save)["code"], "inconsistent")
            self.assertFalse(list(Path(work).iterdir()))
            self.assertEqual(do(dict(op="save", base=0))["code"], "conflict")
            self.assertEqual(do(save)["status"], "saved")
            self.assertEqual(do(save)["code"], "permission")
            self.assertEqual(resolve(json.loads(path.read_bytes())), editor.module)
            other = Editor(source(), "rules.base", path)
            self.assertEqual(other.request(dict(op="save", base=0))["code"], "io")
            self.assertEqual(resolve(json.loads(path.read_bytes())), editor.module)

    def test_real_cli(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "new.axm"
            payload = [
                "x" * (MAX_LINE + 2),
                '{"op":"head","op":"head"}',
                encoded(dict(op="head")),
                encoded(dict(op="edit", base=0, body="min units 174")),
                encoded(dict(op="save", base=1)),
            ]
            response = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "axiom",
                    "module",
                    "revise",
                    "examples/parcel.axm",
                    "rules.base",
                    "-o",
                    str(path),
                    "--json",
                ],
                check=True,
                capture_output=True,
                timeout=20,
                input="\n".join(payload).encode(),
            )
            rows = [json.loads(line) for line in response.stdout.splitlines()]
            self.assertEqual(
                [r["status"] for r in rows], ["error", "error", "ready", "proved", "saved"]
            )
            final = resolve(json.loads(path.read_bytes()))
            self.assertEqual(execute(final, (255,)), 194)
            self.assertEqual(final.snapshot, rows[-1]["snapshot"])
