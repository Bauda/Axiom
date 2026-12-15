import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from axiom.cli import dispatch
from axiom.core import Fault
from axiom.flow import parse_flow
from axiom.flow_cli import read
from axiom.flow_runtime import Machine
from axiom.native import llvm
from axiom.reference import lookup
from axiom.verify import z


@unittest.skipIf(z is None, "solver optional")
class FlowCLI(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.path = self.root / "base.axf"
        self.path.write_bytes(lookup("get", query="language.flow")["flow"].encode())

    def do(self, command, *args):
        return dispatch(["flow", command, str(self.path), *map(str, args)])

    def test_roundtrip(self):
        f = read(self.path)
        self.assertEqual(self.do("check")["id"], f.identity)
        self.assertEqual(self.do("verify")["status"], "proved")
        self.assertEqual(parse_flow(self.do("fmt")["source"]), f)
        self.assertEqual(self.do("sample")["output"], "8\n")
        with self.assertRaisesRegex(Fault, "usage"):
            self.do("run")
        r = subprocess.run(
            [sys.executable, "-m", "axiom", "flow", "run", str(self.path), "--stdio"],
            input=b"1\t0\t10\n1\t0\t1\n",
            capture_output=True,
            check=True,
            timeout=10,
        )
        self.assertEqual(r.stdout, b"10\n10\n")
        r = subprocess.run(
            [sys.executable, "-m", "axiom", "flow", "check", "-", "--json"],
            input=f.source().encode(),
            capture_output=True,
            check=True,
            timeout=10,
        )
        self.assertEqual(json.loads(r.stdout)["id"], f.identity)

    def test_edit(self):
        original = self.path.read_bytes()
        new = self.root / "capped.axf"
        formula = "max(high,min(value,5))"
        for slot, value, code in [
            ("set.high", "0", "unverified"),
            ("set.high", "value", "unverified"),
            ("emit.peak", "high", "unverified"),
            ("set.key", "value", "permission"),
            ("when", "False", "permission"),
            ("effects", "write.disk", "permission"),
            ("set.high", "new_high", "unbound"),
        ]:
            with self.subTest(slot=slot), self.assertRaisesRegex(Fault, code):
                self.do("edit", "keep", slot, value, "-o", new)
            self.assertFalse(new.exists())
        dry = self.do("edit", "keep", "set.high", formula)
        self.assertFalse(new.exists())
        result = self.do("edit", "keep", "set.high", formula, "-o", new)
        self.assertEqual(read(new).identity, result["after"])
        self.assertEqual(read(new).interface, read(self.path).interface)
        self.assertEqual(read(new), parse_flow(dry["source"]))
        self.assertEqual(Machine(read(new)).reply(b"1\t0\t8"), b"5\n")
        self.assertEqual(result["before"], read(self.path).identity)
        self.assertEqual(dry["proof"], result["proof"])
        with self.assertRaisesRegex(Fault, "output_exists"):
            self.do("edit", "keep", "set.high", "max(high,value)", "-o", new)
        self.assertEqual(read(new).identity, result["after"])
        self.assertEqual(self.path.read_bytes(), original)

    def test_no_new_writes(self):
        text = self.path.read_text().replace(
            "[[rule]]", '[[rule]]\nname="first"\nwhen="key == 1"\nemit=["high"]\n[[rule]]'
        )
        self.path.write_text(text)
        with self.assertRaisesRegex(Fault, "permission"):
            self.do("edit", "first", "set.high", "max(value,high)")
        self.assertEqual(self.do("edit", "first", "when", "key == 2")["status"], "proved")
        with self.assertRaisesRegex(Fault, "unverified"):
            self.do("edit", "first", "when", "key == 32")

    @unittest.skipIf(llvm is None, "native extra")
    def test_build(self):
        binary = self.root / "recent.exe"
        meta = self.do("build", "-o", binary)
        self.assertEqual(self.do("inspect", "ir")["object"]["id"], meta["object"]["id"])
        r = subprocess.run(
            [binary, "--stdio"],
            input=b"1\t0\t9\n1\t0\t1\n",
            capture_output=True,
            check=True,
            timeout=10,
        )
        self.assertEqual(r.stdout, b"9\n9\n")
