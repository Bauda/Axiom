"""Exhaustive checks for an upper bound over partial programs."""

import unittest
from fractions import Fraction
from itertools import product
from types import SimpleNamespace

from axiom.components import partitions
from axiom.core import Fault
from axiom.hints import Vocabulary
from axiom.parse import parse
from axiom.verify import z
from eval.directed.search import Bound, Ordered, prepare, union
from eval.directed.trees import Language, explore, expression, matches
from eval.hints.search import select


def grammar(text):
    goal = parse("def f x:u8 y:u8 on:bool -> u8 effects pure body ?")
    sources = (
        "def swap a:u8 -> u8 effects pure body a",
        "def pack a:u8 b:u8 -> u8 effects pure body max a b",
        "def mux flag:bool x:u8 y:u8 -> u8 effects pure body if flag x y",
        "def flag x:u8 -> bool effects pure body eq x 1",
        "def seed -> u8 effects pure body 1",
    )
    api = [("api." + s.split()[1], parse(s)) for s in sources]
    vocab = Vocabulary(goal.names, [name for name, _ in api])
    return Language(goal, api, vocab.read(text)), vocab


def formulas(rules, ty, count):
    """Independent enumeration by size, including nullary and mixed-type calls."""
    for r in rules[ty]:
        if r.param is not None:
            if not count:
                yield (r,)
            continue
        if not count:
            continue
        for split in partitions(count - 1, len(r.children)):
            for children in product(
                *(formulas(rules, k, c) for (k, _), c in zip(r.children, split, strict=True))
            ):
                yield (r, *sum(children, ()))


def similarity(a, b):
    return Fraction(2 * len(a.links & b.links), len(a.links) + len(b.links))


class Bounds(unittest.TestCase):
    def test_every_prefix(self):
        for text in (
            "mux(flag(x), pack(x,y), swap(x))",
            "pack(swap(x),swap(x))",
            "seed()",
            "y",
            "flag(y)",
        ):
            lang, vocab = grammar(text)
            n = 0
            for size in range(3):
                for path in formulas(lang.rules, "u8", size):
                    score = similarity(vocab.read(text), vocab.read(expression(path)))
                    seen = 0
                    slots = lang.start
                    left = 2
                    for r in path:
                        self.assertGreaterEqual(lang.upper(slots, seen, left), score)
                        seen |= dict(lang.choices(slots[0]))[r]
                        slots = r.children + slots[1:]
                        left -= int(r.param is None)
                    self.assertFalse(slots)
                    self.assertEqual(lang.upper(slots, seen, left), score)
                    n += 1
            self.assertGreater(n, 60)

    def test_best_score_coincides_with_exhaustive_search(self):
        for text in ("mux(on, x, pack(y, x))", "seed()", "pack(y, swap(y))", "x", "flag(x)"):
            lang, vocab = grammar(text)

            def viable(path):
                return "y" in expression(path) and "api.pack" in expression(path)

            expected = max(
                similarity(vocab.read(text), vocab.read(expression(p)))
                for size in range(3)
                for p in formulas(lang.rules, "u8", size)
                if viable(p)
            )
            options, stop = explore(lang, viable, lambda: None, {}, depth=2)
            self.assertIn(stop, ("bounded", "exhausted"))
            self.assertEqual(options[-1][1], expected)
            self.assertEqual(similarity(vocab.read(text), vocab.read(options[-1][0])), expected)
            self.assertEqual(0, len(explore(lang, lambda p: False, lambda: None, {}, depth=2)[0]))

    def test_stop_reasons_and_faults(self):
        lang, _ = grammar("swap(pack(y,x))")
        stats = {}
        self.assertEqual(
            explore(lang, lambda p: False, lambda: None, stats, limit=1)[1], "prefix limit"
        )
        self.assertEqual(stats["prefixes"], 1)
        self.assertEqual(
            explore(grammar("unknown")[0], lambda p: True, lambda: None, {})[1], "empty hint"
        )

        def stop(path):
            raise Fault("limit", resource="component evaluations")

        self.assertEqual(explore(lang, stop, lambda: None, {})[1], "component limit")
        with self.assertRaises(Fault):
            explore(lang, lambda p: False, lambda: stop(None), {})

    def test_input_order_precondition_and_exact_type(self):
        lang, _ = grammar("pack(x,y)")
        path = next(p for p in formulas(lang.rules, "u8", 1) if expression(p) == "api.pack(x, y)")
        space = SimpleNamespace(tests=[(1, 2, True)], apply=lambda f, xs, i: xs[0])
        self.assertTrue(matches(space, path, [1]))
        self.assertFalse(matches(space, path, [True]))
        self.assertFalse(matches(space, path, [2]))
        space.apply = lambda f, xs, i: None
        self.assertFalse(matches(space, path, [1]))


@unittest.skipIf(z is None, "solver optional")
class Integration(unittest.TestCase):
    def test_select_and_replay(self):
        doc = {
            "format": 1,
            "entry": "edit",
            "bindings": {
                "edit": "def edit x:u8 y:u8 -> u8 effects pure body x",
                "api.inc": "def inc n:u8 -> u8 effects pure body add min n 254 1",
                "api.dec": "def dec n:u8 -> u8 effects pure body sub max n 1 1",
                "api.higher": "def higher a:u8 b:u8 -> u8 effects pure body max a b",
            },
        }
        examples = {"examples": [[[0, 5], 6], [[10, 1], 11]]}
        draft = "unparsed text inc(higher(x, y))"
        a, stats = prepare(Bound, doc, "edit", examples, draft, 0)
        self.assertGreater(stats["prefixes"], 0)
        self.assertEqual(a.stop, "bounded")
        b, _ = prepare(Ordered, doc, "edit", examples, draft, 0)
        joined = union(b, a)
        self.assertGreaterEqual(joined.ms, a.ms + b.ms)
        self.assertEqual(joined.queries, a.queries + b.queries)
        for material in [a, b, joined]:
            result = select(doc, "edit", examples, material, draft, "links")
            self.assertEqual(result["status"], "proved")
            self.assertEqual(result["expression"], "api.inc(api.higher(x, y))")
            self.assertIn("snapshot", result)

    def test_invalid_simple_match_cannot_pass_verification(self):
        doc = {
            "format": 1,
            "entry": "edit",
            "bindings": {
                "edit": "def edit x:u8 -> u8 effects pure post le result 200 body 0",
                "api.inc": "def inc n:u8 -> u8 effects pure body add min n 254 1",
            },
        }
        examples = {"examples": [[[0], 1]]}
        draft = "inc(x)"
        a, _ = prepare(Bound, doc, "edit", examples, draft, 0)
        self.assertTrue(a.terms)
        result = select(doc, "edit", examples, a, draft, "links")
        self.assertIsNone(result["snapshot"])
        self.assertEqual(result["status"], "exhausted")
