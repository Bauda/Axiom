"""Regression for eager negation and subtraction on unsigned scores."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.demo import batch
from axiom.evaluate import run
from axiom.native import build, llvm
from axiom.parse import parse
from axiom.projection import infix
from axiom.reference import lookup
from axiom.verify import verify, z


def distance(ty, guard="true"):
    contract = "eq int result if ge x y sub int x int y sub int y int x"
    d = parse(f"def gap x:{ty} y:{ty} -> {ty} effects pure pre {guard} post {contract} body ?")
    return infix(d, "abs(x-y)")


class Distance(unittest.TestCase):
    def test_diagnostic_replay_admission(self):
        from eval import distance_replay as replay

        # No model answers. Reject an unmetered or partly checked success
        # before computing any estimate from these deliberately incomplete rows.
        key = ("cell", "axiom-direct")
        row = dict(
            id="cell",
            view=key[1],
            kind="diagnostic",
            study=replay.review.STUDY,
            before="wrong",
            after="pass",
            task="clip_1",
            seed="312",
            grade_ms="5",
            checked="42",
            missed="0",
            regressions="0",
        )
        original = dict(task="clip_1", seed="312", outcome="wrong", request_ms="4", prep_ms="2")
        with (
            patch.object(replay, "references", return_value={key: original}),
            patch.object(replay, "read", return_value=[dict(task="clip_1", inputs="42")]),
        ):
            for field, value in [
                ("checked", "41"),
                ("missed", "1"),
                ("grade_ms", "nan"),
                ("grade_ms", "90000"),
                ("before", "pass"),
                ("seed", "9"),
                ("regressions", "1"),
                ("kind", "empirical"),
            ]:
                with self.subTest(field=field), self.assertRaises(ValueError):
                    replay.summarize([{**row, field: value}], replay.review)
            for rows in ([row, row], []):
                with self.assertRaises(ValueError):
                    replay.summarize(rows, replay.review)

    def test_recipe(self):
        doc = lookup("get", query="recipe.distance")
        d = parse(doc["source"])
        self.assertEqual(infix(d, doc["infix"]), d)
        self.assertEqual(run(d, tuple(doc["args"])), doc["result"])

    def test_unsigned(self):
        for ty, top in (("u8", 255), ("u32", 2**32 - 1)):
            d = distance(ty)
            self.assertEqual(d.body.text(d.names), "sub max x y min x y")
            self.assertEqual(parse(d.source()), d)
            values = (0, 1, top // 2, top - 1, top)
            for x in values:
                for y in values:
                    self.assertEqual(run(d, (x, y)), abs(x - y))
            unary = infix(parse(f"def magnitude x:{ty} -> {ty} effects pure body ?"), "abs(x)")
            self.assertEqual([run(unary, (x,)) for x in values], list(values))

    def test_intermediate_faults_survive(self):
        d = parse("def f x:u8 y:u8 -> u8 effects pure body ?")
        for text, args, code in [
            ("x - y", (0, 1), "overflow"),
            ("abs((x - y) + 1)", (0, 1), "overflow"),
            ("abs(x + 1 - y)", (255, 255), "overflow"),
            ("abs(x - (y + 1))", (255, 255), "overflow"),
            ("abs(x - (1 // y))", (0, 0), "zero_divisor"),
            ("abs(x-y)+1", (0, 255), "overflow"),
        ]:
            with self.subTest(text=text):
                with self.assertRaises(Fault) as ctx:
                    run(infix(d, text), args)
                self.assertEqual(ctx.exception.code, code)
        self.assertEqual(run(infix(d, "abs(abs(x-y)-y)"), (1, 3)), 1)
        self.assertEqual(run(infix(d, "abs(x - (1 // y)) if y != 0 else 42"), (0, 0)), 42)
        for text in ("abs(x-y, 0)", "abs(x - True)", "abs(x, y)", "abs(x - z)"):
            with self.assertRaises(Fault):
                infix(d, text)
        with self.assertRaises(Fault):
            infix(parse("def shadow abs:u8 x:u8 -> u8 effects pure body ?"), "abs(x)")
        with self.assertRaises(Fault) as ctx:
            infix(d, "abs(" * 20 + "x-y" + ")" * 20)
        self.assertEqual(ctx.exception.code, "limit")

    def test_signed(self):
        lo, hi = -(2**63), 2**63 - 1
        d = distance("i64")
        for x in (lo, lo + 1, -1, 0, 1, hi):
            for y in (lo, lo + 1, -1, 0, 1, hi):
                if abs(x - y) > hi:
                    with self.assertRaisesRegex(Fault, "overflow"):
                        run(d, (x, y))
                else:
                    self.assertEqual(run(d, (x, y)), abs(x - y))
        unary = infix(parse("def single x:i64 -> i64 effects pure body ?"), "abs(x)")
        with self.assertRaisesRegex(Fault, "overflow"):
            run(unary, (lo,))
        for x in (lo + 1, -1, 0, 1, hi):
            self.assertEqual(run(unary, (x,)), abs(x))

    @unittest.skipUnless(z, "verification extra")
    def test_proved_against_branch_definition(self):
        # The contract computes the signed difference with mathematical integers.
        same_sign = "eq lt x 0 lt y 0"
        for ty in ("u8", "u32", "i64"):
            proof = verify(distance(ty, same_sign if ty == "i64" else "true"))
            self.assertEqual(proof["status"], "proved", proof)
        bad = verify(distance("i64"))
        self.assertEqual(
            (bad["status"], bad["code"], bad["replayed"]), ("refuted", "overflow", True)
        )

    @unittest.skipUnless(z and llvm, "native and verification extras")
    def test_byte_domain(self):
        d = distance("u8")
        cases = [(a, b) for a in range(256) for b in range(256)]
        answers = [str(abs(a - b)) for a, b in cases]
        self.assertEqual([str(run(d, c)) for c in cases], answers)
        with tempfile.TemporaryDirectory() as work:
            for policy, opt in (("guarded", 0), ("guarded", 3), ("simplify", 3)):
                exe = Path(work) / f"{policy}{opt}.exe"
                build(d, exe, opt, policy=policy)
                self.assertEqual(batch(exe, cases), answers)
