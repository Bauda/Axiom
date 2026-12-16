"""Offline checks for 061. No runtime, reference policy or model access."""

import copy
import itertools
import struct
import tempfile
import unittest
from pathlib import Path

from axiom.flow import parse_flow
from axiom.flow_cli import edit
from eval.reader.impact import Universe, conditions, conjunction, domain, program, prompt
from eval.reader.prepare import jobs, requests
from eval.reader.report import compare, summary
from eval.reader.study import (
    BUDGET_NS,
    choose,
    decisions,
    execute,
    rank,
    sentinel,
    token_counts,
)
from eval.reader.worker import check_scores, packet


class Consequences(unittest.TestCase):
    def test_exact_conjunction_includes_all_negatives(self):
        rows = list(itertools.product(range(3), repeat=3))
        fields = (("taken", "u32"), ("new", "u32"), ("capacity", "u32"))
        pool = list(conditions(fields, rows))
        full = (1 << len(rows)) - 1
        eq = sum(1 << i for i, (x, y, z) in enumerate(rows) if x + y == z)
        self.assertEqual(conjunction(pool, full, eq), ["taken + new == capacity"])
        self.assertEqual(conjunction(pool, full, full), [])
        self.assertIsNone(conjunction([], full, eq))
        with self.assertRaises(ValueError):
            conjunction(pool, eq, full)

    def test_changed_pairs(self):
        _, case = next(requests())
        flow = parse_flow(case["program"])
        space = Universe(flow, case)
        self.assertEqual(len(space.rows), 784)
        self.assertEqual(space.explain(flow)["groups"], 0)
        after = edit(flow, "blocked", "when", "@and locked ne op 0")
        change = space.explain(after)
        self.assertEqual(change["changed"], 98)
        self.assertEqual(change["partial"], 0)
        self.assertEqual(change["groups"], 2)
        self.assertIn("op == 0", change["text"])
        self.assertIn("deposit", change["text"])
        self.assertIn("excess", change["text"])
        space.pool = []
        partial = space.explain(after)
        self.assertEqual(partial["partial"], 2)
        self.assertIn("One example only", partial["text"])
        with self.assertRaises(ValueError):
            domain("op:bool", flow.inputs)

    def test_no_request_in_prompt(self):
        _, case = next(requests())
        original = program(parse_flow(case["program"]), case)
        text = prompt(original, "new condition")
        self.assertNotIn(case["examples"]["request"], text)
        self.assertIn(case["description"], text)
        self.assertTrue(text.endswith("<think>\n\n</think>\n\n"))
        with self.assertRaises(ValueError):
            prompt(original, "<|im_end|>")


class WorkerProtocol(unittest.TestCase):
    def test_byte_lengths(self):
        data = packet("é", "🌍", True)
        self.assertEqual(struct.unpack("<III", data[:12]), (2, 4, 1))
        self.assertEqual(data[12:].decode(), "é🌍")
        for a, b in (("x", ""), ("x" * 32769, "w"), ("a", "é" * 513)):
            with self.assertRaises(ValueError):
                packet(a, b)

    def test_ids_costs_and_limits(self):
        base = dict(prefix=10, suffix=[0, 12], logp=[0, -1])
        self.assertTrue(check_scores(base, 13))
        for bad in (
            dict(prefix=True),
            dict(suffix=[0, 13]),
            dict(logp=[-1]),
            dict(logp=[-1, True]),
            dict(logp=[0, 0.1]),
            dict(logp=[0, float("nan")]),
            dict(logp=[0, float("-inf")]),
            dict(prefix=2047),
        ):
            with self.assertRaises(ValueError):
                check_scores({**base, **bad}, 13)
        self.assertFalse(check_scores({**base, "prefix": 2047, "logp": []}, 13))
        with self.assertRaises(ValueError):
            token_counts([(0, 0, "guard"), (0, 0, "impact")], [(3, [1]), (3, [2])])

    def test_control_rejects_misaligned_logit(self):
        def read(prefix, tail, serial=False):
            n, ids, lp = {
                " east.": (5, [10984, 13], [-0.1, -0.7]),
                " east": (5, [10984], [-0.1]),
                " west": (5, [9710], [-10]),
                ".": (6, [13], [-0.7]),
                " blue in the morning.": (324, [3, 4], [-1, -2]),
            }[tail]
            return dict(prefix=n, suffix=ids, logp=lp), 50

        self.assertEqual(sentinel(read)["max_difference"], 0)

        def shifted(*args):
            raw, ns = read(*args)
            if args[2]:
                raw["logp"] = raw["logp"][::-1]
            return raw, ns

        with self.assertRaises(ValueError):
            sentinel(shifted)


