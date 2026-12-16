"""Check sensitivity of the 028 duplicate-heavy kernel to the timing window."""

import argparse
import csv
import json
import math
import os
import random
import statistics
import tempfile
from pathlib import Path

from ..streams.build import ARMS, tools
from ..streams.check import sha
from ..streams.report import interval
from ..streams.run import Case, measure, schedule
from .build import build
from .data import datasets

SEED = 284571
ROUNDS = 40
WINDOWS = (1, 16)
CASE = Case("order", "local", 524288, "kernel")


def design():
    return schedule(ARMS, ROUNDS, seed=SEED, generate=lambda: WINDOWS)


def collect(path, core):
    os.sched_setaffinity(0, {core})
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        tools(root)
        programs = build(root, "order")["arms"]
        data = datasets("order", CASE.records, "local")["kernel"]
        (root / CASE.name).write_bytes(data.source)
        result = {
            "bytes": len(data.source),
            "in_sha256": sha(data.source),
            "out_sha256": sha(data.reply),
            "reply_bytes": len(data.reply),
        }
        for arm in ARMS:
            for n in WINDOWS:
                measure(root, CASE, arm, dict(result, repeats=n))
        with path.open("x", encoding="ascii", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(
                ("round", "repeats", "position", "arm", "elapsed_ns", "program", "source", "reply")
            )
            for k, n, pos, arm in design():
                sample = measure(root, CASE, arm, dict(result, repeats=n))
                writer.writerow(
                    (
                        k,
                        n,
                        pos,
                        arm,
                        sample["elapsed_ns"],
                        programs[arm]["programs"]["kernel"]["sha256"],
                        result["in_sha256"],
                        result["out_sha256"],
                    )
                )


def summarize(rows, reference):
    samples = {n: {arm: [] for arm in ARMS} for n in WINDOWS}
    same = True
    hashes = {}
    for row, (k, n, pos, arm) in zip(rows, design(), strict=True):
        if (
            row["arm"] != arm
            or int(row["round"]) != k
            or int(row["repeats"]) != n
            or int(row["position"]) != pos
            or int(row["elapsed_ns"]) <= 0
        ):
            raise ValueError("schedule or timer")
        info = reference["inputs"][CASE.name]
        if (
            row["source"] != info["in_sha256"]
            or row["reply"] != info["out_sha256"]
            or len(bytes.fromhex(row["program"])) != 32
            or hashes.setdefault(arm, row["program"]) != row["program"]
        ):
            raise ValueError("different workload or changing binary")
        same &= (
            row["program"]
            == reference["builds"]["order"]["arms"][arm]["programs"]["kernel"]["sha256"]
        )
        samples[n][arm].append(int(row["elapsed_ns"]) / n)
    rng = random.Random(SEED)
    draws = [rng.choices(range(ROUNDS), k=ROUNDS) for _ in range(5000)]
    result = {"kernels_identical_to_028": same}
    for n, table in samples.items():
        result[n] = {
            "median_ms": {
                arm: round(statistics.median(items) / 1e6, 5) for arm, items in table.items()
            }
        }
        for arm in ("matched", "idiomatic"):
            logs = [math.log(x / y) for x, y in zip(table["axiom"], table[arm], strict=True)]
            result[n][arm] = interval(logs, draws)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--core", type=int, default=4)
    args = parser.parse_args()
    if args.collect:
        collect(args.path, args.core)
    reference = json.loads(Path("research/028-opt/builds.json").read_bytes())
    with args.path.open(encoding="ascii") as f:
        print(json.dumps(summarize(csv.DictReader(f), reference), indent=2))


if __name__ == "__main__":
    main()
