"""Cross-check finite stream transitions, path labels and ordering neighborhoods."""

import itertools
import unittest

from axiom.batch_runtime import execute
from bench.order_cases import ORIGINAL, build, projects
from bench.order_oracle import compile_graph, component, distance, moves, separate, stable
from bench.order_study import EDGES, ORDERS, analyze, answers


class Oracles(unittest.TestCase):
    def test_orders(self):
        items = list(projects())
        self.assertEqual(len(items), 120)
        self.assertEqual(len({p.operators for p in items}), 120)
        self.assertEqual(len({p.source.identity for p in items}), 120)
        for p in items:
            self.assertEqual(p.reorder(ORIGINAL), p.source)
            with self.assertRaises(ValueError):
                p.reorder((0, 1, 1, 2, 3))

    def test_shortest_difference_and_bound(self):
        a, b = compile_graph(("t2",)), compile_graph(("t3",))
        self.assertIsNone(separate(a, b, 2)[1])
        self.assertEqual(separate(a, b, 3)[1], b"\x00" * 3)
        f = compile_graph(("f2",))
        self.assertEqual(separate(f, a, 20)[1], b"\x02")

    def test_duplicate_after_skip(self):
        a = compile_graph(("unique", "f1"))
        b = compile_graph(("f1", "unique"))
        self.assertEqual(separate(a, b, 8)[1], bytes((0, 1, 0)))

    def test_every_transition_on_four_letter_words(self):
        for op in ("total", "parity", "low", "high"):
            p = build("fold", "check", ("m2310", op, "unique", "f3", "t2"))
            graph = compile_graph(p.operators)
            for letters in itertools.product(range(4), repeat=4):
                data = bytes(letters)
                cursor = graph.root
                expected = []
                for x in data:
                    cursor, value = graph.edges[cursor, x]
                    if value is not None:
                        expected.append(value)
                self.assertEqual(execute(p.source, data), b"".join(bytes((y, 0)) for y in expected))

    def test_identity_component_and_reverse_edges(self):
        allowed = set(ORDERS)
        for method in ("swap", "move", "block"):
            self.assertEqual(component(ORIGINAL, allowed, method), allowed)
            for q in moves(ORIGINAL, method):
                self.assertNotEqual(q, ORIGINAL)
                self.assertIn(ORIGINAL, moves(q, method))
        self.assertEqual(distance(ORIGINAL), 0)
        self.assertEqual(distance(tuple(reversed(ORIGINAL))), 10)

    def test_stable_and_lex_ties(self):
        p = build("test", "all_ops", ("unique", "t1", "total", "parity", "low"))
        rows = list(answers(p, set(ORDERS)))
        self.assertEqual(len(rows), 10)
        for (i, j), r in zip(EDGES, rows, strict=True):
            legal = [q for q in ORDERS if q.index(j) < q.index(i)]
            self.assertEqual(stable(ORIGINAL, i, j), min(legal))
            self.assertEqual(r["whole_distance"], j - i)
            self.assertEqual(r["block"], r["whole"])

    def test_two_noncommuting_maps_can_move_together(self):
        p = build("test", "group", ("m1023", "m0213", "m1203", "unique", "t3"))
        results = list(analyze(p))
        self.assertEqual(len(results), 120)
        # A leading pair forms the three-cycle or its inverse. Each member
        # fails to commute with it separately.
        data = {r["order"]: r["difference"] for r in results}
        self.assertEqual(data["s20134"], "")
        self.assertTrue(data["s02134"])
        self.assertTrue(data["s10234"])
