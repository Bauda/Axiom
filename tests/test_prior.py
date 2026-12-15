"""Substituting inputs must not sidestep either contract or argument checks."""

import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from axiom.core import Fault
from axiom.evaluate import run
from axiom.familiar import contract, revise
from axiom.native import build, llvm
from axiom.parse import parse
from axiom.reference import lookup
from axiom.session import Session
from axiom.store import Store
from axiom.verify import z


def source():
    return parse(
        "def weight raw:u8 extra:u8 active:bool -> u8 effects pure pre le extra 5 body if active add min raw 240 extra raw"
    )


class PriorSyntax(unittest.TestCase):
    def test_denials(self):
        for text in (
            "return prior(raw)",
            "return prior(value=0)",
            "return prior(raw=0,raw=1)",
            "return prior(**{})",
            "return prior(raw=0)+1",
            "return prior(raw=extra,active=2)",
            "return prior(raw=active)",
            "return prior(raw=prior())",
            "prior = raw\nreturn prior",
            "return prior(raw=z)",
            "return prior(raw=(lambda:1)())",
        ):
            with self.subTest(text=text), self.assertRaises(Fault):
                contract(source(), text, delta=True)
        with self.assertRaisesRegex(Fault, "prior_call"):
            contract(source(), "return prior(raw=0)")
        with self.assertRaisesRegex(Fault, "prior_call"):
            contract(
                parse("def f prior:u8 -> u8 effects pure body prior"), "return prior()", delta=True
            )


@unittest.skipIf(z is None, "solver optional")
class PriorProofs(unittest.TestCase):
    def test_simultaneous_and_scope(self):
        d = parse("def f x:u8 y:u8 active:bool -> u8 effects pure body if active x y")
        cases = [
            ("return prior(x=y,y=x)", lambda x, y, a: y if a else x),
            ("return prior(active=not active)", lambda x, y, a: y if a else x),
            (
                "return prior(active=x<y) if active else previous",
                lambda x, y, a: min(x, y) if a else y,
            ),
            ("x=0\nreturn prior(y=x)", lambda x, y, a: x if a else 0),
            ("return prior(x=previous,y=x)", lambda x, y, a: x),
            ("if active: return prior(x=0)", lambda x, y, a: 0 if a else y),
            ("return prior()", lambda x, y, a: x if a else y),
        ]
        for text, want in cases:
            with self.subTest(text=text):
                after, _ = revise(d, text, delta=True)
                self.assertEqual(after.interface, d.interface)
                for args in itertools.product([0, 5, 255], [0, 9, 255], [False, True]):
                    self.assertEqual(run(after, args), want(*args))

    def test_preconditions_bounds_and_unused(self):
        d = source()
        for change in (
            "return prior(extra=6)",
            "return prior(raw=raw+1)",
            "if not active: return prior(extra=1//raw)",
            "return prior(extra=-1)",
        ):
            with self.subTest(change=change), self.assertRaisesRegex(Fault, "intent_unproved"):
                revise(d, change, delta=True)
        unused = parse("def f x:u32 y:u8 -> u32 effects pure body x")
        with self.assertRaisesRegex(Fault, "intent_unproved"):
            revise(unused, "return prior(y=256)", delta=True)
        after, _ = revise(d, "if extra<5: return prior(extra=extra+1)", delta=True)
        self.assertEqual(run(after, (220, 4, True)), 225)
        self.assertEqual(run(after, (220, 5, True)), 225)
        self.assertEqual(run(after, (220, 3, False)), 220)
        with self.assertRaisesRegex(Fault, "precondition"):
            run(after, (0, 9, False))

    def test_new_result_respects_original_contract(self):
        exact = parse("def f n:u8 -> u8 effects pure post eq result n body n")
        with self.assertRaisesRegex(Fault, "contract_unproved"):
            revise(exact, "return prior(n=0)", delta=True)
        invalid = parse("def f n:u8 -> u8 effects pure body div 1 n")
        with self.assertRaisesRegex(Fault, "intent_unproved"):
            revise(invalid, "return prior(n=1)", delta=True)

    def test_installed_recipe_and_real_session(self):
        recipe = lookup("get", query="recipe.prior")
        base = parse(recipe["source"])
        result = subprocess.run(
            [sys.executable, "-m", "axiom", "put", "-", "--delta", recipe["change"], "--json"],
            input=base.source(),
            text=True,
            capture_output=True,
            timeout=10,
            check=True,
        )
        proposed = parse(json.loads(result.stdout)["source"])
        self.assertEqual(run(proposed, tuple(recipe["args"])), recipe["after"])
        with tempfile.TemporaryDirectory() as work, Store(Path(work) / "test", create=True) as db:
            db.publish(db.head(), {"fare": base}, create=True)
            do = Session(db, edit=["fare"]).request
            ref = do(dict(op="begin"))["bindings"][0]["ref"]
            edit = do(dict(op="patch", mode="delta", ref=ref, text=recipe["change"]))
            self.assertEqual(edit["status"], "proved")
            self.assertEqual(do(dict(op="verify", ref=edit["ref"]))["status"], "proved")
            self.assertEqual(do(dict(op="commit"))["status"], "committed")
            self.assertEqual(db.read(db.head(), "fare"), proposed)

    @unittest.skipIf(llvm is None, "requires LLVM")
    def test_standalone(self):
        d, _ = revise(
            source(), "return prior(active=True,extra=3) if not active else previous", delta=True
        )
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "test.exe"
            build(d, path)
            values = list(itertools.product(range(256), range(6), (False, True)))
            result = subprocess.run(
                [path, "--batch"],
                text=True,
                input="".join(f"{x} {n} {str(a).lower()}\n" for x, n, a in values),
                capture_output=True,
                timeout=15,
                check=True,
            )
            self.assertEqual(
                list(map(int, result.stdout.splitlines())),
                [min(x, 240) + (n if a else 3) for x, n, a in values],
            )
