"""The shipped migration keeps all ordinary checks, including on decisive probes."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.cli import dispatch
from axiom.modules import execute, resolve
from axiom.neighbors import Advisory, Direct
from axiom.retire import retire
from axiom.verify import z
from bench.default_cases import API, NEW, OLD
from bench.defaults import compare_settings
from bench.probe_cases import CASES


def project(name):
    return next(c for c in CASES if c.name == name)


@unittest.skipUnless(z, "verification extra")
class RareMigration(unittest.TestCase):
    def test_outage_and_both_clients(self):
        c = project("outage")
        for layout in ("named", "reversed"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as work:
                source = Path(work) / "before.axm"
                source.write_text(json.dumps(c.document(layout)), encoding="utf-8")
                dest = Path(work) / "after.axm"
                r = dispatch(
                    [
                        "module",
                        "retire",
                        str(source),
                        OLD,
                        "--using",
                        API,
                        "--as",
                        NEW,
                        "--defaults",
                        "-o",
                        str(dest),
                    ]
                )
                self.assertEqual(r["status"], "proved", r)
                self.assertEqual(r["strategy"], "defaults/direct")
                s = r["search"][c.old_name]
                self.assertEqual(s["probe_queries"], 2)
                self.assertEqual(s["probe_unknown"], 0)
                self.assertEqual(s["boundaries"], 2)
                graph = resolve(json.loads(dest.read_bytes()))
                self.assertEqual(r["snapshot"], graph.snapshot)
                self.assertEqual(r["verified"], len(graph.units))
                for n, expected in [
                    (9223372036854000421, False),
                    (9223372036854000422, True),
                    (9223372036854007200, True),
                    (9223372036854007201, False),
                ]:
                    self.assertIs(execute(graph, (n,), c.destination), expected)
                self.assertEqual(
                    dispatch(["module", "compare", str(source), str(dest)])["status"], "proved"
                )

    def test_invalid_claim_never_writes(self):
        c = project("outage")
        with tempfile.TemporaryDirectory() as work, patch.object(Direct, "ask", return_value=(0,)):
            path = Path(work) / "bad.axm"
            r = retire(c.document("named"), OLD, API, NEW, path, defaults=True)
            self.assertEqual((r["status"], r["code"]), ("inconsistent", "replay_mismatch"))
            self.assertFalse(path.exists())
            self.assertNotIn("adapters", r)

    def test_skip_when_existing_results_already_vary(self):
        with patch.object(Advisory, "query", side_effect=AssertionError):
            data = dispatch(["docs", "get", "recipe.defaults"])["module"]
            r = retire(data, "old", "new", "bridge", defaults=True)
        self.assertEqual(r["status"], "proved", r)
        self.assertEqual(r["search"]["old.overdue"]["probe_queries"], 0)

    def test_check_changed_snapshot_against_every_survivor(self):
        c = project("pairs")

        def version(low, high):
            doc = c.reference("reversed")
            call = doc["bindings"][c.destination]
            args = call["let"][0]
            args[3], args[-1] = str(low), str(high)
            return dict(adapters={c.destination: call}, snapshot=resolve(doc).snapshot)

        base = version(112, 119)
        recorded = dict(after=base["snapshot"], adapters=base["adapters"])
        shifted = version(111, 118)
        diag = compare_settings(c, "reversed", recorded, shifted)
        self.assertNotEqual(diag["recorded"], diag["actual"])
        self.assertEqual(diag["checks"], 768)
        for low, high in [(110, 118), (113, 118), (111, 117), (111, 120)]:
            with self.assertRaisesRegex(ValueError, "different results"):
                compare_settings(c, "reversed", recorded, version(low, high))
        with self.assertRaisesRegex(ValueError, "unreproducible change"):
            compare_settings(c, "reversed", recorded, {**shifted, "snapshot": base["snapshot"]})

    def test_even_domain_can_restart_without_a_neighbor(self):
        c = project("pairs")
        r = retire(c.document("named"), OLD, API, NEW, defaults=True)
        self.assertEqual(r["status"], "proved", r)
        stats = r["search"][c.old_name]
        self.assertEqual(stats["probe_queries"], 1)
        self.assertEqual(stats["boundaries"], 0)
        self.assertIn(r["adapters"][c.destination]["let"][0][-1], ("118", "119"))
