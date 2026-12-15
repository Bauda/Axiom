"""Independent expected sequences, malformed inputs and scoped proof failures."""

import json
import random
import struct
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from axiom.batch import EFFECTS, FORMATS, maximum, parse_batch
from axiom.batch_cli import change, command, read
from axiom.batch_runtime import decode, encode, execute
from axiom.batch_verify import verify_batch
from axiom.core import Fault
from axiom.verify import z

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "batches"
SOURCE = """
batch = 1
name = "bounded"
input = "u16le"
output = "u8"
limit = 16
effects = ["write.stdout", "alloc.temp", "read.stdin"]
ensures = "x <= 251"
sample = [0,5,7,8]
[[stage]]
name = "low"
where = "x <= 250"
[[stage]]
name = "increment"
map = "x + 1"
[[stage]]
name = "peak_value"
initial = 0
scan = "max(x, acc)"
invariant = "acc <= 251"
"""


class Batches(unittest.TestCase):
    def test_examples(self):
        for name, result in {
            "readings": [0, 1, 1, 4, 5000],
            "order": [0, 0, 29, 30, 4294967295],
            "peak": [4294967295],
            "routes": [1, 4097, 4098, 2, 5, 6],
            "transcode": [16909060, 24, 0, 4294967295],
            "highs": [60000, 780, 300, 200],
        }.items():
            batch = read(EXAMPLES / (name + ".axb"))
            self.assertEqual(parse_batch(batch.source()), batch)
            self.assertEqual(
                execute(batch, encode(batch.input, batch.sample)), encode(batch.output, result)
            )
            empty = execute(batch, b"")
            self.assertEqual(empty, bytes(4) if name == "peak" else b"")

    def test_formats(self):
        rng = random.Random(10931)
        for fmt, width in FORMATS.items():
            batch = read(EXAMPLES / "transcode.axb")
            batch = parse_batch(replace(batch, input=fmt, sample=(1,)).source())
            end = "big" if fmt.endswith("be") else "little"
            values = [0, maximum(fmt), *(rng.randrange(maximum(fmt) + 1) for _ in range(1024))]
            raw = b"".join(x.to_bytes(width, end) for x in values)
            self.assertEqual(encode(fmt, values), raw)
            self.assertEqual(decode(batch, raw), values)
            with self.assertRaisesRegex(Fault, "overflow"):
                encode(fmt, [maximum(fmt) + 1])

    def test_identity(self):
        original = parse_batch(SOURCE)
        renamed = parse_batch(
            SOURCE.replace("increment", "raise_one").replace("bounded", "selection")
        )
        self.assertEqual(original.identity, renamed.identity)
        self.assertEqual(original.identity, parse_batch(original.source()).identity)
        self.assertEqual(original.summary()["effects"], EFFECTS)
        changed = parse_batch(SOURCE.replace("x + 1", "x"))
        self.assertNotEqual(original.identity, changed.identity)
        self.assertEqual(original.interface, changed.interface)
        self.assertNotEqual(original.interface, parse_batch(SOURCE.replace("251", "252")).interface)

    def test_input_rejection(self):
        batch = parse_batch(SOURCE)
        with self.assertRaisesRegex(Fault, "input"):
            execute(batch, b"\x00")
        with self.assertRaisesRegex(Fault, "limit"):
            execute(batch, bytes(34))
        self.assertEqual(execute(batch, b"\xff" * 32), b"")
        self.assertEqual(execute(batch, bytes(32)), b"\x01" * 16)
        with self.assertRaisesRegex(Fault, "batch_group"):
            execute(
                parse_batch(SOURCE + '\n[[stage]]\nname="route"\ngroup="x"\ngroups=1'), bytes(2)
            )

    def test_reject_ill_typed(self):
        for a, b in (
            ("alloc.temp", "create.file"),
            ("alloc.temp", "read.stdin"),
            ("batch = 1", "batch = true"),
            ("limit = 16", "limit = 1048577"),
            ("u16le", "i16le"),
            ("u16le", "u24"),
            ("x <= 250", "x"),
            ("x <= 250", "acc == 0"),
            ("x + 1", "x == 0"),
            ("x + 1", "unknown"),
            ("x + 1", "@?"),
            ("[0,5,7,8]", "[-1]"),
            ("increment", "low"),
            ('map = "x + 1"', 'sort = "up"'),
            ('map = "x + 1"', "unique = 1"),
            ('map = "x + 1"', "take = 0"),
            ('map = "x + 1"', 'group = "x"\ngroups = 65537'),
            ('map = "x + 1"', 'map = "x"\nsort = "asc"'),
            ('map = "x + 1"', 'reduce = "x"\ninitial = 0\ninvariant = "True"'),
            ("initial = 0", "initial = true"),
            ("scan =", "system ="),
        ):
            with self.subTest(a=a, b=b), self.assertRaises(Fault):
                parse_batch(SOURCE.replace(a, b))

    def test_unavailable_solver(self):
        with patch("axiom.batch_verify.z", None):
            result = verify_batch(parse_batch(SOURCE))
            self.assertEqual((result["status"], result["code"]), ("unsupported", "solver_missing"))


