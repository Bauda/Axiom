import tempfile
import unittest
from pathlib import Path

from axiom.flow import parse_flow
from axiom.flow_cli import change, read
from axiom.flow_runtime import Machine
from axiom.flow_verify import verify_flow, z
from bench.applications import APPS, line
from bench.verify_apps import first, histories, mutation, replay, source


class Applications(unittest.TestCase):
    def test_histories(self):
        for app in APPS:
            with self.subTest(app=app):
                data, want = histories(app, 500, 81054)
                f = parse_flow(source(app))
                self.assertEqual(parse_flow(f.source()), f)
                self.assertEqual(replay(f, data), want)
                self.assertIsNotNone(first(want, replay(mutation(app), data)))

    def test_retry_expiry_and_stale_clock(self):
        state = Machine(parse_flow(source("kv")))
        for fields, expected in [
            ((1, 9, 10, 14, 0, 10, 15), (0, 1, 0)),
            ((0, 9, 0, 0, 0, 14, 0), (0, 1, 14)),
            ((1, 9, 10, 14, 0, 14, 15), (0, 1, 0)),
            ((0, 9, 0, 0, 0, 15, 0), (1, 1, 0)),
            ((1, 9, 10, 14, 0, 15, 15), (0, 1, 0)),
            ((0, 9, 0, 0, 0, 13, 0), (6, 1, 0)),
            ((3, 9, 20, 99, 1, 16, 0), (1, 1, 0)),
            ((1, 9, 20, 99, 0, 17, 0), (0, 2, 0)),
            ((3, 9, 21, 5, 1, 17, 0), (2, 2, 0)),
            ((3, 9, 21, 5, 2, 17, 0), (0, 3, 0)),
            ((0, 9, 0, 0, 0, 17, 0), (0, 3, 5)),
        ]:
            self.assertEqual(state.apply(line(1, *fields)[:-1]), line(*expected))

    def test_overlap_cancel_reclaim(self):
        state = Machine(parse_flow(source("alerts")))

        def submit(op, now, until=0, gen=1, token=0, mask=0, region=0):
            return state.apply(line(1, op, 11, 45, region, mask, gen, token, now, until)[:-1])

        self.assertEqual(submit(0, 0, mask=5), line(0, 1, 0, 0))
        self.assertEqual(submit(2, 1, 100), line(0, 1, 1, 0))
        self.assertEqual(submit(2, 2, 80, region=2), line(2, 1, 1, 0))
        self.assertEqual(submit(3, 3, 10), line(0, 1, 2, 1))
        self.assertEqual(submit(3, 9, 19), line(5, 1, 2, 1))
        self.assertEqual(submit(3, 10, 19), line(0, 1, 2, 2))
        self.assertEqual(submit(4, 11, token=1), line(5, 1, 2, 2))
        self.assertEqual(submit(1, 12, gen=2), line(0, 2, 0, 0))
        self.assertEqual(submit(0, 13, mask=5, gen=3), line(0, 3, 0, 0))
        self.assertEqual(submit(2, 14, 40, gen=3), line(0, 3, 1, 0))
        self.assertEqual(submit(3, 15, 25, gen=3), line(0, 3, 2, 1))
        self.assertEqual(submit(4, 16, token=1), line(1, 3, 0, 0))
        self.assertEqual(submit(4, 17, token=1, gen=3), line(0, 3, 3, 1))
        self.assertEqual(submit(2, 18, 70, gen=3), line(2, 3, 3, 1))
        self.assertEqual(submit(6, 80, gen=3), line(0, 3, 3, 1))

    @unittest.skipIf(z is None, "solver optional")
    def test_proof_scope(self):
        for app in APPS:
            for f in (parse_flow(source(app)), mutation(app)):
                p = verify_flow(f)
                self.assertEqual(p["status"], "proved", p)

    @unittest.skipIf(z is None, "solver optional")
    def test_policy_change(self):
        f = parse_flow(source("alerts"))
        data, want = histories("alerts", 0, 61043)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "shorter.axf"
            change(f, "exhausted", "when", "op != 4 and tries >= 3", path)
            revised = read(path)
            self.assertEqual(revised.interface, f.interface)
            self.assertNotEqual(revised.identity, f.identity)
            self.assertEqual(replay(f, data), want)
            actual = replay(revised, data)
            at = first(want, actual)
            self.assertEqual(actual.splitlines()[at - 1], b"6\t3\t2\t3")
