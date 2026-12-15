import tempfile
import unittest
from pathlib import Path

from axiom.verify import z
from bench.fanout import SEED, report, run, schedule, write


class Fanout(unittest.TestCase):
    def test_schedule(self):
        plan = schedule(200, 12, SEED)
        self.assertEqual(len(plan), 213)
        self.assertEqual(len({t[1] for t in plan}), 213)
        self.assertEqual(sum(p == "timed" and order != "edit" for p, _, order in plan), 20)
        with self.assertRaises(ValueError):
            schedule(512, 0, SEED)

    @unittest.skipIf(z is None, "solver optional")
    def test_paired_small(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            rows, info = run(folder, size=11, samples=10, warmups=2, seed=SEED)
            write(folder, rows, info)
            result = report(folder)
            self.assertEqual(result["controls"], 1)
            self.assertEqual(result["failures"], 0)
            self.assertEqual(info["output_checks"], 40)
            self.assertEqual(info["revisions"], 13)
            self.assertTrue(all(r["reused"] == 10 and r["checked"] == 1 for r in rows))
            text = (folder / "latency.csv").read_text()
            (folder / "latency.csv").write_text(text.replace("timed", "warmup", 1))
            with self.assertRaisesRegex(ValueError, "schedule"):
                report(folder)
