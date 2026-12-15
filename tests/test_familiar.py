import json
import subprocess
import sys
import unittest

from test_scalars import example

from axiom.core import Fault
from axiom.evaluate import run
from axiom.familiar import contract, revise
from axiom.parse import parse
from axiom.verify import z


def target():
    return parse("def net credit:u32 debit:u32 -> u32 effects pure body ?")


class ReadFunction(unittest.TestCase):
    def test_denials(self):
        for text in (
            "if credit: return 0",
            "def net(x,y): return x",
            "def net(credit, debit, *others): return 1",
            "def net(credit: bool,debit): return 0",
            "@cached\ndef net(credit,debit): return 1",
            "def net(credit,debit=1):return 0",
            "assert True\nreturn 1",
            "return 1\nprint(credit)",
            "import time\nreturn 1",
            "raise RuntimeError",
            "previous=1\nreturn 1",
            "x=y=1\nreturn 1",
            "x=bad()\nreturn 1",
            "x=[credit]\nreturn 2",
            "x=3\nreturn x.real",
            "return __import__('os')",
            "return 1/credit",
            "return (lambda x:x)(credit)",
            "return debit or credit",
            "return True",
            "while True: pass",
            "return missing",
            "return credit\nreturn 0",
            "if True: return 1\nelse: return 0\nreturn 5",
            "for i in [1,2]: credit+=i\nreturn credit",
            "x=credit\n" + "x=x+x\n" * 24 + "return x",
            " " * 9000,
        ):
            with self.subTest(text=text[:60]), self.assertRaises(Fault):
                contract(target(), text)
        with self.assertRaises(Fault):
            contract(target(), "return previous", delta=True)


@unittest.skipIf(z is None, "solver optional")
class FunctionEdits(unittest.TestCase):
    def test_locals(self):
        for text in (
            """def net(credit: int, debit: int) -> int:
                difference = credit - debit
                if difference < 0:
                    return 0
                return difference""",
            "if credit > debit:\n    net = credit - debit\nelse:\n    net = 0\nreturn net",
            "return max(credit-debit,0)",
            "x=credit\nx=x-debit\nreturn max(0,x)",
            "max(0,credit-debit)",
        ):
            d, _ = revise(target(), text)
            self.assertEqual(d.interface, target().interface)
            for x in (0, 1, 16, 2**32 - 1):
                for y in (0, 1, 23, 2**32 - 1):
                    self.assertEqual(run(d, (x, y)), max(0, x - y))

    def test_eager_assignments(self):
        with self.assertRaises(Fault) as ctx:
            revise(target(), "unused=42//credit\nreturn 1")
        self.assertEqual(ctx.exception.info["detail"]["code"], "impossible_at")
        d, _ = revise(target(), "if credit > 0:\n    unused=42//credit\nreturn 1")
        self.assertEqual(run(d, (0, 0)), 1)
        with self.assertRaises(Fault):
            revise(target(), "if credit > 0:\n    tmp=3\nreturn tmp")

    def test_delta(self):
        d = target().put("min credit debit")
        for text in (
            "if credit > 10: return 0",
            "if credit > 10:\n    return 0\nreturn previous",
            "0 if credit > 10 else previous",
            "def net(credit:int,debit:int,previous:int)->int:\n    if credit>10: return 0",
        ):
            changed, proof = revise(d, text, delta=True)
            self.assertEqual(changed.interface, d.interface)
            self.assertEqual(proof["intent"]["inputs"]["preserve"], d.identity)
            self.assertEqual(run(changed, (10, 1)), 1)
            self.assertEqual(run(changed, (11, 1)), 0)
        changed, _ = revise(d, "if credit>10: return previous//2", delta=True)
        self.assertEqual(run(changed, (100, 35)), 17)
        with self.assertRaises(Fault):
            revise(d.put("div credit 0"), "return 1", delta=True)
        with self.assertRaises(Fault) as ctx:
            revise(example("midpoint"), "if lo>2: return 1", delta=True)
        self.assertEqual(ctx.exception.code, "contract_unproved")

    def test_cli_stdin(self):
        process = subprocess.run(
            [
                sys.executable,
                "-m",
                "axiom",
                "put",
                "examples/selection.ax",
                "--delta",
                "-",
                "--json",
            ],
            input="if all_areas: return paid",
            text=True,
            capture_output=True,
        )
        self.assertEqual(process.returncode, 0, process.stdout)
        d = parse(json.loads(process.stdout)["source"])
        self.assertTrue(run(d, (True, True, 0)))
        self.assertFalse(run(d, (True, False, 11)))
