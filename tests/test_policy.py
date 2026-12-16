import itertools
import json
import tempfile
import unittest
from pathlib import Path

from axiom.cli import dispatch
from axiom.core import Fault
from axiom.flow import expression, parse_flow
from axiom.flow_runtime import Machine, encode
from axiom.flow_verify import verify_flow
from axiom.guard_region import Region
from axiom.policy import Trace, change_guard, consistent, opportunities, possible
from axiom.policy_examples import locate, read_examples, suggestions
from axiom.policy_menu import stamp
from axiom.reference import catalog
from axiom.verify import Budget, z
from bench.verify_apps import source

POLICY = """
flow = 1
name = "cart"
schema = 1
effects = ["read.stdin", "write.stdout"]
input = "key:u32 account:u8 price:u8"
output = "code:u8 value:u8"
requires = "account <= 2 and price <= 2"
[[table]]
name = "carts"
rows = 2
key = "key"
fields = "stored:u8"
[[rule]]
name = "read"
when = "account == 0"
emit = ["1", "stored"]
[[rule]]
name = "save"
when = "account == 1"
set.stored = "price"
emit = ["0", "0"]
[[rule]]
name = "ignore"
when = "True"
emit = ["0", "0"]
"""


def patch(f, i, s):
    return change_guard(f, i, expression(s, f.scope, "bool", "when"))


class TestScreen(unittest.TestCase):
    def test_silent_prefix(self):
        f = parse_flow(POLICY)
        a = b"1\t0\t2\t1"
        b = b"1\t0\t0\t0"
        examples = [[(a, b"0\t0\n"), (b, b"1\t1\n")]]
        self.assertFalse(consistent(f, examples))
        self.assertEqual(list(opportunities(f, examples)), [1])
        self.assertTrue(consistent(patch(f, 1, "account != 0"), examples))
        self.assertEqual(opportunities(f, [[(a, b"0\t0\n")]]), {})
        self.assertEqual(opportunities(f, [[(a, b"2\t0\n")]]), {})

    def test_preserve_every_solution_of_small_search(self):
        # Exhaustive two-frame histories at one key. The oracle uses the full
        # row arrays, not the sparse state or forced decisions used to screen.
        f = parse_flow(POLICY)
        events = [f"1\t0\t{i}\t{v}".encode() for i in range(3) for v in range(3)]
        changes = [
            (i, patch(f, i, term))
            for i in range(2)
            for term in [
                "account == 2",
                "account != 0",
                "account > 1",
                "price == 0",
                "price <= stored",
                "stored != 2",
                "account == price",
                "False",
                "True",
            ]
        ]
        checked = 0
        for seq in itertools.product(events, repeat=2):
            old = Machine(f)
            initial = [old.apply(frame) for frame in seq]
            for i, candidate in changes:
                machine = Machine(candidate)
                expected = [machine.apply(frame) for frame in seq]
                if expected == initial:
                    continue
                examples = [list(zip(seq, expected, strict=True))]
                where = opportunities(f, examples)
                self.assertIn(i, where)
                self.assertTrue(possible(candidate.rules[i].guard, where[i]))
                self.assertTrue(consistent(candidate, examples))
                checked += 1
        self.assertEqual(checked, 651)

    def test_state_cross_check(self):
        for app in ("kv", "alerts", "totals"):
            f = parse_flow(source(app))
            m, t = Machine(f), Trace(f)
            from bench.applications import cases

            for data, want in cases(app, 52):
                if want.startswith(b"!"):
                    continue
                frame = data[:-1]
                observation = t.step(frame)
                self.assertEqual(m.apply(frame), encode(observation.outputs))
                self.assertEqual(want, encode(observation.outputs))
            for full, sparse, empty in zip(m.snapshot(), t.rows, t.empty, strict=True):
                for i, row in enumerate(full):
                    self.assertEqual(row, sparse.get(i, empty))


def cart(request="Also save for account 2"):
    return json.dumps(
        {
            "request": request,
            "histories": [[[[0, 2, 1], [0, 0]], [[0, 0, 0], [1, 1]]]],
        }
    ).encode()


