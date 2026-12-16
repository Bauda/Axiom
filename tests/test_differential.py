"""Portable external scalar judge, including deliberate failures."""

import unittest
from unittest.mock import patch

from axiom.native import llvm
from axiom.parse import parse
from axiom.verify import z
from bench.differential import separate


@unittest.skipUnless(llvm and z, "install native and verify extras")
class LinkedScalars(unittest.TestCase):
    def test_return_and_status(self):
        signed = parse("def lo x:i64 y:i64 -> i64 effects pure pre le x y body min x y")
        byte = parse("def same x:u8 y:u8 -> bool effects pure body eq x y")
        rows = [
            [(-(2**63), 2**63 - 1), (2**63 - 1, 2**63 - 1), (4, 1)],
            [(-1, 5), (256, 0), (255, 255), (3, 2)],
        ]
        self.assertIsNone(separate([signed, byte], rows, [(3, "simplify")]))

    def test_disagreement_is_reducible(self):
        d = parse("def first x:u8 y:u8 -> u8 effects pure body x")
        mode = (0, "guarded")
        with patch("bench.differential.expected", return_value=(0, 8)):
            mismatch = separate([d], [[(7, 8)]], [mode])
        self.assertEqual(mismatch, (0, mode, (7, 8), (0, 8), (0, 7)))
