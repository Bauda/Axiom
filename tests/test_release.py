"""Measurements require all paired arms, every setting and the expected build."""

import csv
import json
import math
import unittest
from pathlib import Path
from unittest.mock import patch

from bench.release import (
    BATCH,
    SCALAR,
    SIZES,
    STREAM,
    check_symbols,
    joint,
    pair,
    reduce_stage,
    run_suite,
    validate,
)
from bench.scalars.run import count, datasets
from bench.streams.report import table


class Comparable(unittest.TestCase):
    def test_equal_weight_per_setting_and_paired_draws(self):
        groups = {k: {k + str(i): [0.0] * 6 for i in range(n)} for k, n in SIZES.items()}
        for name in groups["stream"]:
            groups["stream"][name] = [math.log(2)] * 6
        got = joint(groups, draws=20)
        expected = round(2 ** (16 / 56), 5)
        self.assertEqual(
            (got["settings"], got["ratio"], got["low"], got["high"]),
            (56, expected, expected, expected),
        )
        self.assertEqual(len(got["slow"]), 16)
        # Shared rounds cancel opposite changes. Independent resampling of cases would not.
        groups["scalar"]["scalar0"] = [-4.0, 4.0] * 3
        groups["scalar"]["scalar1"] = [4.0, -4.0] * 3
        self.assertEqual(got["low"], joint(groups, draws=50)["low"])
        del groups["batch"]["batch0"]
        with self.assertRaises(ValueError):
            joint(groups, draws=10)

    def test_known_individual_results_and_wrong_toolchain(self):
        for suffix, layout, expected in [
            ("027-scalar", STREAM, 1.06179),
            ("028-opt", BATCH, 0.98457),
        ]:
            root = Path("research") / suffix
            info = json.loads((root / "builds.json").read_bytes())
            with (root / "samples.csv").open(newline="", encoding="ascii") as f:
                rows = list(csv.DictReader(f))
            values = table(info, rows, layout=layout)
            values = reduce_stage(values, layout, 40, "kernel", "matched")
            group = "stream" if layout == STREAM else "batch"
            self.assertEqual(joint({group: values}, draws=50)["ratio"], expected)
            validate(info, layout, info["cpu_index"], 40, info["version"])
            sizes = json.loads((root / "symbols.json").read_bytes())
            check_symbols(sizes, layout)
            sizes[layout.programs[0]]["matched"] = {}
            with self.assertRaises(ValueError):
                check_symbols(sizes, layout)
            with self.assertRaisesRegex(ValueError, "fixture"):
                validate(dict(info, inputs={}), layout, info["cpu_index"], 40, info["version"])
            info["rust"] = "unknown"
            with self.assertRaises(ValueError):
                validate(info, layout, info["cpu_index"], 40, info["version"])

    def test_production_entry_receives_the_same_input(self):
        items = list(SCALAR.designs())
        self.assertEqual(len(items), 40)
        self.assertEqual(len({c.name for c in items}), 40)
        for c in items:
            self.assertEqual(count(c, 0), 1 if c.stage == "process" else (2**22) // c.records)
        data = datasets("midpoint", 128, "edge")
        self.assertEqual(data["process"], data["kernel"])
        self.assertIn(b"!3\n", data["process"].reply)
        self.assertEqual(len(data["kernel"].reply.splitlines()), 128)

    def test_replica_rejects_mixed_builds_or_reuse(self):
        def campaign(reverse):
            order = ["scalar", "stream", "batch"]
            return dict(
                compiler="dev",
                rounds=40,
                revision="a" * 40,
                order=order[::-1] if reverse else order,
                toolchain=("llvm20", "cc", "ld"),
                core=4,
                suites={
                    k: dict(
                        samples="b" if reverse else "a",
                        programs=[k],
                        inputs=k,
                        width_flags=["noisy"] if k == "stream" and reverse else [],
                    )
                    for k in order
                },
            )

        a, b = campaign(False), campaign(True)
        self.assertEqual(pair(a, b)["extend"], ["stream"])
        for k, text in [
            ("revision", "b" * 40),
            ("compiler", "other"),
            ("core", 3),
            ("toolchain", ("other",)),
            ("rounds", 80),
            ("order", a["order"]),
        ]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                pair(a, {**b, k: text})
        for k, text in [("samples", "a"), ("inputs", "other"), ("programs", [])]:
            bad = campaign(True)
            bad["suites"]["scalar"][k] = text
            with self.subTest(field=k), self.assertRaises(ValueError):
                pair(a, bad)

    def test_driver_commands(self):
        for group, module in (
            ("scalar", "bench.scalars.run"),
            ("batch", "bench.batches.run"),
            ("stream", "bench.streams.run"),
        ):
            with patch("bench.release.subprocess.run") as invoke:
                run_suite(Path("campaign"), group, 2, 40)
                cmd = invoke.call_args.args[0]
                self.assertEqual(cmd[2], module)
                self.assertEqual("--by-scalar" in cmd, group == "stream")
                self.assertEqual("run" in cmd, group != "stream")
                self.assertEqual(cmd[cmd.index("--samples") + 1], "40")
