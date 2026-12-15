import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.durable import manage, run
from axiom.flow import STDIO, parse_flow
from axiom.flow_cli import read
from axiom.flow_runtime import Machine
from axiom.journal import append, initialize, locked, packet, replay
from axiom.native import llvm
from axiom.verify import z

SIMPLE = """
flow = 1
name = "last"
schema = 1
effects = ["read.stdin","write.stdout","read.journal","append.journal"]
input = "key:u32 next_value:u32"
output = "previous:u32 current:u32"
[[table]]
name = "rows"
rows = 2
key = "key"
fields = "stored:u32"
[[rule]]
name = "update"
when = "True"
set.stored = "next_value"
emit = ["stored","new_stored"]
"""
KV = Path(__file__).resolve().parents[1] / "examples/flows/kv.axf"


class Journal(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.source = self.root / "last.axf"
        self.source.write_bytes(SIMPLE.encode())
        self.flow = read(self.source)
        self.path = self.root / "history.axl"
        self.first = initialize(self.flow, self.path)
        self.frame = b"1\t0\t45"
        self.answer = b"0\t45\n"

    def audit(self, expected=None):
        with locked(self.path) as cap:
            return replay(cap, self.flow, Machine(self.flow).reply, expected)[0]

    def submit(self, data, **kwargs):
        out = io.BytesIO()
        run(self.flow, self.path, {STDIO[0]: io.BytesIO(data), STDIO[1]: out}, **kwargs)
        return out.getvalue()

    def test_denials_and_expired_handle(self):
        other = parse_flow(SIMPLE.replace(',"read.journal","append.journal"', ""))
        with self.assertRaisesRegex(Fault, "effect"):
            initialize(other, self.root / "unused")
        self.assertFalse((self.root / "unused").exists())
        with self.assertRaisesRegex(Fault, "output_exists"):
            initialize(self.flow, self.path)
        tip = self.audit()
        with locked(self.path) as read_cap, self.assertRaisesRegex(Fault, "permission"):
            append(read_cap, tip, self.frame, self.answer)
        with locked(self.path, writing=True) as cap:
            self.assertFalse(os.get_inheritable(cap.fileno()))
        with self.assertRaisesRegex(Fault, "permission"):
            append(cap, tip, self.frame, self.answer)
        self.assertEqual(self.audit(), tip)

    def test_single_writer(self):
        with locked(self.path, writing=True):
            with self.assertRaisesRegex(Fault, "journal_lock"), locked(self.path, writing=True):
                pass
            with self.assertRaisesRegex(Fault, "journal_lock"), locked(self.path):
                pass
        self.assertEqual(self.audit().count, 0)
        alias = self.root / "alias"
        os.link(self.path, alias)
        with self.assertRaisesRegex(Fault, "permission"):
            self.audit()

    def test_every_prefix(self):
        prefix = self.path.read_bytes()
        tip = self.audit()
        data, advanced = packet(tip, self.frame, self.answer)
        for size in range(1, len(data)):
            with self.subTest(size=size):
                self.path.write_bytes(prefix + data[:size])
                with self.assertRaisesRegex(Fault, "journal_partial"):
                    self.audit()
                with locked(self.path) as stream:
                    saved, tail = replay(
                        stream, self.flow, Machine(self.flow).reply, allow_partial=True
                    )
                    self.assertEqual((saved, tail), (tip, size))
        self.path.write_bytes(prefix + data)
        self.assertEqual(self.audit(), advanced)
        with self.assertRaisesRegex(Fault, "conflict"):
            self.audit(tip.stamp.hex())
        self.path.write_bytes(prefix)
        with self.assertRaisesRegex(Fault, "conflict"):
            self.audit(advanced.stamp.hex())

    def test_corruption_and_replay(self):
        base = self.path.read_bytes()
        tip = self.audit()
        data, _ = packet(tip, self.frame, self.answer)
        for i in range(len(data)):
            bad = bytearray(data)
            bad[i] ^= 1
            self.path.write_bytes(base + bad)
            with self.subTest(i=i), self.assertRaisesRegex(Fault, "journal_corrupt"):
                self.audit()
        swapped, _ = packet(tip, self.frame, b"12\t45\n")
        self.path.write_bytes(base + swapped)
        with self.assertRaisesRegex(Fault, "journal_replay"):
            self.audit()
        self.path.write_bytes(base + data + data)
        with self.assertRaisesRegex(Fault, "journal_corrupt"):
            self.audit()
        self.path.write_bytes(base[:-1])
        with self.assertRaisesRegex(Fault, "journal_identity"):
            self.audit()

    @unittest.skipIf(z is None, "solver optional")
    def test_recover_new_file_only(self):
        self.assertEqual(self.submit(self.frame + b"\n"), self.answer)
        tip = self.audit()
        prefix = self.path.read_bytes()
        second, _ = packet(tip, b"1\t0\t31", b"45\t31\n")
        self.path.write_bytes(prefix + second[:-3])
        out = self.root / "recovered.axl"
        with self.assertRaisesRegex(Fault, "journal_partial"):
            self.submit(self.frame + b"\n")
        result = manage(self.flow, ["recover", self.path, "-o", out, "--expect", tip.stamp.hex()])
        self.assertEqual(result["records"], 1)
        self.assertEqual(result["tail_bytes"], len(second) - 3)
        self.assertEqual(out.read_bytes(), prefix)
        with self.assertRaisesRegex(Fault, "output_exists"):
            manage(self.flow, ["recover", self.path, "-o", out])
        with self.assertRaisesRegex(Fault, "conflict"):
            manage(self.flow, ["recover", self.path, "-o", out, "--expect", self.first["tip"]])
        self.assertEqual(self.path.read_bytes(), prefix + second[:-3])
        self.path = out
        self.assertEqual(self.submit(b"1\t0\t31\n"), b"45\t31\n")

    @unittest.skipIf(z is None, "solver optional")
    def test_full_and_unacknowledged(self):
        for limit in ("LIMIT_RECORDS", "LIMIT_BYTES"):
            with patch("axiom.journal." + limit, 0), self.assertRaisesRegex(Fault, "journal_full"):
                self.submit(self.frame + b"\n")
        self.assertEqual(self.audit().count, 0)
        target = io.BytesIO()
        with (
            patch("axiom.journal.os.fsync", side_effect=OSError("lost drive")),
            self.assertRaises(OSError),
        ):
            run(self.flow, self.path, {STDIO[0]: io.BytesIO(self.frame + b"\n"), STDIO[1]: target})
        self.assertEqual(target.getvalue(), b"")
        self.assertEqual(self.audit().count, 1)

    @unittest.skipIf(z is None, "solver optional")
    def test_process_crash_after_sync_before_reply(self):
        child = """import io,os,sys
from axiom.durable import run
from axiom.flow_cli import read
from axiom.flow import STDIO
class Sink(io.BytesIO):
    def write(self,data):
        os._exit(37)
run(read(sys.argv[1]),sys.argv[2],{STDIO[0]:sys.stdin.buffer,STDIO[1]:Sink()})
"""
        r = subprocess.run(
            [sys.executable, "-c", child, self.source, self.path],
            input=self.frame + b"\n",
            capture_output=True,
            timeout=20,
        )
        self.assertEqual((r.returncode, r.stdout), (37, b""), r.stderr)
        self.assertEqual(self.audit().count, 1)
        self.assertEqual(self.submit(b"1\t0\t31\n"), b"45\t31\n")

    @unittest.skipIf(z is None, "solver optional")
    def test_cli_and_chain(self):
        def command(*args, data=b""):
            return subprocess.run(
                [sys.executable, "-m", "axiom", "flow", *args],
                input=data,
                capture_output=True,
                timeout=30,
            )

        data = b"bad\n1\t2\t4\n" + self.frame + b"\ntruncated"
        r = command(
            "run",
            self.source,
            "--stdio",
            "--journal",
            self.path,
            "--expect",
            self.first["tip"],
            data=data,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, b"!frame\n!bounds\n" + self.answer + b"!frame\n")
        a = command("journal", self.source, "audit", self.path)
        self.assertEqual(json.loads(a.stdout)["records"], 1)
        denied = command(
            "run",
            self.source,
            "--stdio",
            "--journal",
            self.path,
            "--expect",
            self.first["tip"],
            data=data,
        )
        self.assertEqual(denied.stdout, b"")
        self.assertEqual(json.loads(denied.stderr)["code"], "conflict")
        self.assertEqual(denied.returncode, 6)
        self.source.write_text(SIMPLE.replace("schema = 1", "schema = 2"))
        self.assertEqual(
            json.loads(command("journal", self.source, "audit", self.path).stdout)["code"],
            "journal_identity",
        )

    @unittest.skipIf(z is None or llvm is None, "solver and native extras")
    def test_native_interchange(self):
        self.path = self.root / "kv.axl"
        self.flow = read(KV)
        initialize(self.flow, self.path)
        self.assertEqual(self.submit(b"1\t1\t10\t1\t42\t0\t1\t7\n"), b"0\t1\t0\n")
        data = b"1\t0\t10\t0\t0\t0\t2\t0\n1\t0\t10\t0\t0\t0\t7\t0\n"
        self.assertEqual(self.submit(data, native=True), b"0\t1\t42\n1\t1\t0\n")
        self.assertEqual(self.submit(data.splitlines()[0] + b"\n"), b"6\t1\t0\n")
        self.assertEqual(self.audit().count, 4)
