import json
import subprocess
import sys
import unittest
from pathlib import Path

from axiom.card import start
from axiom.core import Fault
from axiom.evaluate import run
from axiom.parse import parse


def example(name):
    return parse(Path(f"examples/{name}.ax").read_text())


class Scalars(unittest.TestCase):
    def test_roundtrip(self):
        for body in [
            "0",
            "255",
            "x",
            "y",
            "?",
            "min x y",
            "max x y",
            "add x 1",
            "mul y x",
            "div x y",
            "sub x x",
            "if le x y x y",
            "mod x 2",
            "to_u8 to_i64 x",
        ]:
            d = parse(f"def f x:u8 y:u8 -> u8 effects pure body {body}")
            self.assertEqual(parse(d.source()), d)
            renamed = parse(
                f"def g p:u8 q:u8 -> u8 effects pure body {body.replace('x', 'p').replace('y', 'q')}"
                if "max" not in body
                else "def g p:u8 q:u8 -> u8 effects pure body max p q"
            )
            self.assertEqual(d.identity, renamed.identity)
        self.assertNotEqual(example("midpoint").identity, example("midpoint").put("hi").identity)

    def test_invalid(self):
        prefix = "def f x:u8 -> u8 effects pure "
        for body, code in [
            ("body 256", "literal_range"),
            ("body -1", "literal_range"),
            ("body x x", "extra_input"),
            ("body div x", "truncated"),
            ("body z", "unbound"),
            ("body if x x x", "type"),
            ("body int x", "proof_only"),
            ("body add x true", "type"),
            ("pre ? body 0", "hole_in_contract"),
            ("pre eq result x body x", "unbound"),
            ("body " + "max 0 " * 66 + "x", "limit"),
            ("body ? pre true", "extra_input"),
            ("body eq x x", "type"),
        ]:
            with self.subTest(body=body), self.assertRaises(Fault) as ctx:
                parse(prefix + body)
            self.assertEqual(ctx.exception.code, code)
        for text in [prefix.replace("pure", "write"), prefix.replace("x:u8", "x:u8 x:u8")]:
            with self.assertRaises(Fault):
                parse(text + "body 1")

    def test_checked(self):
        m = example("midpoint")
        self.assertEqual(run(m, (0, 2**32 - 1)), 2**31 - 1)
        for d, values, code in [
            (m, (1, 0), "precondition"),
            (m, (-1, 1), "input"),
            (m, (True, 1), "input"),
            (m.put("div add lo hi 2"), (2**31, 2**31), "overflow"),
            (m.put("add div lo 2 div hi 2"), (1, 1), "postcondition"),
            (m.put("if true hi ?"), (0, 0), "hole"),
            (m.put("div hi lo"), (0, 1), "zero_divisor"),
        ]:
            with self.assertRaises(Fault) as ctx:
                run(d, values)
            self.assertEqual(ctx.exception.code, code)
        self.assertEqual(run(m, (1, 2)), 1)

    def test_signed_and_lazy(self):
        d = parse("def f x:i64 y:i64 -> i64 effects pure body if eq y 0 0 div x y")
        self.assertEqual(run(d, (-9, 2)), -4)
        self.assertEqual(run(d, (9, -2)), -4)
        self.assertEqual(run(d, (1, 0)), 0)
        self.assertEqual(run(d.put("mod x y"), (-9, 2)), -1)
        for op in ("div", "mod"):
            with self.assertRaises(Fault):
                run(d.put(f"{op} x y"), (-(2**63), -1))
        self.assertFalse(run(parse("def f -> bool effects pure body and false eq div 1 0 0"), ()))

    def test_retry(self):
        for x in (0, 1, 7, 2**32 - 1):
            for cap in (0, 1, 20, 2**32 - 1):
                self.assertEqual(run(example("retry"), (x, cap)), min(x * 3, cap))

    def test_card_cli(self):
        doc = start()
        proc = subprocess.run(
            [sys.executable, "-m", "axiom", "run", "-", "42", "--json"],
            input=doc["example"],
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(json.loads(proc.stdout)["result"], doc["result"])