class ExampleFormat(unittest.TestCase):
    def test_denials(self):
        old = parse_flow(POLICY)
        a = json.loads(cart())
        for data in (
            b"[]",
            b"{",
            b'{"a":1,"a":2}',
            cart(""),
            cart("x" * 4097),
            json.dumps(dict(a, histories=[[]])).encode(),
            json.dumps(dict(a, histories=a["histories"] * 17)).encode(),
            json.dumps(dict(a, histories=[a["histories"][0] * 32] * 2)).encode(),
            cart().replace(b"0, 2, 1", b"0, 2, true"),
            cart().replace(b"0, 2, 1", b"0, 2"),
            cart().replace(b"0, 2, 1", b"0, 2, 256"),
            cart().replace(b"1, 1", b"1, -1"),
        ):
            with self.assertRaises(Fault):
                read_examples(old, data)
        totals = parse_flow(source("totals"))
        for label in ("no\ttabs", "\ud800", 0, "x" * 97):
            data = dict(a, histories=[[[[1, 2, label], [0, 2, 1, 2, 1]]]])
            with self.assertRaises(Fault):
                read_examples(totals, json.dumps(data).encode())


@unittest.skipIf(z is None, "solver optional")
class TestRegions(unittest.TestCase):
    def test_guard_safety_and_suffix(self):
        f = parse_flow(
            POLICY.replace('when = "account == 1"', 'when = "price != 0"').replace(
                'set.stored = "price"', 'set.stored = "4 // price"'
            )
        )
        self.assertEqual(verify_flow(f)["status"], "proved")
        for i in [0, 1]:
            screen = Region(f, i, Budget(10000))
            for term in [
                "account == 1",
                "price >= 1",
                "False",
                "True",
                "4 // price > 0",
                "price == 0 or 4 // price > 0",
                "price != 0 and 4 // price > 0",
                "account == 1 and price != 0",
                "stored + 1 == 2",
                "stored != 255 and stored + 1 == 2",
            ]:
                candidate = patch(f, i, term)
                result = screen.screen(candidate)
                expected = verify_flow(candidate)
                self.assertEqual(
                    result == "screened",
                    expected["status"] == "proved",
                    (i, term, result, expected),
                )
            with self.assertRaisesRegex(Fault, "inconsistent"):
                screen.screen(patch(f, 1 - i, "True"))

    def test_guard_can_expose_invalid_later_expression(self):
        f = parse_flow(
            POLICY.replace('when = "account == 0"', 'when = "price == 0"').replace(
                'when = "account == 1"', 'when = "1 // price > 0"'
            )
        )
        self.assertEqual(verify_flow(f)["status"], "proved")
        region = Region(f, 0, Budget(10000))
        self.assertEqual(region.screen(patch(f, 0, "account == 0")), "unsafe")
        self.assertEqual(region.screen(patch(f, 0, "price <= 1")), "vacuous")

    def test_silent_explanation_and_ordinary_proof_parity(self):
        f = parse_flow(POLICY.replace("account <= 2", "account <= 3"))
        slow, fast = [
            suggestions(f, cart(), screen=flag, variant="current") for flag in (False, True)
        ]
        self.assertEqual([x["id"] for x in slow["choices"]], [x["id"] for x in fast["choices"]])
        self.assertTrue(all(x["status"] == "screened" and not x["proof"] for x in fast["choices"]))
        self.assertTrue(all(x["proof"] for x in slow["choices"]))
        self.assertEqual(fast["contrasts"], slow["contrasts"])
        self.assertEqual(fast["search"]["locations"], ["save"])
        self.assertEqual(fast["probes"]["unseparated_pairs"], 0)
        self.assertEqual(len(fast["choices"]), 4)
        self.assertEqual(len(fast["contrasts"]), 2)
        for probe in fast["contrasts"]:
            self.assertEqual(probe["step"], 1)
            self.assertIn("new_stored", probe["original"])
            ids = {i: v["values"] for v in probe["groups"] for i in v["choices"]}
            for item in fast["choices"]:
                new = patch(f, 1, item["when"])
                trace = Trace(new)
                step = trace.step(f"1\t0\t{probe['change']['account']}\t1".encode())
                self.assertEqual(ids[item["index"]]["new_stored"], step.after[0])
        with self.assertRaisesRegex(Fault, "input"):
            suggestions(f, cart().replace(b"0, 2, 1", b"9, 2, 1"))
        with self.assertRaisesRegex(Fault, "unverified"):
            suggestions(f, cart(), timeout_ms=0)


