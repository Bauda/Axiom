import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from test_scalars import example

from axiom.core import Fault
from axiom.evaluate import run
from axiom.parse import parse
from axiom.verify import verify, z


class MissingSolver(unittest.TestCase):
    def test_missing(self):
        with patch("axiom.verify.z", None):
            self.assertEqual(verify(example("midpoint"))["code"], "solver_missing")


@unittest.skipIf(z is None, "install verify extra for solver tests")
class Proofs(unittest.TestCase):
    def test_full_domain(self):
        m = example("midpoint")
        for d in [m, example("retry")]:
            proof = verify(d)
            self.assertEqual(proof["status"], "proved", proof)
            self.assertTrue(all(g["status"] == "proved" for g in proof["obligations"]))
        for expr, code in [
            ("div add lo hi 2", "overflow"),
            ("add div lo 2 div hi 2", "postcondition"),
        ]:
            d = m.put(expr)
            failure = verify(d)
            self.assertEqual(failure["status"], "refuted", failure)
            self.assertTrue(failure["replayed"])
            with self.assertRaises(Fault) as ctx:
                run(d, tuple(failure["witness"][n] for n in d.names))
            self.assertEqual(ctx.exception.code, code)
            self.assertNotEqual(proof["key"], failure["key"])
        self.assertEqual(verify(m.put("?"))["code"], "hole")
        self.assertEqual(verify(m, 0)["code"], "timeout")

    def test_signed_and_spec_rounding(self):
        signature = "def f n:i64 -> i64 effects pure "
        for suffix, expected in [
            ("body div n -1", "overflow"),
            ("body mod n -1", "overflow"),
            ("pre eq n -3 post eq int result div int n 2 body div n 2", "postcondition"),
            ("pre eq n -3 post eq int result div int n 2 body -2", "proved"),
            ("pre eq n 3 post eq int result div int n -2 body -2", "proved"),
            ("post eq result 1 body if eq n 0 1 div n n", "proved"),
            ("pre false body div n 0", "vacuous"),
            ("pre lt div n 0 3 body 1", "zero_divisor"),
            ("post lt div result 0 3 body 1", "zero_divisor"),
            ("body to_i64 to_u8 n", "overflow"),
            ("pre and ge n 0 lt n 256 body to_i64 to_u8 n", "proved"),
        ]:
            with self.subTest(suffix=suffix):
                r = verify(parse(signature + suffix))
                self.assertEqual(r.get("code", r["status"]), expected, r)

    def test_short_circuit(self):
        for body in [
            "or eq x 0 eq div x x 1",
            "and ne x 0 eq mod x x 0",
            "if true true eq div x 0 0",
        ]:
            d = parse("def f x:u8 -> bool effects pure body " + body)
            self.assertEqual(verify(d)["status"], "proved")

    def test_do_not_trust_disagreement(self):
        d = example("midpoint").put("div hi 0")
        with patch("axiom.verify.run", return_value=0):
            self.assertEqual(verify(d)["status"], "inconsistent")

    def test_cli(self):
        for body, rc, expected in [
            ("div add lo hi 2", 3, "refuted"),
            ("add lo div sub hi lo 2", 0, "proved"),
            ("?", 3, "unsupported"),
        ]:
            result = subprocess.run(
                [sys.executable, "-m", "axiom", "verify", "-", "--json"],
                input=example("midpoint").put(body).source(),
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, rc, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], expected)
