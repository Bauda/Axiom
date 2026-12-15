"""Synthetic schedule validation only. The generated examples also cross-check the interpreter."""

import unittest
from copy import deepcopy

from bench.batches.data import DISTRIBUTIONS, PROGRAMS, SEED, boundaries, datasets
from bench.batches.run import LAYOUT, count, designs, profile_cases
from bench.streams.build import ARMS
from bench.streams.report import summarize, table
from bench.streams.run import METRICS, schedule


def fixture():
    info = {
        "study": LAYOUT.study,
        "version": "fixture",
        "samples": 2,
        "arms": list(ARMS),
        "seed": SEED,
        "inputs": {},
    }
    for case in designs():
        info["inputs"][case.name] = {
            "repeats": count(case, 8192),
            "bytes": 8192,
            "reply_bytes": 32,
            "in_sha256": "a" * 64,
            "out_sha256": "b" * 64,
        }
    rows = []
    for i, case, j, arm in schedule(ARMS, info["samples"], seed=SEED, generate=designs):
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


class BatchAccounting(unittest.TestCase):
    def test_exact_balance(self):
        info, rows = fixture()
        self.assertEqual(len(info["inputs"]), 40)
        self.assertEqual(len(profile_cases()), 10)
        data = summarize(info, rows, replicates=25, layout=LAYOUT)
        self.assertFalse(data["eligible_round_count"])
        for arm in ARMS[1:]:
            for stage in ("process", "kernel"):
                self.assertEqual(data["paired"][arm][stage]["geomean"], [2] * 5)
            self.assertEqual(data["paired"][arm]["rss"]["geomean"], [1] * 5)

    def test_missing_or_different(self):
        info, rows = fixture()
        for bad in (rows[1:], [*rows, rows[0]], [rows[1], rows[0], *rows[2:]]):
            with self.assertRaises(ValueError):
                table(info, bad, layout=LAYOUT)
        for field in ("in_sha256", "out_sha256"):
            broken = deepcopy(info)
            broken["inputs"]["routes-wide-524288-process"][field] = "0" * 64
            with self.assertRaises(ValueError):
                table(broken, rows, layout=LAYOUT)
        with self.assertRaises(ValueError):
            table(info, rows)

    def test_independent_bytes(self):
        for app in PROGRAMS:
            self.assertEqual(len(list(boundaries(app))), 5)
            for mode in DISTRIBUTIONS:
                data = datasets(app, 256, mode)
                self.assertEqual(data["kernel"], data["process"])
                self.assertEqual(data["kernel"].count, 256)
                self.assertTrue(data["kernel"].reply)
