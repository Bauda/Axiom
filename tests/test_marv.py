"""Offline checks for the external policy control. No toolchain or network needed."""

import contextlib
import csv
import io
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from eval.marv.build import compiler, product
from eval.marv.check import audit, replacement
from eval.marv.policy import program, slot
from eval.policies.apps import APPS, credits
from eval.sandbox import Unavailable


class MarvControls(unittest.TestCase):
    def test_scoped_replacement(self):
        for app in APPS:
            flow = app.flow()
            old = program(flow).splitlines()
            for change in app.changes:
                answer = replacement(flow, change)
                new = program(flow, answer).splitlines()
                changed = [b for a, b in zip(old, new, strict=True) if a != b]
                self.assertEqual(len(changed), 1)
                self.assertTrue(changed[0].endswith("// " + change.rule))

    def test_rejects_foreign_actions_and_escapes(self):
        flow = credits.flow()
        self.assertTrue(slot("not locked and op == 0", ("locked", "op")))
        for bad in (
            "",
            "value",
            "locked // op",
            "op == 0) {",
            "locked\n",
            "(op",
            ")(",
            "op /* */",
            "step(op)",
            "!" * 2049,
            "(" * 65 + ")" * 65,
        ):
            self.assertFalse(slot(bad, ("locked", "op")), bad)
        for label in ("unknown", "debit"):
            with self.assertRaises(ValueError):
                program(flow, (label, "true"))
        with self.assertRaises(ValueError):
            program(replace(flow, rules=flow.rules[-1:]))

    def test_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "compiler"
            fake.touch()
            with patch.dict(os.environ, MARV=str(fake)), self.assertRaises(Unavailable):
                compiler()
            with self.assertRaises(Unavailable):
                product(fake)

    def test_results_bound_to_initial_gate(self):
        path = Path(__file__).resolve().parents[1] / "research/030-marv.csv"
        with path.open(encoding="ascii") as f:
            rows = list(csv.DictReader(f))
        with contextlib.redirect_stdout(io.StringIO()):
            audit(rows)
        for bad in (rows[1:], [*rows, rows[0]], [dict(rows[0], observed="0" * 64), *rows[1:]]):
            with self.assertRaises(ValueError):
                audit(bad)