@unittest.skipIf(z is None, "solver optional")
class MenuTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.old, self.data, self.menu, self.out = [
            root / name for name in ("app.axf", "cases.json", "choices.json", "new.axf")
        ]
        recipe = catalog()[1]["recipe.policy"]
        self.old.write_text(recipe["flow"], encoding="utf-8")
        self.data.write_bytes(json.dumps(recipe["example_data"]).encode())
        self.base = parse_flow(self.old.read_text())
        self.before = self.old.read_bytes()
        self.report = dispatch(
            ["flow", "suggest", str(self.old), str(self.data), "-o", str(self.menu)]
        )
        self.assertEqual(self.report, json.loads(self.menu.read_bytes()))

    def pick(self, index):
        return dispatch(
            [
                "flow",
                "pick",
                str(self.old),
                str(self.data),
                str(self.menu),
                str(index),
                "-o",
                str(self.out),
            ]
        )

    def test_locate_silent_write(self):
        report = dispatch(["flow", "locate", str(self.old), str(self.data)])
        self.assertEqual(report["status"], "located")
        self.assertEqual(report["locations"], ["save"])
        self.assertEqual(report["source"], self.base.identity)
        self.assertGreater(report["solver_calls"], 0)
        self.assertEqual(
            report["mismatches"],
            [
                {"history": 1, "step": 2, "rule": "read", "actual": [1, 0]},
            ],
        )
        self.assertEqual(self.old.read_bytes(), self.before)
        self.assertFalse(self.out.exists())

    def test_matched_and_unexplained_histories(self):
        examples = json.loads(cart())
        examples["histories"][0][1][1] = [1, 0]
        passing = locate(self.base, json.dumps(examples).encode())
        self.assertEqual(passing["status"], "matched")
        self.assertEqual(passing["mismatches"], [])
        self.assertEqual(passing["locations"], [])
        examples["histories"].extend([[[[0, 0, 0], [5, 1]]], [[[1, 1, 1], [3, 0]]]])
        result = locate(self.base, json.dumps(examples).encode())
        self.assertEqual(result["status"], "unlocated")
        self.assertEqual(result["locations"], [])
        self.assertEqual([x["history"] for x in result["mismatches"]], [2, 3])
        with self.assertRaisesRegex(Fault, "input"):
            locate(self.base, cart().replace(b"0, 2, 1", b"2, 2, 1"))
        with self.assertRaisesRegex(Fault, "unverified"):
            locate(self.base, cart(), timeout_ms=0)

    def test_local_menu_binding(self):
        self.assertEqual(self.report["strategy"], "paths")
        args = ["flow", "suggest", str(self.old), str(self.data), "--local"]
        local = dispatch(args)
        self.assertEqual(local["strategy"], "local")
        self.assertEqual(len(local["choices"]), 4)
        other = self.menu.with_name("local.json")
        copy = dispatch([*args, "-o", str(other)])
        self.assertEqual(copy["choices"], local["choices"])
        self.menu = other
        raw = other.read_bytes()
        for strategy in ("paths", "different", True):
            modified = copy.copy()
            del modified["menu"]
            modified["strategy"] = strategy
            modified["menu"] = stamp(self.base, self.data.read_bytes(), modified)
            other.write_bytes(json.dumps(modified).encode())
            with self.assertRaisesRegex(Fault, "flow_menu"):
                self.pick(3)
            self.assertFalse(self.out.exists())
        other.write_bytes(raw)
        self.assertEqual(self.pick(3)["status"], "saved")
        self.assertEqual(
            dispatch(["flow", "compare", str(self.old), str(self.out), "--except", "account == 2"])[
                "status"
            ],
            "proved",
        )

    def test_default_contrasts(self):
        raw = json.loads(self.data.read_bytes())
        self.assertEqual(len(self.report["choices"]), 6)
        self.assertTrue(self.report["contrasts"])
        labels = ("key", "account", "price")
        for probe in self.report["contrasts"]:
            groups = {i: g["values"] for g in probe["groups"] for i in g["choices"]}
            for item in self.report["choices"]:
                new = patch(self.base, 1, item["when"])
                trace = Trace(new)
                history = raw["histories"][probe["history"] - 1]
                for i, (values, _) in enumerate(history[: probe["step"]], 1):
                    values = list(values)
                    if i == probe["step"]:
                        for name, x in probe["change"].items():
                            values[labels.index(name)] = x
                    step = trace.step(("1\t" + "\t".join(map(str, values))).encode())
                observed = dict(
                    new_stored=step.after[0], out_code=step.outputs[0], out_value=step.outputs[1]
                )
                for name, x in groups[item["index"]].items():
                    self.assertEqual(observed[name], x)

    def test_agent_recipe(self):
        receipt = self.pick(1)
        f = parse_flow(self.out.read_text())
        self.assertEqual(receipt["after"], f.identity)
        self.assertEqual(receipt["slot"], "when")
        self.assertEqual(receipt["examples_checked"], 2)
        self.assertEqual(self.before, self.old.read_bytes())
        q = dispatch(["flow", "compare", str(self.old), str(self.out), "--except", "account == 2"])
        self.assertEqual(q["status"], "proved")
        for a, want in [(1, 1), (2, 1), (3, 0)]:
            machine = Machine(f)
            self.assertEqual(machine.apply(f"1\t0\t{a}\t1".encode()), b"0\t0\n")
            self.assertEqual(machine.apply(b"1\t0\t0\t0"), f"1\t{want}\n".encode())
        with self.assertRaisesRegex(Fault, "output_exists"):
            self.pick(2)
        self.assertEqual(parse_flow(self.out.read_text()), f)

    def test_stale_data(self):
        for k in ["0", "-1", "01", "7", "8", "3.0", "", True]:
            with self.assertRaisesRegex(Fault, "flow_menu"):
                self.pick(k)
        self.data.write_bytes(self.data.read_bytes() + b"\n")
        with self.assertRaisesRegex(Fault, "flow_menu"):
            self.pick(3)
        self.data.write_bytes(self.data.read_bytes()[:-1])
        self.old.write_bytes(self.before.replace(b"save", b"store"))
        with self.assertRaisesRegex(Fault, "flow_menu"):
            self.pick(3)
        self.assertFalse(self.out.exists())

    def test_tampering(self):
        from axiom.flow import names
        from axiom.guard_edits import pretty

        for raw in [
            b"{}",
            b"[]",
            b"nan",
            b"{}",
            b'{"menu":null,"menu":null}',
            b"\xff",
            self.menu.read_bytes()[:-2],
        ]:
            self.menu.write_bytes(raw)
            with self.assertRaisesRegex(Fault, "flow_menu"):
                self.pick(3)
        report = self.report.copy()
        del report["menu"]
        item = report["choices"][0]
        for term, code in [
            ("account == 1 and price == 1", "flow_menu"),
            ("1 // account == 0", "flow_menu"),
            ("price == 1 or 1 // price > 0", "unverified"),
            ("True", "unverified"),
        ]:
            f = patch(self.base, 1, term)
            guard = f.rules[1].guard
            label = names(f.scope)
            item.update(when="@" + guard.text(label), id=f.identity, display=pretty(guard, label))
            self.menu.write_bytes(
                json.dumps(
                    dict(report, menu=stamp(self.base, self.data.read_bytes(), report))
                ).encode()
            )
            with self.subTest(term=term), self.assertRaisesRegex(Fault, code):
                self.pick(1)
            self.assertFalse(self.out.exists())
