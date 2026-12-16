"""One revision, three paired workload suites and one application-weighted estimate."""

import argparse
import csv
import hashlib
import json
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

from axiom import VERSION
from eval.analysis import percentile

from .batches.run import LAYOUT as BATCH
from .scalars.run import LAYOUT as SCALAR
from .scalars.run import RUST
from .streams.build import ARMS, CFLAGS, LFLAGS, RFLAGS
from .streams.report import STREAM, report, table
from .tables import render, replications

SUITES = {"scalar": SCALAR, "stream": STREAM, "batch": BATCH}
SEED = 360613
RATIOS = ("kernel", "process", "rss")
SIZES = {"scalar": 20, "stream": 16, "batch": 20}
CONTROLS = ARMS[1:]
# SHA-256 of the full case metadata including encoded inputs, independent
# replies, repetition counts and byte sizes, recorded before timing.
INPUTS = {
    SCALAR: "2f41a7d2cf49548b57aef474b9dd832c4b4bbda7fb31f856a84facada3e28546",
    STREAM: "ec84007df23c108658fd769c3d1314f26f90d001a500c573864de8742fee3d08",
    BATCH: "40f210d828687978314d5cff8cb04312093c68f1845f8fce98d4922f33f66b00",
}


def path(prefix, suffix):
    return prefix.with_name(prefix.name + "-" + suffix)


def revision():
    def git(*args):
        return subprocess.check_output(["git", *args], text=True).strip()

    if git("status", "--porcelain"):
        raise ValueError("use a clean checkout")
    return git("rev-parse", "HEAD")


def fingerprint(folder):
    files = ("samples.csv", "builds.json", "symbols.json", "counters.csv")
    return {f: hashlib.sha256((folder / f).read_bytes()).hexdigest() for f in files}


def run_suite(prefix, group, core, rounds):
    folder = path(prefix, group)
    cpu = ["--core", str(core)]
    count = ["--samples", str(rounds)]
    module = "bench." + group + "s."
    if group == "batch":
        module = "bench.batches."
    measure = [module + "run", *([] if group == "stream" else ["run"]), str(folder), *cpu, *count]
    if group == "stream":
        measure.append("--by-scalar")
    print("Release measurements", group, flush=True)
    subprocess.run([sys.executable, "-m", *measure], check=True)


def profile_suite(prefix, group, core):
    folder = path(prefix, group)
    cpu = ["--core", str(core)]
    with tempfile.TemporaryDirectory() as work:
        out = Path(work) / "profile"
        if group == "stream":
            args = ["bench.streams.profile", str(out), "--collect", "--by-scalar"]
        else:
            module = "bench.batches.run" if group == "batch" else "bench.scalars.run"
            args = [module, "profile", str(out)]
        subprocess.run([sys.executable, "-m", *args, *cpu], check=True)
        for f in ("counters.csv", "symbols.json"):
            shutil.copyfile(out / f, folder / f)
    (folder / "README.md").write_bytes(render(folder).encode())


def capture(prefix, core, reverse, only):
    if core not in os.sched_getaffinity(0):
        raise ValueError("unavailable core")
    os.sched_setaffinity(0, {core})
    source = revision()
    order = [only] if only else list(SUITES)
    if reverse:
        order.reverse()
    rounds = 80 if only else 40
    record = path(prefix, "index.json")
    if record.exists() or any(path(prefix, k).exists() for k in order):
        raise ValueError("use a fresh name")
    for group in order:
        run_suite(prefix, group, core, rounds)
    for group in order:
        profile_suite(prefix, group, core)
    if revision() != source:
        raise ValueError("checkout changed")
    index = dict(
        revision=source,
        compiler=VERSION,
        rounds=rounds,
        core=core,
        order=order,
        files={g: fingerprint(path(prefix, g)) for g in order},
    )
    with record.open("x", encoding="ascii", newline="\n") as f:
        json.dump(index, f, indent=2, sort_keys=True)
        f.write("\n")