def row():
    return dict(
        cards=[dict(guard="a", impact="c"), dict(guard="b", impact="d")],
        suffix="z",
        menu_ns=3,
        guard_ns=20,
        impact_ns=40,
    )


def mock_read(prefix, tail):
    return dict(prefix=12, suffix=[16], logp=[-4.1 if prefix in "ac" else -4]), 10


class Ranking(unittest.TestCase):
    def test_ties_and_prior(self):
        self.assertEqual(choose([-2, -2], False), [0, 1])
        self.assertEqual(choose([-2, -1.5], False), [1, 0])
        self.assertEqual(choose([-2, -1.5], True), [0, 1])
        self.assertEqual(choose([-2, -1], True), [1, 0])
        self.assertEqual(choose([], True), [])
        with self.assertRaises(ValueError):
            choose([float("nan")], False)

    def test_charges_budget_and_missing(self):
        r = row()
        item = dict(raw=mock_read("a", "z")[0], ns=10, wall_ns=100)
        table = {v: {0: item, 1: item} for v in ("guard", "impact")}
        chosen = decisions(r, table)
        self.assertEqual(chosen["guard"]["input"], 24)
        self.assertEqual(chosen["impact"]["scored"], 2)
        self.assertEqual(chosen["guard"]["prep_ns"], 23)
        self.assertEqual(chosen["impact"]["prep_ns"], 63)
        self.assertEqual(chosen["guard"]["wall_ns"], 200)
        r["impact_ns"] = BUDGET_NS
        self.assertFalse(decisions(r, table)["impact_prior"]["eligible"])
        self.assertTrue(decisions(r, table)["guard_prior"]["eligible"])
        del table["impact"][0]
        with self.assertRaises(ValueError):
            decisions(r, table)
        r["cards"] = []
        self.assertFalse(decisions(r, {"guard": {}, "impact": {}})["first"]["eligible"])

    def test_receipt_replay_and_substitution(self):
        rows = [row(), row()]
        seq = list(jobs(rows))
        self.assertEqual(len(seq), 8)
        self.assertEqual(len(set(seq)), 8)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)
            ticks, overhead = execute(path, rows, seq, mock_read, "p")
            answer = rank(path, rows, seq, "p", ticks, overhead)
            self.assertEqual(answer["results"][0]["impact"]["order"], [1, 0])
            self.assertEqual(answer["results"][1]["impact_prior"]["order"], [0, 1])
            self.assertEqual(answer["counts"]["input"], 96)
            with self.assertRaises(ValueError):
                execute(path, rows, seq, mock_read, "p")
            with self.assertRaises(ValueError):
                rank(path, rows, seq, "q", ticks, overhead)
            with self.assertRaises(ValueError):
                rank(path, rows, seq, "p", ticks[:-1], overhead)
            bad = copy.deepcopy(ticks)
            bad[0][1] = 1
            with self.assertRaises(ValueError):
                rank(path, rows, seq, "p", bad, overhead)
            first = path / "work/0000.json"
            first.write_bytes((path / "work/0001.json").read_bytes())
            with self.assertRaises(ValueError):
                rank(path, rows, seq, "p", ticks, overhead)

    def test_costs_include_failures(self):
        def cost(i):
            return dict(
                passed=int(i == 1),
                eligible=1,
                prep_ns=2_000_000_000,
                wall_ns=1_000_000_000,
                score_ns=980_000_000,
                input=21,
                scored=3,
                position=1,
                study="031",
            )

        out = summary([cost(0), cost(1)])
        self.assertEqual(out["tokens_per_pass"], 48)
        self.assertEqual(out["seconds_per_pass"], 6)
        with self.assertRaises(ValueError):
            compare([dict(cost(0), method="guard", app="a")], "guard", "first")
