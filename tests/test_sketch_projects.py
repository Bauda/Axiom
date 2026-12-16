"""A separate search control and a static admission contract for study 056."""

import json
import random
import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch

from eval.rewire.public import rows
from eval.sketches import enumerator
from eval.sketches.admission import tables
from eval.sketches.paths import ADMITTED, PUBLIC
from eval.sketches.prepare import sample


def input_card():
    return dict(
        params=[["x", "u8"], ["ok", "bool"]],
        result="u8",
        limits=[4, None],
        examples=[([0, False], 0), ([2, True], 3)],
        signatures={"next": [["u8"], "u8"], "keep": [["u8", "bool"], "u8"]},
    )


def library():
    return SimpleNamespace(next=lambda x: x + 1, keep=lambda x, b: x if b else 0)


class ConventionalMenus(unittest.TestCase):
    def test_isolated_input_excludes_implementations_and_answers(self):
        t = input_card()
        a = sample(t)
        self.assertEqual(
            a, sample({**t, "id": "another", "request": "ignore", "old": "nothing", "hidden": [99]})
        )
        self.assertEqual(a["points"][:2], [(0, False), (2, True)])
        self.assertEqual(len(set(a["points"])), 10)
        self.assertEqual(set(a), {"params", "result", "signatures", "points", "answers"})
        self.assertEqual(a["answers"], [0, 3])
        self.assertEqual(
            enumerator.choices(a, library())["options"][0],
            dict(choice=1, expression="api.keep(api.next(x), ok)"),
        )

    def test_sample_is_local_and_bounded(self):
        t = {**input_card(), "limits": [255, None]}
        before = random.getstate()
        a = sample(t)
        self.assertEqual(len(set(a["points"])), 20)
        self.assertEqual(before, random.getstate())
        self.assertEqual(sample(t), a)

    def test_types_and_bounds_fail_loudly(self):
        for bad in (True, 256, -1, 0.5):
            control = library()
            control.next = lambda x, value=bad: value
            with self.assertRaisesRegex(ValueError, "invalid library"):
                enumerator.choices(sample(input_card()), control)

    def test_search_caps(self):
        data = sample(input_card())
        for limit, reason in [("MAX_TERMS", "terms"), ("MAX_VALUES", "values")]:
            with patch.object(enumerator, limit, 1):
                result = enumerator.choices(data, library())
                self.assertEqual(result["stop"], reason)
                self.assertFalse(result["options"])
        with patch.object(enumerator, "OPTIONS", 1):
            self.assertEqual(enumerator.choices(data, library())["stop"], "menu")


class Admission(unittest.TestCase):
    def test_all_new_and_distinct(self):
        tasks = rows(PUBLIC)
        self.assertEqual(len(tasks), 40)
        self.assertEqual(sorted(Counter(t["family"] for t in tasks.values()).values()), 5 * [8])
        self.assertEqual(sorted(Counter(t["app"] for t in tasks.values()).values()), 20 * [2])
        self.assertFalse(set(tasks) & set(rows()))
        expected = tables(tasks, ADMITTED)
        for k, t in tasks.items():
            xs, old, required = expected[k]
            first = xs.index(tuple(t["examples"][0][0]))
            self.assertNotEqual(old[first], required[first])
            self.assertEqual(len(t["examples"]), 2)
            self.assertEqual(len(set(xs)), len(required))

    def test_reject_modified_example(self):
        tasks = json.loads(json.dumps(rows(PUBLIC)))
        next(iter(tasks.values()))["examples"][0][1] = "?"
        with self.assertRaisesRegex(ValueError, "changed task"):
            tables(tasks, ADMITTED)
