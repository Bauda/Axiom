"""A sampled preview must report what really ran, including preserved behavior."""

import random
import unittest

from axiom.core import Fault
from axiom.evaluate import run
from axiom.parse import parse
from axiom.preview import MAX_BYTES, outcomes
from bench.preview_grade import count
from bench.preview_report import contrast, recommend
from bench.previews import METHODS, display, preview


class Selection(unittest.TestCase):
    def test_exact_tiny_and_constant_domains(self):
        for source, target, n in [
            ("def item x:bool y:bool -> bool effects pure body x", "or x y", 4),
            ("def item -> u8 effects pure body 3", "8", 1),
            ("def item v:u8 -> u8 effects pure pre lt v 5 body v", "add v 12", 5),
        ]:
            original = parse(source)
            changed = original.put(target)
            for m in METHODS:
                with self.subTest(m=m, source=source):
                    result = preview(original, changed, m)
                    self.assertEqual(len(result["examples"]), n)
                    self.assertEqual(len({x for x, _, _ in result["examples"]}), n)
                    for x, a, b in result["examples"]:
                        self.assertEqual((a, b), (run(original, x), run(changed, x)))

    def test_neighbors_and_changes_are_distinct(self):
        old = parse("def age n:u8 -> bool effects pure body false")
        new = old.put("gt n 8")
        focus = preview(old, new, "neighbors")["examples"]
        self.assertEqual([x for x, _, _ in focus[:2]], [(8,), (9,)])
        for k in ("contrast", "neighbors"):
            chosen = preview(old, new, k)["examples"]
            self.assertEqual({a == b for _, a, b in chosen[:2]}, {False, True})
        self.assertTrue(all(a != b for _, a, b in preview(old, new, "changes")["examples"]))

    def test_preconditions_bounds_and_rng_state(self):
        old = parse("def keep x:i64 y:i64 -> i64 effects pure pre le x y body y")
        new = old.put("x")
        before = random.getstate()
        for m in METHODS:
            result = preview(old, new, m)
            self.assertEqual(result, preview(old, new, m))
            self.assertLessEqual(result["observed"], 256)
            for (x, y), a, b in result["examples"]:
                self.assertLessEqual(x, y)
                self.assertEqual((a, b), (y, x))
        self.assertEqual(before, random.getstate())

    def test_bounded_display_and_sparse_domain(self):
        old = parse(
            "def pair a:i64 b:i64 -> i64 effects pure pre and eq a 987654321 eq b 999999999 body a"
        )
        self.assertIn("No legal input found", outcomes(old, old.put("b")))
        wide = parse("def wide a:u8 b:u8 c:u8 d:u8 e:u8 -> u8 effects pure body a")
        self.assertIn("limit", outcomes(wide, wide.put("b")))
        big = parse("def big a:i64 b:i64 c:i64 d:i64 -> i64 effects pure body -9223372036854775808")
        nxt = big.put("9223372036854775807")
        full = display(big.names, preview(big, nxt, "corners")["examples"])
        short = outcomes(big, nxt)
        self.assertGreater(len(full.encode()), MAX_BYTES)
        self.assertLessEqual(len(short.encode()), MAX_BYTES)
        self.assertTrue(full.startswith(short + "\n"))
        self.assertTrue(short.endswith("-> 9223372036854775807"))
        self.assertNotIn("unknown", short)
        # A failed interpreter check must not become a positive comparison.
        invalid = parse("def bad x:u8 -> u8 effects pure body x")
        with self.assertRaises(Fault) as ctx:
            outcomes(invalid, invalid.put("add x 1"))
        self.assertEqual(ctx.exception.code, "overflow")

    def test_documented_example(self):
        old = parse("def f x:u8 -> u8 effects pure post le result 10 body min x 10")
        self.assertEqual(
            outcomes(old, old.put("min x 9")).splitlines()[2:],
            ["(0) 0 -> 0", "(255) 10 -> 9", "(1) 1 -> 1", "(2) 2 -> 2", "(3) 3 -> 3", "(4) 4 -> 4"],
        )

    def test_no_unknown_evidence(self):
        old = parse("def keep x:u8 -> u8 effects pure body x")
        unrelated = parse("def keep x:bool -> u8 effects pure body 1")
        for d in (old.put("?"), unrelated):
            with self.assertRaises(Fault):
                preview(old, d, "contrast")
        with self.assertRaises(ValueError):
            preview(old, old, "other")

    def test_grade_requires_real_typed_outputs(self):
        old = parse("def toggle b:bool -> bool effects pure body b")
        sample = preview(old, old.put("false"), "contrast")
        row = dict(
            **sample,
            id="fixture",
            method="contrast",
            elapsed_ns=1,
            size=len(display(old.names, sample["examples"]).encode()),
        )
        table = {(False,): (False, False, "missed"), (True,): (True, False, "regressed")}
        result = count(row, old, table)
        self.assertEqual((result["regressed6"], result["missed6"]), (1, 1))
        x, a, _ = row["examples"][0]
        row["examples"][0] = x, a, 0
        row["size"] = len(display(old.names, row["examples"]).encode())
        with self.assertRaisesRegex(ValueError, "incorrect preview"):
            count(row, old, table)

    def test_recommendation_requires_coverage_and_time(self):
        counts = dict(visible6=11, regressed6=3, missed6=9, max_bytes=200, p95_ms=10)
        values = {m: counts for m in METHODS}
        self.assertIsNone(recommend(values))
        values["neighbors"] = {**counts, "visible6": 15, "p95_ms": 100}
        values["contrast"] = {**counts, "visible6": 13}
        self.assertEqual(recommend(values), "contrast")
        values["uniform"] = {**counts, "visible6": 12}
        self.assertEqual(recommend(values), "uniform")
        values["uniform"]["max_bytes"] = 513
        self.assertEqual(recommend(values), "contrast")
        same = contrast([("a", 1, 0), ("a", 0, 1), ("b", 1, 1)])
        self.assertEqual(same["points"], [0, 0, 0])
