"""Exercise decimal return-code precedence and the trial decision rule."""

import unittest

from axiom.flow_runtime import Rejected, decode
from axiom.native import llvm
from axiom.verify import z
from bench.streams.decimal import compile_variant
from bench.streams.decimal_check import canonical, layout, reference
from bench.streams.decimal_report import TARGET, decision
from bench.streams.decimal_run import STUDY
from bench.streams.run import designs, schedule


class Cases(unittest.TestCase):
    def test_bad_field_order(self):
        flow = layout(0)
        for raw, expected in [
            (b"7\t4294967296\t5\t0", 12),
            (b"7\t4294967296", 10),
            (b"9\t4294967296", 11),
            (b"7\t2\t256\t1", 12),
            (b"7\t2\t256", 10),
            (b"7\t2\t3\t2", 12),
            (b"7\t2\t3\t2\t", 10),
            (b"7\t2\t3\t01", 10),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(reference(flow, raw), (expected, None))
                with self.assertRaises(Rejected) as cm:
                    decode(flow, raw)
                self.assertEqual(cm.exception.status, expected)
        for i in range(4):
            flow = layout(i)
            self.assertEqual(
                reference(flow, b"\t".join(canonical(flow))), (0, (4294967295, 255, 1))
            )

    @unittest.skipIf(llvm is None or z is None, "native optional")
    def test_prototype_is_local(self):
        from axiom import flow_codec

        flow = layout(0)
        original = flow_codec.Decimal
        for arm in ("inline", "single", "axiom"):
            obj = compile_variant(flow, arm)
            self.assertIs(flow_codec.Decimal, original)
            if arm == "inline":
                self.assertNotIn("@ax_decimal(", obj.optimized_ir)
            self.assertNotIn("@ax_one_digit(", obj.optimized_ir)
            self.assertGreater(len(obj.code), 0)


class Decisions(unittest.TestCase):
    def test_balance(self):
        samples = list(schedule(STUDY.arms, 32, seed=STUDY.seed))
        self.assertEqual(7040, len(samples))
        self.assertEqual(44, len(list(designs())))
        self.assertEqual(len(STUDY.arms), 5)

    def test_incumbent_losses_and_tie(self):
        def ratios():
            out = {stage: {"geomean": [1] * 5} for stage in STUDY.stages}
            out["frame"]["alerts"] = [0.94, 0.93, 0.95]
            out["frame"][TARGET] = [1.01] * 5
            return out

        pairs = {
            key: ratios()
            for key in (
                "inline/axiom",
                "single/axiom",
                "inline/matched",
                "single/matched",
                "single/inline",
            )
        }
        self.assertEqual(decision(pairs)["candidate"], "single")
        pairs["single/inline"]["frame"]["alerts"] = [0.99, 0.97, 1.01]
        self.assertEqual(decision(pairs)["candidate"], "inline")
        pairs["inline/axiom"]["frame"]["other-frame"] = [1.11] * 5
        self.assertEqual(decision(pairs)["candidate"], "single")
        pairs["single/axiom"]["frame"]["alerts"] = [0.92, 0.90, 1.01]
        self.assertIsNone(decision(pairs)["candidate"])
