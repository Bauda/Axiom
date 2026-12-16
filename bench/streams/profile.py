"""Separate user-mode hardware measurements. Never mix these into latency samples."""

import argparse
import csv
import json
import os
import random
import statistics
import subprocess
import tempfile
from functools import partial
from pathlib import Path

from .build import ARMS, build, run, tools
from .check import command, compare
from .data import DISTRIBUTIONS, PROGRAMS, SEED, SIZES, datasets
from .run import Case, count

HARDWARE = ("cycles", "instructions", "cache_refs", "cache_misses", "branches", "branch_misses")


def inspect(work, app, arm):
    binary = work / app / f"{arm}-kernel"
    sizes = {}
    for line in run(["nm", "-S", "--defined-only", str(binary)]).splitlines():
        fields = line.split()
        if len(fields) == 4 and fields[-1] in (
            "ax_eval",
            "ax_step",
            "ax_owned_step",
            "ax_owned_frame",
            "ax_frame",
            "ax_decimal",
            "ax_utf8",
            "ax_batch",
            "ax_radix",
            "ax_groups",
        ):
            sizes[fields[-1]] = int(fields[1], 16)
    return sizes


def counters(work, case, data, arm, metric, repeat=count):
    repeats = repeat(case, len(data.source))
    cmd = command(work, case.program, arm, case.stage, case.records, repeats, len(data.source))
    cmd[0] = str(work / case.program / (arm + "-diagnose"))
    env = {**os.environ, "AX_COUNTER": str(HARDWARE.index(metric))}
    p = subprocess.run(cmd, env=env, input=data.source, capture_output=True, timeout=60, check=True)
    if p.stdout != data.reply:
        raise RuntimeError(("instrumented output", case, arm, metric))
    _, error, value, enabled, active, allocations = map(int, p.stderr.split())
    valid = not error and active > 0 and active == enabled
    return dict(
        case=case.name,
        arm=arm,
        metric=metric,
        events=repeats * data.count,
        measured=value if valid else "",
        error=error,
        enabled_ns=enabled,
        running_ns=active,
        allocation_calls=allocations,
    )


def collect(work, out, core, rounds, *, by_scalar=False):
    collect_profile(
        work,
        out,
        core,
        rounds,
        SEED,
        PROGRAMS,
        DISTRIBUTIONS,
        SIZES,
        partial(build, by_scalar=by_scalar),
        datasets,
        count,
    )


def collect_profile(work, out, core, rounds, seed, programs, modes, sizes, build_app, load, repeat):
    os.sched_setaffinity(0, {core})
    tools(work)
    rng = random.Random(seed)
    symbols = {}
    with (out / "counters.csv").open("x", encoding="ascii", newline="") as stream:
        writer = None
        for app in programs:
            build_app(work, app, profile=True)
            symbols[app] = {a: inspect(work, app, a) for a in ARMS}
            for mode in modes:
                n = max(sizes[app])
                for kind, data in load(app, n, mode).items():
                    if kind == "process" or (app == "utf8" and kind == "step"):
                        continue
                    case = Case(app, mode, n, kind)
                    for arm in ARMS:
                        compare(work, app, arm, kind, data.source, data.reply, n)
                    for i in range(rounds):
                        for metric in HARDWARE:
                            order = list(ARMS)
                            rng.shuffle(order)
                            for arm in order:
                                observed = counters(work, case, data, arm, metric, repeat)
                                row = {"round": i, **observed}
                                if writer is None:
                                    writer = csv.DictWriter(
                                        stream, fieldnames=row, lineterminator="\n"
                                    )
                                    writer.writeheader()
                                writer.writerow(row)
                    stream.flush()
                    print(case.name, flush=True)
    with (out / "symbols.json").open("x", encoding="ascii", newline="\n") as f:
        json.dump(symbols, f, sort_keys=True, indent=2)
        f.write("\n")


def report(path, *, cases=None):
    if cases is None:
        cases = (
            Case(app, mode, max(SIZES[app]), stage)
            for app in PROGRAMS
            for mode in DISTRIBUTIONS
            for stage in ("frame", "step")
            if app != "utf8" or stage != "step"
        )
    with path.open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    index = {}
    for row in rows:
        key = row["case"], row["arm"], row["metric"], int(row["round"])
        if key in index or int(row["events"]) <= 0:
            raise ValueError("invalid hardware measurements")
        if row["measured"] and (
            int(row["error"])
            or int(row["running_ns"]) <= 0
            or row["running_ns"] != row["enabled_ns"]
        ):
            raise ValueError("unavailable counters")
        index[key] = row
    rounds = sorted(set(k[-1] for k in index))
    if rounds != list(range(len(rounds))) or not rounds:
        raise ValueError("missing rounds")
    result = {}
    for case in cases:
        by_arm = {}
        for arm in ARMS:
            series = {}
            allocations = 0
            for metric in HARDWARE:
                values = []
                for i in rounds:
                    r = index.pop((case.name, arm, metric, i))
                    if r["measured"]:
                        values.append(int(r["measured"]) / int(r["events"]))
                    allocations += int(r["allocation_calls"])
                series[metric] = (
                    round(statistics.median(values), 5) if len(values) == len(rounds) else None
                )
            by_arm[arm] = {**series, "allocation_calls": allocations}
        result[case.name] = by_arm
    if index:
        raise ValueError("foreign counters")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument(
        "--by-scalar", action="store_true", help="match decoding one Unicode scalar at a time"
    )
    parser.add_argument("--core", type=int, default=4)
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    if args.collect:
        if not 1 <= args.rounds <= 100:
            parser.error("rounds outside 1..100")
        args.directory.mkdir(exist_ok=False)
        with tempfile.TemporaryDirectory() as work:
            collect(Path(work), args.directory, args.core, args.rounds, by_scalar=args.by_scalar)
    print(json.dumps(report(args.directory / "counters.csv"), indent=2))


if __name__ == "__main__":
    main()