@unittest.skipUnless(z, "requires verify")
class BatchVerification(unittest.TestCase):
    def test_refinements(self):
        batch = parse_batch(SOURCE)
        result = verify_batch(batch)
        self.assertEqual(result["status"], "proved")
        self.assertEqual(result["sample"]["output_hex"], "01060809")
        self.assertEqual(verify_batch(batch, 0)["status"], "unknown")
        for original, wrong, code in (
            ("x <= 250", "x <= 251", "invariant"),
            ("x + 1", "20 // x", "zero_divisor"),
            ("x + 1", "x - 1", "overflow"),
            ("x + 1", "x << x", "shift_range"),
            ("initial = 0", "initial = 252", "invariant"),
            ("acc <= 251", "acc <= 600", "overflow"),
            ("x <= 251", "x != 20", "postcondition"),
            ("x <= 250", "False", "vacuous"),
            ("x <= 250", "x == 10", "vacuous"),
        ):
            with self.subTest(wrong=wrong):
                result = verify_batch(parse_batch(SOURCE.replace(original, wrong)))
                self.assertEqual(result["status"], "refuted", result)
                self.assertEqual(result["code"], code)
                if code != "vacuous":
                    self.assertTrue(result["replayed"])
                    self.assertEqual(result["reachable"], "unknown")

    def test_examples_are_not_universal(self):
        # A survivor witnesses the filter. It cannot grant an unchecked edit.
        src = SOURCE.replace("x + 1", "x if x != 245 else 1 // (x - 245)")
        batch = parse_batch(src)
        self.assertEqual(execute(batch, encode(batch.input, batch.sample)), bytes([0, 5, 7, 8]))
        result = verify_batch(batch)
        self.assertEqual(result["code"], "zero_divisor")
        self.assertEqual(result["witness"], (245,))
        self.assertIn("sample", [item.get("basis") for item in result["obligations"]])
        wrong = parse_batch(SOURCE.replace("x <= 251", "x > 10"))
        self.assertEqual(verify_batch(wrong)["reachable"], "sample")
        # A filter may lose every example when a terminal reduce emits its initial value.
        empty = parse_batch(SOURCE.replace("scan =", "reduce =").replace("x <= 250", "x == 10"))
        proof = verify_batch(empty)
        self.assertEqual(proof["status"], "proved")
        self.assertIn("solver", [item.get("basis") for item in proof["obligations"]])

    def test_bound_is_output_specific(self):
        # The xor result fits u32. It need not fit a narrower wire format.
        src = SOURCE.split("[[stage]]")[0].replace('ensures = "x <= 251"', 'ensures = "True"')
        src += '[[stage]]\nname = "xor_prefix"\ninitial = 0\nscan = "x ^ acc"\ninvariant = "True"'
        proof = verify_batch(parse_batch(src))
        self.assertEqual(proof["code"], "overflow")
        self.assertGreater(proof["witness"][0], 255)
        src = src.replace('output = "u8"', 'output = "u32le"')
        self.assertEqual(verify_batch(parse_batch(src))["status"], "proved")
        stronger = parse_batch(src.replace('ensures = "True"', 'ensures = "x != 4294967295"'))
        self.assertEqual(verify_batch(stronger)["code"], "postcondition")

    def test_group_bounds(self):
        batch = read(EXAMPLES / "routes.axb")
        self.assertEqual(verify_batch(batch)["status"], "proved")
        bad = parse_batch(batch.source().replace("groups = 4096", "groups = 4095"))
        self.assertEqual(verify_batch(bad)["code"], "batch_group")

    def test_empty_reduce_is_in_domain(self):
        src = SOURCE.replace("scan =", "reduce =").replace(
            'ensures = "x <= 251"', 'ensures = "x > 0"'
        )
        batch = parse_batch(src)
        result = verify_batch(batch)
        self.assertEqual(result["witness"], (0,))
        self.assertEqual(result["code"], "postcondition")
        with self.assertRaisesRegex(Fault, "postcondition"):
            execute(batch, b"")
        src = src.replace("initial = 0", "initial = 1").replace(
            "acc <= 251", "acc >= 1 and acc <= 251"
        )
        valid = parse_batch(src)
        self.assertEqual(verify_batch(valid)["status"], "proved")
        self.assertEqual(execute(valid, b""), b"\x01")

    def test_edit(self):
        batch = parse_batch(SOURCE)
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "new.axb"
            with self.assertRaisesRegex(Fault, "unverified"):
                change(batch, "increment", "x + 2", output)
            self.assertFalse(output.exists())
            orig = Path(work) / "before.axb"
            orig.write_text(SOURCE, encoding="utf-8")
            self.assertEqual(command(["check", str(orig)])["status"], "typed")
            self.assertEqual(command(["fmt", str(orig)])["source"], batch.source())
            self.assertEqual(command(["sample", str(orig)])["output_hex"], "01060809")
            record = command(["edit", str(orig), "increment", "x", "-o", str(output)])
            self.assertEqual(record["before"], batch.identity)
            self.assertEqual(record["after"], read(output).identity)
            self.assertEqual(record["interface"], read(output).interface)
            self.assertEqual(record["sample"]["output_hex"], "00050708")
            with self.assertRaisesRegex(Fault, "output_exists"):
                change(batch, "increment", "x", output)
            with self.assertRaisesRegex(Fault, "unbound"):
                change(batch, "missing", "x")
            with self.assertRaisesRegex(Fault, "permission"):
                change(read(EXAMPLES / "order.axb"), "ordered", "False")
            self.assertEqual(orig.read_text(), SOURCE)

    def test_cli_stdio(self):
        path = str(EXAMPLES / "readings.axb")
        args = [sys.executable, "-m", "axiom", "batch", "run", path, "--stdio"]
        good = subprocess.run(
            args,
            input=struct.pack(">HHH", 12, 666, 65535),
            capture_output=True,
            timeout=15,
            check=True,
        )
        self.assertEqual((good.stdout, good.stderr), (struct.pack("<HH", 1, 67), b""))
        bad = subprocess.run(args, input=b"\x00", capture_output=True, timeout=15)
        self.assertEqual(
            (bad.returncode, bad.stdout, json.loads(bad.stderr)["code"]), (2, b"", "input")
        )
        with self.assertRaisesRegex(Fault, "usage"):
            command(["run", path])