def validate(info, layout, core, rounds, version):
    if (
        info["cpu_index"] != core
        or info["version"] != version
        or info["samples"] != rounds
        or set(info["builds"]) != set(layout.programs)
        or set(info["preflight"]) != set(layout.programs)
        or info["llvm"] != [20, 1, 8]
        or not info["rust"].startswith("rustc 1.90.0 ")
        or info["rustflags"] != (RUST if layout == SCALAR else RFLAGS)
        or info["cflags"] != CFLAGS
        or info["ldflags"] != LFLAGS
    ):
        raise ValueError("build or scheduling mismatch")
    fixtures = json.dumps(info["inputs"], sort_keys=True).encode()
    if hashlib.sha256(fixtures).hexdigest() != INPUTS[layout]:
        raise ValueError("fixture changes")
    for name in layout.programs:
        config = info["builds"][name]
        checks = info["preflight"][name]
        if layout == STREAM:
            if (
                checks["app"] != name
                or checks["boundary_per_arm"] <= 0
                or checks["records_per_arm"] != 3072
                or len(checks["digests"]) != 6
                or any(len(bytes.fromhex(value)) != 32 for value in checks["digests"].values())
            ):
                raise ValueError("missing stream cross-checks")
        elif checks != (18 if layout == SCALAR else 30):
            raise ValueError("missing invalid-input checks")
        if set(config["arms"]) != set(ARMS) or not re.fullmatch("[0-9a-f]{64}", config["identity"]):
            raise ValueError("program inventory")
        if layout == STREAM and (
            config["matched_decoder"] != "by_scalar" or config["state"] != "owned"
        ):
            raise ValueError("wrong stream configuration")
        for arm in ARMS:
            binaries = config["arms"][arm]["programs"]
            if set(binaries) != {"kernel", "stdio"} or any(
                b["bytes"] <= 0 or len(bytes.fromhex(b["sha256"])) != 32 for b in binaries.values()
            ):
                raise ValueError("executable inventory")


def check_symbols(symbols, layout):
    if set(symbols) != set(layout.programs):
        raise ValueError("incomplete profile")
    for obj in symbols.values():
        if set(obj) != set(ARMS):
            raise ValueError("incomplete profile")
        for arm, sizes in obj.items():
            required = {
                SCALAR: {"ax_eval"},
                STREAM: {"ax_owned_step", "ax_owned_frame"}
                if arm == "axiom"
                else {"ax_step", "ax_frame"},
                BATCH: {"ax_batch"},
            }[layout]
            if not required.issubset(sizes) or any(
                type(value) is not int or value < 1 for value in sizes.values()
            ):
                raise ValueError("missing entry point or symbol size")


def reduce_stage(values, layout, rounds, metric, baseline):
    stage = ("frame" if layout == STREAM else "kernel") if metric == "kernel" else "process"
    keys = [c.name for c in layout.designs() if c.stage == stage]
    field = "rss_kib" if metric == "rss" else "elapsed_ns"
    logs = {
        k: [
            math.log(int(values[i, k, "axiom"][field]) / int(values[i, k, baseline][field]))
            for i in range(rounds)
        ]
        for k in keys
    }
    return logs


def joint(groups, *, draws=10000):
    """Resample complete paired rounds within each of the fixed suites."""
    rng = random.Random(SEED)
    by_round = {}
    weights = {}
    cases = {}
    for group, logs in groups.items():
        if len(logs) != SIZES[group] or cases.keys() & logs.keys():
            raise ValueError("incomplete or duplicated workloads")
        cases.update(logs)
        weights[group] = len(logs)
        by_round[group] = [sum(row) for row in zip(*logs.values(), strict=True)]
    scale = sum(weights.values())
    samples = [
        math.exp(
            sum(
                statistics.fmean(rng.choices(series, k=len(series))) for series in by_round.values()
            )
            / scale
        )
        for _ in range(draws)
    ]
    means = {k: statistics.fmean(s) for k, s in cases.items()}
    worst = max(means, key=means.get)
    return dict(
        settings=scale,
        ratio=round(math.exp(statistics.fmean(means.values())), 5),
        low=round(percentile(samples, 0.025), 5),
        high=round(percentile(samples, 0.975), 5),
        worst=worst,
        maximum=round(math.exp(means[worst]), 5),
        slow={k: round(math.exp(v), 5) for k, v in means.items() if math.exp(v) > 1.25},
    )


