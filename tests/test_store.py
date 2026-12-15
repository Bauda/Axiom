import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.parse import parse
from axiom.store import Store, policy
from axiom.verify import z


def sample(name="fee"):
    return parse(f"def {name} n:u8 -> u8 effects pure post le result n body min n 12")


@unittest.skipIf(z is None, "solver optional")
class Snapshots(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "project.axdb"
        self.store = Store(self.path, create=True)
        self.addCleanup(self.store.close)
        self.initial = self.store.publish(
            self.store.head(), {"fees.fee": sample(), "limit": sample("limit")}, create=True
        )

    def test_roundtrip(self):
        db = self.store
        a = self.initial
        b = db.publish(a, {"fees.fee": sample().put("min n 9")})
        c = db.rename(b, "fees.fee", "plans.max_fee")
        self.assertEqual(db.read(b, "fees.fee").identity, db.read(c, "plans.max_fee").identity)
        self.assertNotEqual(c.root, b.root)
        self.assertEqual(db.read(a, "fees.fee"), sample())
        self.assertIsNone(db.key(c, "fees.fee"))
        d = db.restore(c, a.revision)
        self.assertEqual(d.root, a.root)
        self.assertNotEqual(d.tip, a.tip)
        with Store(self.path) as reopened:
            self.assertEqual(reopened.head(), d)
            self.assertEqual(reopened.read(d, "fees.fee"), sample())
            self.assertEqual(
                reopened.read(reopened.checkout(c.revision), "plans.max_fee").body,
                sample().put("min n 9").body,
            )
            self.assertEqual(reopened.history(2)[0]["target"], a.revision)
        info = db.audit(expected=d.tip)
        self.assertEqual(info["events"], 5)
        self.assertEqual(info["reproved"], 2)
        self.assertEqual(info["unreachable"], 0)
        with self.assertRaises(Fault):
            db.audit(expected=a.tip)
        with self.assertRaises(FileExistsError):
            Store(self.path, create=True)

    def test_rejection(self):
        db = self.store
        a = self.initial
        for bad in (
            sample().put("?"),
            sample().put("42"),
            sample().put("sub n 1"),
            parse("def fee n:u8 -> u8 effects pure body 42"),
            parse("def fee n:u8 -> u8 effects pure pre gt n 0 post le result n body 0"),
        ):
            with self.assertRaises(Fault):
                db.publish(a, {"limit": sample("limit").put("n"), "fees.fee": bad})
            self.assertEqual(db.head(), a)
        with self.assertRaises(Fault):
            db.publish(a, {"fees.fee": sample()}, create=True)
        with self.assertRaises(Fault):
            db.rename(a, "fees.fee", "limit")
        with self.assertRaises(Fault):
            db.publish(replace(a, root="forged"), {"fees.fee": sample().put("n")})
        self.assertEqual(db.audit()["unreachable"], 0)

    def test_disjoint_and_stale(self):
        db = self.store
        a = self.initial
        with Store(self.path) as second:
            b = second.publish(a, {"limit": sample("limit").put("n")})
            for opts in ({"reads": {"limit"}}, {"whole": True}):
                with self.assertRaises(Fault) as ctx:
                    db.publish(a, {"fees.fee": sample().put("n")}, **opts)
                self.assertEqual(ctx.exception.code, "conflict")
            c = db.publish(a, {"fees.fee": sample().put("n")})
            self.assertEqual(c.revision, b.revision + 1)
            self.assertEqual(db.read(c, "limit").body, sample("limit").put("n").body)
            self.assertEqual(db.read(c, "fees.fee").body, sample().put("n").body)
            with self.assertRaises(Fault):
                second.publish(b, {"fees.fee": sample().put("0")})
            again = db.restore(c, a.revision)
            self.assertEqual(again.root, a.root)
            with self.assertRaises(Fault):
                db.publish(a, {"fees.fee": sample().put("0")})
        self.assertEqual(db.audit()["unreachable"], 0)

    def test_concurrent_writers(self):
        # Z3 uses a shared native context. Isolate real competing verifiers in processes.
        script = """import sys
from axiom.store import Store
from axiom.core import Fault
with Store(sys.argv[1]) as s:
    a=s.checkout(1)
    try:
        s.publish(a,{"limit":s.read(a,"limit").put("min n "+sys.argv[2])})
        print("committed")
    except Fault as e: print(e.code)
"""

        def launch(i):
            return subprocess.check_output(
                [sys.executable, "-c", script, str(self.path), str(i)], text=True, timeout=60
            ).strip()

        with ThreadPoolExecutor(3) as pool:
            outcomes = sorted(pool.map(launch, range(1, 4)))
        self.assertEqual(outcomes, ["committed", "conflict", "conflict"])
        self.assertEqual(self.store.audit()["revision"], 2)

    def test_abort_after_head_update(self):
        script = """import os,sys
from axiom.store import Store
with Store(sys.argv[1]) as s:
    a=s.head()
    append=s.append
    def crash(*args,**kwargs):
        append(*args,**kwargs)
        os._exit(27)
    s.append=crash
    s.publish(a,{"limit":s.read(a,"limit").put("n")})
"""
        p = subprocess.run([sys.executable, "-c", script, str(self.path)], timeout=60)
        self.assertEqual(p.returncode, 27)
        with Store(self.path) as reopened:
            self.assertEqual(reopened.head(), self.initial)
            self.assertEqual(reopened.audit()["unreachable"], 0)

    def test_corruption(self):
        db = self.store
        a = self.initial
        key = db.key(a, "limit")
        db.db.execute("UPDATE blobs SET body=? WHERE key=?", ("{}", key))
        for action in (lambda: db.read(a, "limit"), lambda: db.audit(), lambda: db.restore(a, 1)):
            with self.assertRaises(Fault) as e:
                action()
            self.assertEqual(e.exception.code, "corrupt_store")
        self.assertEqual(db.head(), a)

    def test_changed_toolchain(self):
        db = self.store
        with patch("axiom.store.policy", return_value="next"):
            with self.assertRaises(Fault) as e:
                db.publish(self.initial, {"fees.fee": sample().put("n")})
            self.assertEqual(e.exception.code, "store_policy")
            s = db.restore(self.initial)
            self.assertEqual(s.policy, "next")
            self.assertEqual(s.buckets, self.initial.buckets)
            self.assertNotEqual(s.root, self.initial.root)
        self.assertNotEqual(s.policy, policy())
        self.assertEqual(db.audit()["unreachable"], 0)

    def test_dry_run(self):
        with self.store.transaction():
            self.store.put("projection", {"unused": True})
        info = self.store.audit(reprove=False)
        self.assertEqual(info["unreachable"], 1)
        self.assertEqual(info["deleted"], 0)

    def test_owner_cli(self):
        import json

        def cli(op, *args, expected=0):
            p = subprocess.run(
                [sys.executable, "-m", "axiom", "store", op, str(self.path), *args, "--json"],
                text=True,
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
            return json.loads(p.stdout)

        self.assertEqual(cli("head")["revision"], 1)
        before = cli("add", "1", "example.retry", "examples/retry.ax")
        self.assertEqual(before["revision"], 2)
        self.assertEqual(
            cli("show", "example.retry")["id"],
            parse(Path("examples/retry.ax").read_text()).identity,
        )
        self.assertEqual(cli("rename", "2", "example.retry", "retry")["revision"], 3)
        self.assertEqual(cli("rollback", "2", "1", expected=6)["code"], "conflict")
        self.assertEqual(cli("rollback", "3", "2")["snapshot"], before["snapshot"])
        self.assertEqual(cli("audit")["events"], 5)
        self.assertEqual(cli("gc-plan")["deleted"], 0)
        self.assertEqual(cli("show", "example.retry", "1", expected=2)["code"], "unknown_binding")
        self.assertEqual(cli("rename", "4", "limit", "bad/dir", expected=2)["code"], "bad_name")
