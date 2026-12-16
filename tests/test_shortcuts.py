"""An advisory change must preserve the initial fitting path and the grants."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from axiom.neighbors import Advisory, Conditional, Direct
from axiom.retire import publish
from axiom.verify import z
from bench.default_cases import API, NEW, OLD
from bench.defaults import preflight, schedule, shortcuts
from bench.shortcuts import Early, decision


def project(name):
    return next(c for c in shortcuts().cases if c.name == name)


def migrate(c, method, path=None):
    trial = method(c.document("named"), OLD, API, NEW, "test", 12000)
    return publish(trial, path)


class Materials(unittest.TestCase):
    def test_qualification_requires_both_hosts_and_all_previous_successes(self):
        def summary(t, p=100, **kw):
            return {"seconds": t, "proposals": p, "failures": [], **kw}

        runs = dict(fallback=summary(5), early=summary(3.2), default=summary(5), direct=summary(3))
        self.assertEqual(decision([runs, runs]), "early")
        worse = dict(runs, early=summary(3.2, failures=["new"]))
        self.assertEqual(decision([runs, worse]), "direct")
        no = dict(worse, direct=summary(5.6, 50))
        self.assertEqual(decision([runs, no]), "fallback")
        cheaper = dict(no, default=summary(5.4, 60))
        self.assertEqual(decision([cheaper, cheaper]), "default")

    def test_schedule(self):
        study = shortcuts()
        preflight(study)
        self.assertEqual(len(schedule(study)), 24 * 4 * 2)
        self.assertEqual(len(set((c.name, k, m) for c, k, m in schedule(study))), 24 * 4 * 2)


@unittest.skipUnless(z, "verification extra")
class Advice(unittest.TestCase):
    def test_direct_extreme_witness(self):
        c = project("archive")
        proof = migrate(c, Direct)
        self.assertEqual(proof["status"], "proved", proof)
        stats = proof["search"][c.old_name]
        self.assertEqual(stats["probe_queries"], 2)
        self.assertEqual(stats["probes"], 4)
        self.assertEqual(stats["boundaries"], 2)
        self.assertEqual(proof["adapters"][c.destination]["let"][0][2:], c.expected.split())

    def test_regular_path_never_asks(self):
        c = replace(project("badge"), old="gt n 44")
        with patch.object(Advisory, "query", side_effect=AssertionError):
            for method in (Early, Direct, Conditional):
                result = migrate(c, method)
                self.assertEqual(result["status"], "proved", result)
                self.assertFalse(result["search"][c.old_name].get("probe_queries"))

    def test_restarts_do_not_grant_extra_input_values(self):
        c = replace(project("slot"), guard="and le a b ge x 2")
        with tempfile.TemporaryDirectory() as work:
            for method in (Early, Direct, Conditional):
                out = Path(work) / "changed"
                result = migrate(c, method, out)
                self.assertEqual(result["status"], "unknown", result)
                self.assertEqual(result["search"][c.old_name]["restarted"], 1)
                self.assertNotIn("adapters", result)
                self.assertFalse(out.exists())

    def test_early_and_direct_timeout(self):
        c = project("calendar")
        for method in (Early, Direct):
            with patch("axiom.neighbors.PROBE_MS", 0):
                result = migrate(c, method)
                self.assertEqual(result["status"], "proved", result)
                stats = result["search"][c.old_name]
                if method is Early:
                    self.assertFalse(stats.get("restarted"))
                else:
                    self.assertEqual(stats["probe_unknown"], 1)
                    self.assertEqual(stats["restarted"], 1)
                self.assertLessEqual(stats["proposals"], 48)