def audit(prefix):
    index = json.loads(path(prefix, "index.json").read_bytes())
    rounds = index["rounds"]
    order = index["order"]
    if (
        rounds not in (40, 80)
        or not re.fullmatch("[0-9a-f]{40}", index["revision"])
        or (rounds == 40 and order not in (list(SUITES), list(reversed(SUITES))))
        or (rounds == 80 and (len(order) != 1 or order[0] not in SUITES))
        or set(index["files"]) != set(order)
    ):
        raise ValueError("campaign identity")
    tables = {}
    env = set()
    trials = {}
    for group, layout in SUITES.items():
        if group not in order:
            continue
        folder = path(prefix, group)
        if fingerprint(folder) != index["files"][group]:
            raise ValueError("observation files changed")
        info = json.loads((folder / "builds.json").read_bytes())
        validate(info, layout, index["core"], rounds, index["compiler"])
        check_symbols(json.loads((folder / "symbols.json").read_bytes()), layout)
        env.add((info["rust"], info["cc"], info["linker"]))
        with (folder / "samples.csv").open("r", encoding="ascii", newline="") as f:
            tables[group] = table(info, csv.DictReader(f), layout=layout)
        summary = report(folder, layout=layout)
        trials[group] = {
            "width_flags": list(replications(summary)),
            "above_1_25": [
                (arm, stage, case, values[:3])
                for arm, stages in summary["paired"].items()
                for stage, cases in stages.items()
                for case, values in cases.items()
                if "-" in case and values[0] > 1.25
            ],
            "inputs": INPUTS[layout],
            "samples": index["files"][group]["samples.csv"],
            "programs": {p: b["identity"] for p, b in info["builds"].items()},
        }
        if render(folder, summary=summary).encode() != (folder / "README.md").read_bytes():
            raise ValueError("stale comparison table")
    if len(env) != 1:
        raise ValueError("mixed toolchains")
    return dict(
        revision=index["revision"],
        compiler=index["compiler"],
        core=index["core"],
        order=order,
        toolchain=env.pop(),
        suites=trials,
        rounds=rounds,
        observations=sum(map(len, tables.values())),
        estimates={
            arm: {
                metric: joint(
                    {k: reduce_stage(v, SUITES[k], rounds, metric, arm) for k, v in tables.items()}
                )
                for metric in RATIOS
            }
            for arm in CONTROLS
        },
    )


def pair(first, second):
    if (
        first["order"] != list(SUITES)
        or second["order"] != list(reversed(SUITES))
        or first["rounds"] != 40
        or second["rounds"] != 40
        or any(first[k] != second[k] for k in ("revision", "compiler", "core", "toolchain"))
    ):
        raise ValueError("use the same revision, core, toolchain and opposite suite orders")
    extend = []
    for group in SUITES:
        a, b = first["suites"][group], second["suites"][group]
        if a["samples"] == b["samples"] or any(a[k] != b[k] for k in ("inputs", "programs")):
            raise ValueError("repeated observations or changed workload")
        if b["width_flags"]:
            extend.append(group)
    return dict(first=first, second=second, extend=extend)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("op", choices=("run", "check"))
    parser.add_argument("prefix", type=Path)
    parser.add_argument("--core", type=int, default=4)
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--extend", choices=list(SUITES))
    parser.add_argument("--repeat", type=Path, help="check the reverse-order campaign too")
    args = parser.parse_args()
    if args.repeat and args.op != "check":
        parser.error("--repeat is for comparing completed measurements")
    if args.op == "run":
        capture(args.prefix, args.core, args.reverse, args.extend)
    result = audit(args.prefix)
    if args.repeat:
        result = pair(result, audit(args.repeat))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
