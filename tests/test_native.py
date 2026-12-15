import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_scalars import example

from axiom.core import Fault
from axiom.demo import MIDPOINT, RETRY, batch
from axiom.evaluate import run
from axiom.native import build, compile_object, llvm
from axiom.parse import parse
from axiom.verify import z


@unittest.skipUnless(llvm and z, "install native and verify extras")
class Native(unittest.TestCase):
    def test_driver_roundtrip(self):
        for name, src in (("midpoint", MIDPOINT), ("retry", RETRY)):
            d = example(name)
            self.assertEqual(parse(src).put(d.body.text(d.names)), d)
            obj = compile_object(d)
            self.assertTrue(obj.code.startswith(b"\x64\x86" if os.name == "nt" else b"\x7fELF"))
            self.assertIn("ax_eval", obj.assembly)
            self.assertIn("with.overflow", compile_object(d, policy="guarded").source_ir)
            self.assertTrue(obj.metadata["inputs"]["discharged"])

    def test_exhaustive(self):
        d = parse(example("midpoint").source().replace("u32", "u8"))
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "u8.exe"
            build(d, exe)
            cases = [(a, b) for a in range(256) for b in range(256)]
            answers = batch(exe, cases)
            for (a, b), ans in zip(cases, answers, strict=True):
                self.assertEqual(ans, str((a + b) // 2) if a <= b else "!3")
            malformed = [
                "",
                "-1 0",
                "256 1",
                "1 2 3",
                "1 2x",
                "0 0\x00 8",
                "+" + "1 2",
                "0 01",
                "0 -0",
                "1 2" + " " * 2049,
                "0 1",
            ]
            trial = subprocess.run(
                [str(exe), "--batch"],
                text=True,
                input="\n".join(malformed),
                check=True,
                capture_output=True,
            )
            self.assertEqual(trial.stdout.splitlines(), ["!2"] * (len(malformed) - 1) + ["0"])
            with self.assertRaises(Fault):
                build(d.put("div add lo hi 2"), exe)
            self.assertEqual(batch(exe, [(2, 2)]), ["2"])

    def test_signed_bool_and_casts(self):
        rng = random.Random(3017)
        lo = -(2**63)
        ds = [
            (
                "def q x:i64 y:i64 -> i64 effects pure body if or eq y 0 and eq y -1 eq x -9223372036854775808 0 div x y",
                [(lo, -1), (lo, 0), (lo, 1), (-7, 3), (7, -3)]
                + [(rng.randrange(lo, -lo), rng.randrange(-5, 5)) for _ in range(1000)],
            ),
            (
                "def b p:bool x:u32 -> bool effects pure body and p or eq x 0 eq div 4 x 1",
                [(False, 0), (True, 0), (True, 2), (True, 4), (False, 4)],
            ),
            (
                "def c x:u32 -> u8 effects pure body to_u8 min x 255",
                [(0,), (1,), (300,), (2**32 - 1,)],
            ),
            ("def k -> i64 effects pure body -9223372036854775808", [()]),
        ]
        for source, cases in ds:
            d = parse(source)
            with tempfile.TemporaryDirectory() as work:
                for opt in (0, 3):
                    exe = Path(work) / f"p{opt}.exe"
                    build(d, exe, opt)
                    self.assertEqual(batch(exe, cases), [str(run(d, c)).lower() for c in cases])

    def test_demo_cli(self):
        proc = subprocess.run(
            [sys.executable, "-m", "axiom", "demo", "midpoint", "--json"],
            text=True,
            capture_output=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["rejection"]["status"], "refuted")
        w = doc["rejection"]["witness"]
        self.assertGreater(w["lo"] + w["hi"], 2**32 - 1)
        self.assertLessEqual(w["lo"], w["hi"])
        self.assertEqual(doc["proof"]["status"], "proved")
        self.assertTrue(doc["artifact_preserved"])
        self.assertEqual(doc["cases"], 4145)
        for sample in doc["sample"]:
            lo, hi = sample["inputs"]
            self.assertEqual(sample["actual"], str((lo + hi) // 2) if lo <= hi else "!3")
