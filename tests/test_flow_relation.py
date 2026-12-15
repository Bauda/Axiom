import tempfile
import unittest
from pathlib import Path

from axiom.cli import dispatch
from axiom.core import Fault
from axiom.flow import parse_flow, read_toml, resolve
from axiom.flow_relation import Adapter, compare_flows
from axiom.flow_runtime import Machine
from axiom.journal import append, initialize, locked, replay
from axiom.migrate import migrate
from axiom.verify import z
from bench.evolution import evolve
from bench.verify_apps import source

OLD = """
flow = 1
name = "history"
schema = 1
input = "key:u32 amount:u32"
output = "old:u32 next_value:u32"
effects = ["read.stdin","write.stdout","read.journal","append.journal"]
requires = "amount < 100"
[[table]]
name = "cache"
rows = 2
key = "key"
fields = "stored:u32"
invariant = "stored < 100"
[[rule]]
name = "write"
when = "True"
set.stored = "amount"
emit = ["stored","new_stored"]
"""
NEW = """
flow = 1
name = "next_version"
schema = 2
input = "amount:u32 skip:bool key:u32"
output = "next_value:u32 skipped:bool old:u32"
effects = ["read.stdin","write.stdout","read.journal","append.journal"]
requires = ["amount < 100","amount // 7 <= 14"]
ensures = ["new_stored < 100","out_skipped == skip"]
[[table]]
name = "cache"
rows = 2
key = "key"
fields = "stored:u32"
invariant = ["stored < 100","stored == 0 or 100 // stored > 0"]
[[rule]]
name = "write"
when = "True"
set.stored = "stored if skip else amount"
emit = ["new_stored","skip","stored"]
"""


def adapt(value=False):
    return Adapter(parse_flow(OLD), parse_flow(NEW), (("skip", value),))


class Shape(unittest.TestCase):
    def test_remap(self):
        a = adapt()
        self.assertEqual(a.translate(b"1\t0\t45"), b"2\t45\t0\t0")
        self.assertEqual(a.project([13, True, 45]), (45, 13))
        self.assertEqual(parse_flow(a.new.source()), a.new)
        t = Adapter(parse_flow(source("totals")), evolve("totals"), (("paused", False),))
        self.assertEqual(t.translate("1\t1\t17\t🌊".encode()), "2\t1\t17\t0\t🌊".encode())

    def test_denials(self):
        a, b = adapt().old, adapt().new
        for fields in (
            (),
            (("skip", 0),),
            (("skip", False), ("x", True)),
            (("skip", True), ("skip", False)),
        ):
            with self.assertRaises(Fault):
                Adapter(a, b, fields)
        for before, after in [
            ("rows = 2", "rows = 3"),
            ("old:u32", "changed:u32"),
            ('"read.journal","append.journal"', '"append.journal","read.journal"'),
        ]:
            changed = parse_flow(OLD.replace(before, after))
            if before.startswith('"read'):
                self.assertEqual(a.identity, changed.identity)
            else:
                with self.assertRaisesRegex(Fault, "flow_schema"):
                    Adapter(a, changed)
        prev = parse_flow(source("utf8"))
        after = parse_flow(source("utf8").replace("tag:u32", "tag:u32 extra:u32", 1))
        with self.assertRaisesRegex(Fault, "frame"):
            Adapter(prev, after, (("extra", 1),))
        for clauses in ([], ["True"] * 17, ["True", 123], ["True", "amount"]):
            raw = read_toml(OLD)
            raw["ensures"] = clauses
            with self.assertRaises(Fault):
                resolve(raw)

    def test_new_features(self):
        totals = Machine(evolve("totals"))
        self.assertEqual(totals.reply(b"2\t1\t4\t1\ttext"), b"2\t0\t0\t0\t4\n")
        self.assertEqual(totals.reply(b"2\t1\t5\t0\tz"), b"0\t5\t1\t5\t1\n")
        kv = Machine(evolve("kv"))
        self.assertEqual(kv.reply(b"2\t1\t4\t1\t42\t0\t1\t70\t0"), b"0\t1\t0\t0\n")
        self.assertEqual(kv.reply(b"2\t0\t4\t0\t0\t0\t5\t0\t1"), b"0\t1\t0\t70\n")
        self.assertEqual(kv.reply(b"2\t0\t4\t0\t0\t0\t5\t0\t0"), b"0\t1\t42\t70\n")
        alerts = Machine(evolve("alerts"))
        self.assertEqual(alerts.reply(b"2\t0\t4\t1\t0\t5\t1\t0\t3\t0\t0"), b"0\t1\t0\t0\t0\n")
        self.assertEqual(alerts.reply(b"2\t2\t4\t1\t0\t0\t1\t0\t4\t50\t1"), b"0\t1\t0\t0\t1\n")
        self.assertEqual(alerts.reply(b"2\t2\t4\t1\t0\t0\t1\t0\t4\t50\t0"), b"0\t1\t1\t0\t0\n")


