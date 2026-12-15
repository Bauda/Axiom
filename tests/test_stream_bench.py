"""Offline accounting fixtures. Never record synthetic samples as measurements."""

import unittest
from copy import deepcopy

from bench.streams.build import ARMS
from bench.streams.data import PROGRAMS, SEED, datasets, faults, load
from bench.streams.report import summarize, table
from bench.streams.run import METRICS, count, designs, schedule


def fixture():
    info = {
        "study": "stream-release-1",
        "version": "fixture",
        "samples": 2,
        "arms": list(ARMS),
        "seed": SEED,
        "inputs": {},
    }
    for case in designs():
        info["inputs"][case.name] = {
            "repeats": count(case, 4096),
            "bytes": 4096,
            "reply_bytes": 32,
            "in_sha256": "a" * 64,
            "out_sha256": "b" * 64,
        }
    rows = []
    for i, case, j, arm in schedule(ARMS, info["samples"]):
        rows.append(
            {
                "case": case.name,
                "round": i,
                "position": j,
                "arm": arm,
                "elapsed_ns": (i + 1) * (20 if arm == "axiom" else 10),
                **{k: 1 if case.stage == "process" else "" for k in METRICS},
            }
        )
    return info, rows


class Accounting(unittest.TestCase):
    def test_exact_balance(self):
        info, rows = fixture()
        self.assertEqual(len(info["inputs"]), 44)
        data = summarize(info, rows, replicates=25)
        self.assertFalse(data["eligible_round_count"])
        for arm in ARMS[1:]:
            for stage in ("process", "step", "frame"):
                self.assertEqual(data["paired"][arm][stage]["geomean"], [2] * 5)
            self.assertEqual(data["paired"][arm]["rss"]["geomean"], [1] * 5)

    def test_reject_incomplete_or_reordered_data(self):
        info, rows = fixture()
        for bad in (
            rows[1:],
            [*rows, rows[0]],
            [rows[1], rows[0], *rows[2:]],
            [{**rows[0], "elapsed_ns": 0}, *rows[1:]],
        ):
            with self.assertRaises(ValueError):
                table(info, bad)
        for field, value in (("repeats", 999), ("out_sha256", "c" * 64)):
            changed = deepcopy(info)
            changed["inputs"]["totals-local-4096-step"][field] = value
            with self.assertRaises(ValueError):
                table(changed, rows)
        updated = deepcopy(rows)
        next(r for r in updated if r["case"].endswith("-process"))["rss_kib"] = 0
        with self.assertRaises(ValueError):
            table(info, updated)

    def test_wire_and_final_state(self):
        for app in PROGRAMS:
            flow = load(app)
            for mode in ("local", "wide"):
                data = datasets(app, 35, mode)
                self.assertEqual(data["frame"].reply, data["step"].reply)
                self.assertEqual(data["process"].reply.count(b"\n"), 35)
                self.assertEqual(len(data["step"].source), len(flow.event) * 35 * 4)
                size = (len(flow.outputs) + 1) * 35 + max(1, flow.words)
                self.assertEqual(len(data["step"].reply), size * 4)
            for raw, expected in faults(app, 16):
                self.assertEqual(raw.count(b"\n") + 1, expected.count(b"\n"))
                self.assertTrue(expected.endswith(b"!frame\n"))
