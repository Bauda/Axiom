import unittest
from collections import Counter
from pathlib import Path

from axiom.core import Fault
from axiom.evaluate import run
from axiom.parse import parse


class Exhaustive(unittest.TestCase):
    def test_midpoint(self):
        m = parse(Path("examples/midpoint.ax").read_text().replace("u32", "u8"))
        for d, failures in [
            (m.put("div add lo hi 2"), {"overflow": 16384}),
            (m.put("add div lo 2 div hi 2"), {"postcondition": 8256}),
            (m, {}),
        ]:
            actual = Counter()
            for x in range(256):
                for y in range(x, 256):
                    try:
                        self.assertEqual(run(d, (x, y)), (x + y) // 2)
                    except Fault as e:
                        actual[e.code] += 1
            self.assertEqual(actual, failures)
