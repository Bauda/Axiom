"""Binary sequence evidence with paired resets, complete process checks and independent counters."""

import argparse
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

from axiom import VERSION
from axiom.batch import FORMATS

from ..streams import profile
from ..streams.build import ARMS, tools
from ..streams.check import compare, sha
from ..streams.report import Layout, report
from ..streams.run import Case, collect
from .build import build
from .data import DISTRIBUTIONS, PROGRAMS, SEED, SIZES, boundaries, datasets, load


def designs():
    for app in PROGRAMS:
        for mode in DISTRIBUTIONS:
            for n in SIZES[app]:
                for kind in ("kernel", "process"):
                    yield Case(app, mode, n, kind)


def count(case, size):
    if case.stage == "process":
        return 1
    target = 2**18 if case.program in ("order", "routes") else 2**22
    return math.ceil(target / case.records)


LAYOUT = Layout("batch-release-1", SEED, PROGRAMS, ("kernel", "process", "rss"), designs, count)


def check(work, app):
    tested = 0
    batch = load(app)
    width = FORMATS[batch.input]
    for arm in ARMS:
        for data in boundaries(app):
            compare(work, app, arm, "process", data.source, data.reply, data.count)
            tested += 1
        for size in (
            1,
            width - 1,
            2 * width - 1,
            batch.limit * width + 1,
            (batch.limit + 1) * width,
        ):
            cmd = work / app / (arm + "-stdio")
            p = subprocess.run([cmd, "--stdio"], input=bytes(size), capture_output=True, timeout=15)
            if (p.returncode, p.stdout, p.stderr) != (2, b"", b""):
                raise RuntimeError(("length", app, arm, size, p.returncode))
            tested += 1
    return tested


def prepare(work, info, limit=None):
    info["inputs"] = {}
    for app in PROGRAMS:
        info["builds"][app] = build(work, app)
        info["preflight"][app] = check(work, app)
        for mode in DISTRIBUTIONS:
            for n in SIZES[app] if limit is None else [limit]:
                for kind, data in datasets(app, n, mode).items():
                    case = Case(app, mode, n, kind)
                    for arm in ARMS:
                        compare(work, app, arm, kind, data.source, data.reply, n)
                    (work / case.name).write_bytes(data.source)
                    info["inputs"][case.name] = {
                        "bytes": len(data.source),
                        "in_sha256": sha(data.source),
                        "out_sha256": sha(data.reply),
                        "reply_bytes": len(data.reply),
                        "repeats": count(case, len(data.source)),
                    }
                print("Verified", app, mode, n, flush=True)


def profile_cases():
    return [
        case
        for case in designs()
        if case.stage == "kernel" and case.records == max(SIZES[case.program])
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("op", choices=("check", "run", "report", "profile", "counters"))
    parser.add_argument("out", type=Path, nargs="?")
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--core", type=int, default=4)
    parser.add_argument("--short", action="store_true")
    args = parser.parse_args()
    if args.op != "check" and not args.out:
        parser.error("output directory is required")
    if args.op == "report":
        print(json.dumps(report(args.out, layout=LAYOUT), indent=2))
        return
    if args.op == "counters":
        print(
            json.dumps(profile.report(args.out / "counters.csv", cases=profile_cases()), indent=2)
        )
        return
    if not 1 <= args.samples <= 1000 or args.core not in os.sched_getaffinity(0):
        parser.error("invalid sample count or unavailable logical CPU")
    if args.short and args.op != "check":
        parser.error("--short is only allowed with check")
    with tempfile.TemporaryDirectory() as root:
        work = Path(root)
        os.sched_setaffinity(0, {args.core})
        if args.op != "check":
            args.out.mkdir(exist_ok=False)
        if args.op == "profile":
            profile.collect_profile(
                work,
                args.out,
                args.core,
                3,
                SEED,
                PROGRAMS,
                DISTRIBUTIONS,
                SIZES,
                build,
                datasets,
                count,
            )
            return
        info = {
            "study": LAYOUT.study,
            "version": VERSION,
            "seed": SEED,
            "cpu_index": args.core,
            "arms": list(ARMS),
            "samples": args.samples,
            "builds": {},
            "preflight": {},
            **tools(work),
        }
        prepare(work, info, 2048 if args.short else None)
        if args.op == "run":
            collect(work, args.out, info, designs)
        else:
            print(
                json.dumps(
                    {
                        "preflight": sum(info["preflight"].values()),
                        "native_datasets": len(info["inputs"]) * len(ARMS),
                        "differences": 0,
                        "fingerprint": sha(json.dumps(info["inputs"], sort_keys=True).encode()),
                    }
                )
            )


if __name__ == "__main__":
    main()
