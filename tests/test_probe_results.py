"""055 gates operate on complete paired projects, including failures."""

import unittest
from dataclasses import replace

from bench.defaults import INITIAL, confirm, preflight, probes, schedule, windows
from bench.probe_admission import admitted
from bench.probe_cases import CASES, GROUPS
from bench.probe_results import conditions, preferred


def measurements(candidate=6, baseline=10, latency=10):
    return [
        dict(case=name, method=m, proposals=p, ms=ms)
        for name in ("red", "green", "blue", "black")
        for m, p, ms in (("direct", candidate, latency), ("fallback", baseline, 10))
    ]


def accept(rows, *, lost=(), high=0.90):
    return conditions(rows, "direct", {"lost": lost, "proposals": [0.60, 0.3, high]})


class RareCases(unittest.TestCase):
    def test_confirmation_retains_entire_earlier_inventory(self):
        for study in (INITIAL, windows()):
            rerun = confirm(study)
            preflight(rerun)
            self.assertEqual(list(rerun.methods), ["direct"])
            self.assertIs(rerun.methods["direct"], probes().methods["direct"])
            self.assertEqual(len(schedule(rerun)), 48)
            self.assertEqual(
                {(c.name, k) for c, k, _ in schedule(rerun)},
                {(c.name, k) for c, k, _ in schedule(study)},
            )

    def test_inventory_and_freeze(self):
        spec = probes()
        self.assertEqual(len(schedule(spec)), 240)
        self.assertEqual(len(set(c.name for c in CASES)), 30)
        self.assertEqual([len(g) for g in GROUPS.values()], [10] * 3)
        preflight(spec)
        with self.assertRaisesRegex(ValueError, "case changed"):
            preflight(replace(spec, cases=(replace(CASES[0], old="false"), *CASES[1:])))
        for layout in ("named", "reversed"):
            row = admitted(GROUPS["mixed"][4], layout, run=False)
            self.assertEqual(row["inputs"], 4)
            self.assertGreater(row["different"], 0)
            self.assertNotEqual(row["after"], row["mutation"])

    def test_boundaries(self):
        self.assertTrue(accept(measurements(candidate=7, latency=11))["eligible"])
        self.assertFalse(accept(measurements(candidate=8))["eligible"])
        self.assertFalse(accept(measurements(), lost=["red/named"])["eligible"])
        self.assertFalse(accept(measurements(), high=1.0)["eligible"])

    def test_one_outlier_cannot_carry_total(self):
        rows = measurements(candidate=10, latency=13)
        rows[1].update(proposals=40, ms=50)
        report = accept(rows)
        self.assertLess(report["proposals"], 0.70)
        self.assertEqual(report["worst"]["proposals"], dict(omitted="red", ratio=1.0))
        self.assertEqual(report["worst"]["ms"], dict(omitted="red", ratio=1.3))
        self.assertFalse(report["eligible"])
        other = measurements(candidate=5, latency=5)
        other[0]["ms"] = 17
        self.assertFalse(accept(other)["checks"]["p95"])

    def test_controls_cannot_override_failed_primary(self):
        status = {m: {"eligible": m != "default"} for m in ("direct", "early", "default")}
        cost = {"early": dict(seconds=2, proposals=3), "direct": dict(seconds=3, proposals=6)}
        self.assertEqual(preferred([status, status], [cost, cost]), "early")
        cost["early"]["proposals"] = 6
        self.assertEqual(preferred([status, status], [cost, cost]), "direct")
        status["direct"]["eligible"] = False
        self.assertEqual(preferred([status, status], [cost, cost]), "fallback")
