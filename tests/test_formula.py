import json
import tempfile
import unittest
from pathlib import Path

from axiom.cli import dispatch
from axiom.core import Fault
from axiom.modular import Engine
from axiom.modules import execute, resolve
from axiom.revision import Editor
from axiom.verify import z


@unittest.skipUnless(z, "verification extra")
class Formulas(unittest.TestCase):
    def setUp(self):
        self.path = "examples/points.axm"
        self.doc = json.loads(Path(self.path).read_bytes())
        self.name = "screen.total"
        self.card = dispatch(["docs", "get", "recipe.formula"])
        self.req = self.card["protocol"]
        self.args = ["module", "edit", self.path, self.name, self.req["text"]]

    def test_return_value_keeps_calls_and_checks_all_users(self):
        before = resolve(self.doc)
        editor = Editor(self.doc, self.name)
        first = editor.request(self.req)
        self.assertEqual(
            (first["revision"], first["action"], first["status"]), (1, "formula", "proved")
        )
        self.assertEqual(first["body"], "if ge count 10 add base extra base")
        self.assertEqual(editor.module.units[self.name].steps, before.units[self.name].steps)
        self.assertEqual(editor.request(self.req)["code"], "conflict")
        for x in range(256):
            old = execute(before, (x,))
            self.assertEqual(execute(editor.module, (x,)), old if x >= 10 else 3 * x)
        self.assertEqual(
            editor.request(dict(op="restore", base=1, revision=0))["snapshot"], before.snapshot
        )
        self.assertEqual(editor.document(), self.doc)

    def test_do_not_silently_change_authority_or_safety(self):
        editor = Editor(self.doc, self.name)
        do = editor.request
        initial = do(dict(op="head"))
        for text in (
            False,
            "count + 1",
            "extra + 200",
            "base + missing",
            "count >= 5",
            "screen.total(count)",
            "base = 2",
            "body base",
            "?",
            "bonus(count)",
            "extra * extra",
        ):
            with self.subTest(text=text):
                self.assertNotIn(do({**self.req, "text": text})["status"], ("proved", "unchanged"))
                self.assertEqual(do(dict(op="head")), initial)
        self.assertEqual(do({**self.req, "body": "base"})["code"], "request")
        self.assertEqual(do({**self.req, "text": "base+extra"})["status"], "unchanged")
        answer = do({**self.req, "text": "extra + base"})
        self.assertEqual(answer["revision"], 1)

    def test_saving_the_installed_recipe(self):
        preview = dispatch(self.args)
        self.assertEqual(preview["status"], "proved")
        self.assertNotIn("saved", preview)
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "reward.axm"
            args = [*self.args, "-o", str(output)]
            self.assertEqual(dispatch([*args[:4], "base + count", *args[5:]])["status"], "refuted")
            self.assertFalse(output.exists())
            result = dispatch(args)
            self.assertTrue(result["saved"])
            saved = output.read_bytes()
            m = resolve(json.loads(saved))
            self.assertEqual(result["snapshot"], preview["snapshot"])
            self.assertEqual(result["before"], resolve(self.doc).snapshot)
            self.assertEqual(result["bytes"], len(saved))
            self.assertEqual(Engine().verify(m)["key"], result["proof"])
            self.assertEqual([execute(m, (x,)) for x in (8, 10)], self.card["expected"])
            with self.assertRaisesRegex(Fault, "output_exists"):
                dispatch(args)
            self.assertEqual(output.read_bytes(), saved)
            for bad in ([*self.args, "-o"], [*self.args, "--pre", "false"], [*args, "--accept"]):
                with self.assertRaises(Fault):
                    dispatch(bad)

    def test_unchanged_scalar_spelling_and_live_prefix_interoperation(self):
        self.doc["bindings"]["loyalty.bonus"] += "\n"
        edit = Editor(self.doc, "loyalty.bonus")
        again = edit.request(dict(op="formula", base=0, text="count // 4"))
        self.assertEqual(again["status"], "unchanged")
        self.assertEqual(edit.document(), self.doc)
        new = edit.request(dict(op="formula", base=0, text="count // 5"))
        self.assertEqual(new["relinked"], 2)
        old = edit.request(dict(op="edit", base=1, body="div count 4"))
        self.assertEqual(old["status"], "proved")

    def test_tail_formula_keeps_transfers(self):
        d = json.loads(Path("examples/parity.axm").read_bytes())
        ed = Editor(d, "bits.odd")
        u = ed.module.units["bits.odd"]
        r = ed.request(dict(op="formula", base=0, text="n > 0"))
        self.assertEqual(r["status"], "proved", r)
        v = ed.module.units["bits.odd"]
        self.assertEqual(u.guard, v.guard)
        self.assertEqual(u.tail, v.tail)
