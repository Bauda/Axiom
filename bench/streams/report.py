"""Recompute paired estimates over complete randomized rounds."""

import argparse
import csv
import json
import math
import random
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from eval.analysis import percentile

from .build import ARMS
from .data import PROGRAMS, SEED
from .run import METRICS, count, designs, schedule


@dataclass(frozen=True)
class Layout:
    study: str
    seed: int
    programs: tuple
    stages: tuple
    designs: Callable
    count: Callable
    arms: tuple = ARMS


STREAM = Layout(
    "stream-release-1", SEED, PROGRAMS, ("step", "frame", "process", "rss"), designs, count
)


def table(info, rows, *, layout=STREAM):
    rounds = info["samples"]
    arms = tuple(info["arms"])
    if (
        info["study"] != layout.study
        or info["seed"] != layout.seed
        or type(rounds) is not int
        or not 1 <= rounds <= 1000
        or arms != layout.arms
    ):
        raise ValueError("unrecognized schedule")
    cases = list(layout.designs())
    if set(info["inputs"]) != {case.name for case in cases}:
        raise ValueError("missing fixture")
    for case in cases:
        options = info["inputs"][case.name]
        if (
            options["bytes"] <= 0
            or options["reply_bytes"] <= 0
            or options["repeats"] != layout.count(case, options["bytes"])
        ):
            raise ValueError("invalid repeat count")
        for field in ("in_sha256", "out_sha256"):
            if len(bytes.fromhex(options[field])) != 32:
                raise ValueError("missing fixture digest")
        if case.stage == "kernel":
            process = case.name.removesuffix("kernel") + "process"
            if (
                options["out_sha256"] != info["inputs"][process]["out_sha256"]
                or options["in_sha256"] != info["inputs"][process]["in_sha256"]
            ):
                raise ValueError("kernel and process disagree")
        if case.stage == "step":
            frame = case.name.removesuffix("step") + "frame"
            if options["out_sha256"] != info["inputs"][frame]["out_sha256"]:
                raise ValueError("frame and step disagree")
    values = {}
    for expected, r in zip(
        schedule(arms, rounds, seed=layout.seed, generate=layout.designs), rows, strict=True
    ):
        i, case, position, arm = expected
        if (i, case.name, position, arm) != (
            int(r["round"]),
            r["case"],
            int(r["position"]),
            r["arm"],
        ) or int(r["elapsed_ns"]) <= 0:
            raise ValueError("unpaired measurement")
        if case.stage == "process":
            if any(int(r[k]) < 0 for k in METRICS) or int(r["rss_kib"]) == 0:
                raise ValueError("missing process counters")
        elif any(r[k] != "" for k in METRICS):
            raise ValueError("process counters on kernel")
        values[i, case.name, arm] = r
    return values


def interval(logs, draws):
    samples = [math.exp(sum(logs[i] for i in draw) / len(draw)) for draw in draws]
    return [
        round(x, 5)
        for x in (
            math.exp(statistics.mean(logs)),
            percentile(samples, 0.025),
            percentile(samples, 0.975),
            math.exp(statistics.median(logs)),
            math.exp(percentile(logs, 0.95)),
        )
    ]


def compare_arms(values, layout, rounds, draws, first, other):
    ratios = {}
    for stage in layout.stages:
        metric = "rss_kib" if stage == "rss" else "elapsed_ns"
        logs = {}
        for case in layout.designs():
            if case.stage != ("process" if stage == "rss" else stage):
                continue
            logs[case.name] = [
                math.log(
                    int(values[i, case.name, first][metric])
                    / int(values[i, case.name, other][metric])
                )
                for i in range(rounds)
            ]
        groups = {"geomean": list(logs.values())}
        for program in layout.programs:
            matching = [v for k, v in logs.items() if k.startswith(program + "-")]
            if matching:
                groups[program] = matching
        for key, group in groups.items():
            logs[key] = [statistics.mean(row) for row in zip(*group, strict=True)]
        ratios[stage] = {key: interval(log, draws) for key, log in logs.items()}
    return ratios


def summarize(info, rows, *, replicates=5000, layout=STREAM):
    values = table(info, rows, layout=layout)
    rounds = info["samples"]
    rng = random.Random(layout.seed)
    draws = [rng.choices(range(rounds), k=rounds) for _ in range(replicates)]
    result = {
        "version": info["version"],
        "rounds": rounds,
        "eligible_round_count": rounds >= 20,
        "absolute": {},
        "paired": {},
    }
    for case in layout.designs():
        spec = info["inputs"][case.name]
        result["absolute"][case.name] = item = {}
        for arm in info["arms"]:
            observations = [values[i, case.name, arm] for i in range(rounds)]
            times = [int(r["elapsed_ns"]) / spec["repeats"] for r in observations]
            med = statistics.median(times)
            metrics = {
                "median_ms": round(med / 1e6, 6),
                "p95_ms": round(percentile(times, 0.95) / 1e6, 6),
                "median_ns_per_event": round(med / case.records, 4),
                "million_events_s": round(1000 * case.records / med, 5),
                "mib_s": round(spec["bytes"] * 1e9 / med / 2**20, 4),
            }
            if case.stage == "process":
                rss = [int(r["rss_kib"]) for r in observations]
                metrics.update(
                    median_kib=statistics.median(rss),
                    peak_kib=max(rss),
                    involuntary=sum(int(r["involuntary"]) for r in observations),
                    major_faults=sum(int(r["major"]) for r in observations),
                )
            item[arm] = metrics
    for other in info["arms"][1:]:
        result["paired"][other] = compare_arms(values, layout, rounds, draws, "axiom", other)
    return result


def report(directory, *, layout=STREAM):
    info = json.loads((directory / "builds.json").read_bytes())
    with (directory / "samples.csv").open("r", encoding="ascii", newline="") as f:
        return summarize(info, csv.DictReader(f), layout=layout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.directory), indent=2))


if __name__ == "__main__":
    main()
