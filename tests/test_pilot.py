import unittest
from collections import Counter

from eval.pilot import ARMS, generate_request, make_plan
from eval.pilot_tasks import GRADERS, catalog, definition, vectors


class Pilot(unittest.TestCase):
    def test_inventory(self):
        items = catalog()
        self.assertEqual(len(items), 40)
        self.assertEqual(len(GRADERS), 40)
        self.assertEqual(sum(bool(t[4]) for t in items), 20)
        self.assertEqual(list(Counter(t[1] for t in items).values()), [8] * 5)
        cells = make_plan()
        self.assertEqual(len({r["id"] for r in cells}), 200)
        self.assertEqual(cells, make_plan())
        self.assertEqual(Counter(r["arm"] for r in cells), dict.fromkeys(ARMS, 40))
        for t in items:
            self.assertEqual(
                generate_request(t, "prefix")["messages"],
                generate_request(t, "grammar")["messages"],
            )
            self.assertIsNotNone(generate_request(t, "grammar")["grammar"])

    def test_oracles(self):
        count = 0
        for item in catalog():
            d = definition(item)
            cases = vectors(item)
            count += len(cases)
            for inputs in cases:
                y = GRADERS[d.name](*inputs)
                self.assertIs(type(y), bool if d.ret == "bool" else int)
                self.assertTrue(0 <= y < 2**32)
        self.assertEqual(count, 62246)
        for task, args, expected in [
            ("majority", (6, 2, 1), True),
            ("window", (0, 20, 7), True),
            ("window", (7, 20, 7), False),
            ("shift", (2**32 - 1, 2**32 - 1, False), 6),
            ("passmark", (0, 0), False),
            ("retryable", (600,), False),
            ("byte_pair", (255, 255), 65535),
            ("postage", (750,), 7),
            ("postage", (751,), 9),
            ("decimal_step", (429496729, 6), 429496729),
            ("leap", (1900,), False),
            ("leap", (2000,), True),
            ("triangle", (2**32 - 1,) * 3, True),
            ("align", (2**32 - 1,), 0),
            ("snap", (25,), 20),
        ]:
            self.assertEqual(GRADERS[task](*args), expected)