@unittest.skipIf(z is None, "solver optional")
class Relation(unittest.TestCase):
    def test_proof(self):
        self.assertEqual(compare_flows(adapt())["status"], "proved")
        mismatch = compare_flows(adapt(True))
        self.assertEqual(mismatch["code"], "behavior_change")
        self.assertTrue(mismatch["replayed"])
        self.assertNotEqual(mismatch["before"]["cells"], mismatch["after"]["cells"])
        self.assertNotEqual(compare_flows(adapt(), timeout_ms=0)["status"], "proved")
        plain = parse_flow(source("utf8"))
        self.assertEqual(compare_flows(Adapter(plain, plain))["status"], "proved")

    def test_nonvacuous(self):
        f = parse_flow(OLD)
        changed = parse_flow(
            OLD.replace('set.stored = "amount"', 'set.stored = "0 if key == 1 else amount"')
        )
        a = Adapter(f, changed)
        for guard in ("True", "False", "key >= 2", "amount < 100"):
            self.assertEqual(compare_flows(a, guard)["code"], "vacuous")
        self.assertEqual(compare_flows(a, "key == 1")["status"], "proved")
        self.assertEqual(compare_flows(a, "key == 0")["status"], "refuted")
        q = compare_flows(a, "1 // key == 1")
        self.assertEqual(q["code"], "zero_divisor")
        self.assertTrue(q["replayed"])
        with self.assertRaisesRegex(Fault, "unbound"):
            compare_flows(a, "stored == 1")

    def test_admission_selection_and_silent_future_change(self):
        f = parse_flow(OLD)
        for before, after in [
            ("amount < 100", "amount < 99"),
            ('key = "key"', 'key = "key % 2"'),
            ('key = "key"', 'key = "1 - key if key < 2 else key"'),
            ('"stored","new_stored"', '"new_stored","stored"'),
        ]:
            q = compare_flows(Adapter(f, parse_flow(OLD.replace(before, after))))
            self.assertEqual(q["code"], "behavior_change")
            self.assertTrue(q["replayed"])
        quiet = OLD.replace('emit = ["stored","new_stored"]', 'emit = ["stored","amount"]')
        mutant = quiet.replace('set.stored = "amount"', 'set.stored = "0"')
        q = compare_flows(Adapter(parse_flow(quiet), parse_flow(mutant)))
        self.assertEqual(q["code"], "behavior_change")
        self.assertEqual(q["before"]["outputs"], q["after"]["outputs"])
        self.assertNotEqual(q["before"]["cells"], q["after"]["cells"])

    def test_journal_upgrade_and_rejections(self):
        a = adapt()
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            first, second, legacy, new = [
                folder / name for name in ("before", "after", "log", "updated")
            ]
            first.write_text(OLD)
            second.write_text(NEW)
            initialize(a.old, legacy)
            with locked(legacy, writing=True) as f:
                tip, _ = replay(f, a.old, Machine(a.old).reply)
                tip = append(f, tip, b"1\t1\t20", b"0\t20\n")
                tip = append(f, tip, b"1\t1\t53", b"20\t53\n")
            raw = legacy.read_bytes()

            def call(op, *parts):
                return dispatch(["flow", op, str(first), str(second), *map(str, parts)])

            q = call("compare", "--default", "skip=false")
            self.assertEqual(q["status"], "proved")
            for part in (
                ["--default", "skip=false", "--except", "key==1"],
                ["--default", "skip=1"],
                ["--default", "skip=true"],
                ["--default", "skip=false", "--expect", "stale"],
                ["--default", "skip=false", "--default", "skip=true"],
            ):
                with self.assertRaises(Fault):
                    call("migrate", legacy, "-o", new, *part)
                self.assertFalse(new.exists())
            done = call(
                "migrate", legacy, "-o", new, "--default", "skip=false", "--expect", tip.stamp.hex()
            )
            self.assertEqual(done["proof"], q["key"])
            self.assertEqual(done["records"], 2)
            self.assertEqual(legacy.read_bytes(), raw)
            new_machine = Machine(a.new)
            with locked(new) as stream:
                replay(stream, a.new, new_machine.reply, done["tip"])
            self.assertEqual(new_machine.reply(b"2\t99\t1\t1"), b"53\t1\t53\n")
            with self.assertRaisesRegex(Fault, "output_exists"):
                migrate(a, legacy, new)
            legacy.write_bytes(raw[:-6])
            with self.assertRaisesRegex(Fault, "journal_partial"):
                migrate(a, legacy, folder / "bad")
            self.assertFalse((folder / "bad").exists())
