import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from test_scalars import example

from axiom.core import Fault
from axiom.evaluate import run
from axiom.parse import parse
from axiom.synthesis import solve
from axiom.verify import verify, z


def goal(post, ret="u8"):
    return parse(f"def f x:u8 -> {ret} effects pure post {post} body ?")


@unittest.skipIf(z is None, "solver optional")
class Synthesis(unittest.TestCase):
    def proved(self, d, base=None):
        data = solve(d, base)
        self.assertEqual(data["status"], "proved", data)
        answer = parse(data["source"])
        self.assertEqual(d.interface, answer.interface)
        self.assertEqual(verify(answer)["status"], "proved")
        return answer

    def test_extract(self):
        for name in ("midpoint", "retry"):
            d = example(name).put("?")
            self.assertEqual(solve(d, strategy="narrow")["status"], "unsupported")
            new = self.proved(d)
            self.assertEqual(run(new, (2**32 - 1, 2**32 - 1)), 2**32 - 1)
        self.proved(goal("eq add int result 10 add int x 10"))
        self.proved(goal("eq sub 255 result x"))
        signed = self.proved(
            parse("def f x:i64 -> i64 effects pure post eq int result div int x -7 body ?")
        )
        for x in (-(2**63), -1, 0, 1, 7, 8, 2**63 - 1):
            self.assertEqual(run(signed, (x,)), x // -7)

    def test_preserve_exactly_where_legal(self):
        base = parse("def f prior:u8 -> u8 effects pure body mod prior 53")
        changed = goal("and or not ge x 212 eq result 1 or gt x 18 eq result 0")
        self.assertEqual(solve(changed)["code"], "ambiguous")
        answer = self.proved(changed, base)
        for x in range(256):
            self.assertEqual(run(answer, (x,)), 0 if x <= 18 else (1 if x >= 212 else x % 53))
        self.assertEqual(self.proved(goal("true"), base).body, base.body)
        self.assertEqual(self.proved(goal("le result 52"), base).body, base.body)

    def test_noncompliance_requires_choice(self):
        base = goal("true").put("x")
        d = goal("le result 50")
        err = solve(d, base)
        self.assertEqual(err["code"], "ambiguous")
        self.assertGreater(err["witness"]["x"], 50)
        self.assertEqual(len(set(err["alternatives"])), 2)
        self.assertTrue(all(0 <= r <= 50 for r in err["alternatives"]))
        self.assertTrue(err["replayed"])
        self.assertNotIn("source", err)
        # A proposed arbitrary legal constant cannot be substituted for an old legal answer.
        with patch("axiom.synthesis.proposals", return_value=[("bad", "0")]):
            err = solve(goal("true"), base)
            self.assertEqual(err["tried"][0]["code"], "unnecessary_change")
            self.assertNotIn("source", err)

    def test_impossible_and_partial(self):
        for post in (
            "eq int result add int x 1",
            "and eq result 1 eq result 2",
            "eq div result 0 1",
        ):
            err = solve(goal(post))
            self.assertEqual(err["code"], "impossible_at", err)
            self.assertTrue(err["replayed"])
        self.assertEqual(solve(goal("eq int result add int x 1"))["witness"], {"x": 255})
        r = solve(goal("eq div result 0 1", "u32"))
        self.assertFalse(r["replayed"])
        self.assertEqual(r["code"], "impossible_at")
        # No divide-by-zero result may appear among the valid choices.
        err = solve(goal("ge div x result 0"))
        self.assertEqual(err["code"], "ambiguous")
        self.assertNotIn(0, err["alternatives"])

    def test_preserve_guardrails(self):
        d = goal("eq result 0")
        with self.assertRaises(Fault):
            solve(d.put("1"))
        with self.assertRaises(Fault):
            solve(d, parse("def f x:u8 -> u8 effects pure pre gt x 0 body 0"))
        with self.assertRaises(Fault):
            solve(d, goal("true", "u32").put("0"))
        self.assertEqual(solve(d, d.put("1"))["at"], "base")
        self.assertEqual(solve(d, timeout_ms=0)["status"], "unknown")
        with patch("axiom.synthesis.z", None):
            self.assertEqual(solve(d)["code"], "solver_missing")
        with patch("axiom.synthesis.accepts", return_value=False):
            self.assertEqual(solve(goal("true"))["status"], "inconsistent")
        for pre, code in (("false", "vacuous"), ("lt div x 0 1", "zero_divisor")):
            self.assertEqual(
                solve(parse(d.source().replace("pre true", "pre " + pre)))["code"], code
            )

    def test_cli(self):
        for post, exit_code, status in [("eq result 7", 0, "proved"), ("true", 3, "refuted")]:
            p = subprocess.run(
                [sys.executable, "-m", "axiom", "solve", "-", "--json"],
                input=goal(post).source(),
                text=True,
                capture_output=True,
            )
            self.assertEqual(p.returncode, exit_code, p.stderr)
            self.assertEqual(json.loads(p.stdout)["status"], status)

    def test_tight_bounds_and_bool(self):
        cases = [
            (
                "and le mul int result 23 int x lt int x mul add int result 1 23",
                "u8",
                lambda x: x // 23,
            ),
            ("lt result 1", "u8", lambda x: 0),
            ("gt result 254", "u8", lambda x: 255),
            ("ne result ge x 77", "bool", lambda x: x < 77),
        ]
        for post, ret, expect in cases:
            answer = self.proved(goal(post, ret))
            for x in range(256):
                self.assertEqual(run(answer, (x,)), expect(x))

    def test_boolean_partial(self):
        base = goal("true", "bool").put("gt x 5")
        # A Bool-valued relation, expressed without any result equation.
        d = goal("or ge x 5 ne result false", "bool")
        answer = self.proved(d, base)
        for x in range(256):
            self.assertEqual(run(answer, (x,)), x != 5)

    def test_ambiguity_even_if_bounds_have_an_obvious_answer(self):
        self.assertEqual(solve(goal("le result 1"))["code"], "ambiguous")
