import tempfile
import unittest
from pathlib import Path

from axiom.verify import z
from bench.incremental import distribution, run


class Incremental(unittest.TestCase):
    def test_tail(self):
        self.assertEqual(distribution(list(range(1, 21))), {"p50": 10.5, "p95": 19, "maximum": 20})

    @unittest.skipIf(z is None, "solver optional")
    def test_smoke(self):
        with tempfile.TemporaryDirectory() as work:
            rows, stats = run(Path(work), size=10, samples=6, warmups=2, seed=961)
            self.assertEqual(
                [r["sample"] for r in rows], ["first", "warmup", "warmup", *(["timed"] * 6)]
            )
            self.assertEqual(len({r["unit"] for r in rows}), 9)
            self.assertTrue(all(r["status"] == "proved" and r["calls"] >= 2 for r in rows))
            for r in rows:
                self.assertAlmostEqual(r["check_ms"], r["open_ms"] + r["edit_ms"])
                self.assertAlmostEqual(
                    r["total_ms"], r["check_ms"] + r["verify_ms"] + r["publish_ms"]
                )
            self.assertEqual(stats["events"], 11)
            self.assertNotEqual(stats["initial"], stats["final"])
