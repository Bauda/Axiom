"""A balanced, interleaved release comparison on one Linux logical CPU."""

import argparse
import csv
import json
import math
import os
import random
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from axiom import VERSION

from .build import ARMS, build, tools
from .check import command, compare, sha, verify
from .data import DISTRIBUTIONS, PROGRAMS, SEED, SIZES, datasets

METRICS = ("rss_kib", "user_us", "system_us", "minor", "major", "voluntary", "involuntary")


@dataclass(frozen=True)
class Case:
    program: str
    distribution: str
    records: int
    stage: str

    @property
    def name(self):
        return f"{self.program}-{self.distribution}-{self.records}-{self.stage}"


def designs():
    for program in PROGRAMS:
        for distribution in DISTRIBUTIONS:
            for n in SIZES[program]:
                for stage in ("step", "frame", "process"):
                    if program == "utf8" and stage == "step":
                        continue
                    yield Case(program, distribution, n, stage)


def count(case, size):
    if case.stage == "process":
        return 1
    if case.stage == "step":
        return math.ceil(2**20 / case.records)
    return max(1, min(math.ceil(2**17 / case.records), (8 << 20) // size))


def prepare(work, arms):
    info = {}
    for app in PROGRAMS:
        for mode in DISTRIBUTIONS:
            for n in SIZES[app]:
                for kind, data in datasets(app, n, mode).items():
                    case = Case(app, mode, n, kind)
                    for arm in arms:
                        compare(work, app, arm, kind, data.source, data.reply, n)
                    if app == "utf8" and kind == "step":
                        continue
                    (work / case.name).write_bytes(data.source)
                    info[case.name] = {
                        "bytes": len(data.source),
                        "in_sha256": sha(data.source),
                        "out_sha256": sha(data.reply),
                        "reply_bytes": len(data.reply),
                        "repeats": count(case, len(data.source)),
                    }
                print("Verified", app, mode, n, flush=True)
    return info


def measure(work, case, arm, info):
    cmd = command(work, case.program, arm, case.stage, case.records, info["repeats"], info["bytes"])
    with (work / case.name).open("rb") as src, tempfile.TemporaryFile(dir=work) as out:
        p = subprocess.run(
            cmd, stdin=src, stdout=out, stderr=subprocess.PIPE, timeout=60, check=True
        )
        if out.tell() != info["reply_bytes"]:
            raise RuntimeError(("length", case, arm))
        out.seek(0)
        if sha(out.read()) != info["out_sha256"]:
            raise RuntimeError(("behavior", case, arm))
    elapsed, *counters = map(int, p.stderr.split())
    if elapsed <= 0 or len(counters) != (len(METRICS) if case.stage == "process" else 0):
        raise RuntimeError(("timer", case, arm, p.stderr[:100]))
    return {
        "elapsed_ns": elapsed,
        **dict(zip(METRICS, counters or [""] * len(METRICS), strict=True)),
    }


def schedule(arms, samples, *, seed=SEED, generate=designs):
    rng = random.Random(seed)
    for index in range(samples):
        cases = list(generate())
        rng.shuffle(cases)
        for case in cases:
            order = list(arms)
            rng.shuffle(order)
            for position, arm in enumerate(order):
                yield index, case, position, arm


def benchmark(work, out, core, samples, arms=ARMS, *, by_scalar=False):
    os.sched_setaffinity(0, {core})
    info = {
        "study": "stream-release-1",
        "version": VERSION,
        "seed": SEED,
        "cpu_index": core,
        "arms": list(arms),
        "samples": samples,
        "builds": {},
        "preflight": {},
        **tools(work),
    }
    for app in PROGRAMS:
        info["builds"][app] = build(work, app, arms, by_scalar=by_scalar)
        info["preflight"][app] = verify(work, app, 512, arms)
    info["inputs"] = prepare(work, arms)
    collect(work, out, info, designs)


def collect(work, out, info, generate):
    arms, samples = info["arms"], info["samples"]
    with (out / "builds.json").open("x", encoding="ascii", newline="\n") as f:
        json.dump(info, f, sort_keys=True, indent=2)
        f.write("\n")
    for case in generate():
        for arm in arms:
            measure(work, case, arm, info["inputs"][case.name])
    print("Warmups complete", flush=True)
    with (out / "samples.csv").open("x", encoding="ascii", newline="") as sink:
        writer = None
        last = -1
        for index, case, position, arm in schedule(
            arms, samples, seed=info["seed"], generate=generate
        ):
            if last != index:
                sink.flush()
                last = index
                print("Round", index + 1, samples, flush=True)
            spec = info["inputs"][case.name]
            timing = measure(work, case, arm, spec)
            row = {"case": case.name, "round": index, "position": position, "arm": arm, **timing}
            if writer is None:
                writer = csv.DictWriter(sink, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--core", type=int)
    parser.add_argument(
        "--by-scalar", action="store_true", help="match decoding one Unicode scalar at a time"
    )
    args = parser.parse_args()
    if not 1 <= args.samples <= 1000:
        parser.error("samples must be in 1..1000")
    available = os.sched_getaffinity(0)
    core = min(available) if args.core is None else args.core
    if core not in available:
        parser.error("core unavailable")
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory() as work:
        benchmark(Path(work), args.out, core, args.samples, by_scalar=args.by_scalar)


if __name__ == "__main__":
    main()
