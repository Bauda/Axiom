import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.evaluate import run
from axiom.native import compile_object, llvm
from axiom.parse import parse
from axiom.relate import compare, optimize
from axiom.verify import z


@unittest.skipIf(z is None, "solver optional")
class Relate(unittest.TestCase):
    def test_scoped_delta(self):
        old = parse(
            "def allowed paid:bool all_areas:bool count:u32 -> bool effects pure body and not all_areas le count 10"
        )
        new = old.put("if all_areas paid le count 10")
        mutation = old.put("if all_areas paid le count 11")
        self.assertEqual(compare(old, new)["code"], "behavior_change")
        self.assertEqual(compare(old, new, "all_areas")["status"], "proved")
        err = compare(old, mutation, "all_areas")
        self.assertEqual(err["status"], "refuted")
        self.assertTrue(err["replayed"])
        self.assertEqual(err["witness"]["count"], 11)
        self.assertFalse(err["witness"]["all_areas"])
        self.assertEqual(compare(new, new, "true")["code"], "vacuous")
        self.assertEqual(compare(old, new, "eq div count 0 1")["code"], "unverified_operand")
        self.assertEqual(compare(old, new.put("?"))["code"], "unverified_operand")
        self.assertEqual(
            compare(old, parse(old.source().replace("pre true", "pre paid")))["code"],
            "interface_change",
        )

    def test_arbitrary_moduli(self):
        for m in (3, 17, 89, 127):
            d = parse(f"def f x:u8 y:u8 -> u8 effects pure body mod add mod x {m} mod y {m} {m}")
            lower, key = optimize(d)
            self.assertIsNotNone(key)
            self.assertNotEqual(lower.identity, d.identity)
            for x in range(256):
                for y in (0, 1, 73, 255):
                    self.assertEqual(run(lower, (x, y)), (x + y) % m)
            with patch("axiom.relate.compare", return_value={"status": "unknown"}):
                self.assertEqual(optimize(d), (d, None))
        # A rewrite cannot erase original overflow from an otherwise undefined function.
        bad = parse("def b x:u8 y:u8 -> u8 effects pure body mod add mod x 251 mod y 251 251")
        self.assertEqual(optimize(bad), (bad, None))

    @unittest.skipIf(llvm is None, "native optional")
    def test_ir(self):
        d = parse(Path("bench/distance.ax").read_text())
        for policy in ("guarded", "proved", "simplify"):
            m = compile_object(d, policy=policy)
            self.assertEqual("with.overflow" in m.source_ir, policy == "guarded")
            self.assertNotIn(" nsw ", m.source_ir)
            self.assertNotIn(" nuw ", m.source_ir)
            self.assertIn("ret i32 2", m.source_ir)
            with self.assertRaises(Fault):
                compile_object(d.put("sub x y"), policy=policy)
        d = parse(
            "def f x:u8 -> u8 effects pure pre lt add to_i64 x 1 257 body to_u8 min to_i64 x 255"
        )
        for policy in ("guarded", "proved", "simplify"):
            self.assertIn("llvm.sadd.with.overflow", compile_object(d, policy=policy).source_ir)
