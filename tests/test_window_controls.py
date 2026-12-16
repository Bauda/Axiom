import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from axiom.defaults import Fallback
from axiom.retire import publish
from axiom.verify import z
from bench.default_cases import API, NEW, OLD
from bench.defaults import preflight, schedule, windows
from bench.window_controls import Adjacent, Missing


def project(name):
    return next(c for c in windows().cases if c.name == name)


def migrate(c, method, path=None):
    trial = method(c.document("reversed"), OLD, API, NEW, "test", 12000)
    return publish(trial, path)


class Materials(unittest.TestCase):
    def test_project_identity(self):
        study = windows()
        preflight(study)
        self.assertEqual(len(schedule(study)), 24 * 2 * 6)
        c = study.cases[0]
        with self.assertRaisesRegex(ValueError, "case changed"):
            preflight(replace(study, cases=(replace(c, old="true"), *study.cases[1:])))


@unittest.skipUnless(z, "verification extra")
class Witnesses(unittest.TestCase):
    def test_retry_after_exhausting_samples(self):
        c = project("calendar")
        path = c.document("reversed")
        proof = publish(Fallback(path, OLD, API, NEW, "defaults/fallback", 12000), None)
        self.assertEqual(proof["status"], "proved", proof)
        self.assertEqual(proof["strategy"], "defaults/fallback")
        stats = proof["search"][c.old_name]
        self.assertEqual(stats["restarted"], 1)
        self.assertEqual(stats["examples"], 24)
        self.assertEqual(stats["proposals"], stats["differences"] + 1)
        self.assertEqual(proof["adapters"][c.destination]["let"][0][2:], c.expected.split())

    def test_retry_cannot_gain_more_proposals(self):
        class Exhaust(Fallback):
            def candidates(self, obs):
                # Stop the first search after 47 complete proposals.
                if self.restart_at is None:
                    obs.stats["proposals"] = 47
                    return
                yield from super().candidates(obs)

        c = project("calendar")
        proof = migrate(c, Exhaust)
        self.assertEqual(proof["status"], "proved", proof)
        self.assertEqual(proof["search"][c.old_name]["proposals"], 48)
        # With one more proposal already consumed, no restart is allowed.
        with patch("axiom.defaults.MAX_PROPOSALS", 47):
            outcome = migrate(c, Exhaust)
        self.assertEqual(outcome["status"], "unknown")
        self.assertNotIn("restarted", outcome["search"][c.old_name])

    def test_failed_restart_must_not_publish(self):
        c = replace(project("slot"), guard="and le a b ge x 2")
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "migration.axm"
            proof = migrate(c, Fallback, path)
            self.assertEqual(proof["status"], "unknown", proof)
            self.assertEqual(proof["search"][c.old_name]["restarted"], 1)
            self.assertFalse(path.exists())
            self.assertNotIn("adapters", proof)

    def test_one_tick_and_holes(self):
        # "archive" near INT64_MIN exhausts the advisory query on some hosts.
        # Its concrete formula is covered separately from this success check.
        for name in ("slot", "badge", "preroll"):
            with self.subTest(name):
                c = project(name)
                result = migrate(c, Adjacent)
                self.assertEqual(result["status"], "proved", result)
                stats = result["search"][c.old_name]
                self.assertEqual(stats["boundaries"], 2)
                self.assertEqual(stats["probe_queries"], 2)
                self.assertLessEqual(stats["probes"], 4)

    def test_no_neighbors(self):
        # The two legal points have different outputs but no legal step between them.
        c = replace(project("badge"), pre="or eq n 0 eq n 211")
        result = migrate(c, Adjacent)
        self.assertEqual(result["status"], "proved", result)
        stats = result["search"][c.old_name]
        self.assertEqual(stats["probe_queries"], 1)
        self.assertEqual(stats["probes"], 0)

    def test_no_booleans_as_numbers(self):
        c = replace(
            project("badge"),
            params="p:bool",
            pre="true",
            old="p",
            new="v:bool setting:bool",
            guard="true",
            right="and v setting",
            other="false",
        )
        result = migrate(c, Adjacent)
        self.assertEqual(result["status"], "proved", result)
        self.assertNotIn("probe_queries", result["search"][c.old_name])

    def test_missing_query_skips_known_changes(self):
        c = replace(project("badge"), old="ge n 200")
        result = migrate(c, Missing)
        self.assertEqual(result["status"], "proved", result)
        self.assertNotIn("probe_queries", result["search"][c.old_name])

    def test_constant_and_inconclusive(self):
        c = replace(project("badge"), old="true")
        for method in (Adjacent, Missing):
            with self.subTest(method.__name__):
                normal = migrate(c, method)
                self.assertEqual(normal["status"], "proved", normal)
                self.assertEqual(normal["search"][c.old_name]["probe_queries"], 1)
                with patch("axiom.neighbors.PROBE_MS", 0):
                    result = migrate(c, method)
                self.assertEqual(result["status"], "proved", result)
                stats = result["search"][c.old_name]
                self.assertEqual(stats["probe_unknown"], 1)
                self.assertEqual(stats["probe_queries"], 0)

    def test_extreme_timeout_retains_no_unverified_observation(self):
        class Record(Adjacent):
            def candidates(self, obs):
                self.rows = obs.rows
                yield from super().candidates(obs)

        c = project("archive")
        # Isolate the advisory probes from later attempts to solve the same
        # formula. A timeout need not imply there is no changing neighbor.
        trial = Record(c.document("reversed"), OLD, API, NEW, "test", 12000)
        with (
            patch("axiom.neighbors.PROBE_MS", 0),
            patch("axiom.defaults.shapes", return_value=[]),
        ):
            result = publish(trial, None)
        self.assertEqual(result["code"], "search_exhausted")
        self.assertEqual(result["search"][c.old_name]["probe_unknown"], 1)
        self.assertEqual(result["search"][c.old_name]["probes"], 0)
        self.assertEqual(set(trial.rows.values()), {False})

    def test_misreported_pair_aborts(self):
        c = project("archive")
        with tempfile.TemporaryDirectory() as work:
            for method in (Adjacent, Missing):
                path = Path(work) / "migration.axm"
                with patch.object(method, "ask", return_value=(17,)):
                    result = migrate(c, method, path)
                self.assertEqual(result["status"], "inconsistent", result)
                self.assertEqual(result["code"], "replay_mismatch")
                self.assertFalse(path.exists())
                self.assertNotIn("adapters", result)
