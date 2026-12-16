"""Run 060 or reproduce the correctness preflight with no latency samples."""

import argparse
import json
import os
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from axiom import VERSION

from .build import build, elapsed, link_programs, tools
from .check import verify
from .data import PROGRAMS, load
from .decimal import EXPERIMENTS, compile_variant
from .decimal_check import verify as check_decimals
from .profile import inspect
from .report import STREAM
from .run import collect, designs, prepare

STUDY = replace(
    STREAM,
    study="stream-decimal-060",
    seed=600217,
    arms=("axiom", *EXPERIMENTS, "matched", "idiomatic"),
)
ROUNDS = 32


def build_experiment(work, app):
    base = build(work, app, by_scalar=True)
    flow = load(app)
    prefix = work / app
    for name in EXPERIMENTS:
        start = time.monotonic()
        obj = prefix / f"{name}.o"
        compiled = compile_variant(flow, name)
        obj.write_bytes(compiled.code)
        ms = elapsed(start)
        programs = link_programs(prefix, name, obj, False, wrapper="private-")
        base["arms"][name] = dict(compile_ms=ms, programs=programs)
    for name in STUDY.arms:
        base["arms"][name]["symbols"] = inspect(work, app, name)
    return base


def preflight(work, core):
    os.sched_setaffinity(0, {core})
    info = dict(
        study=STUDY.study,
        version=VERSION,
        seed=STUDY.seed,
        cpu_index=core,
        arms=list(STUDY.arms),
        samples=ROUNDS,
        builds={},
        preflight={},
        **tools(work),
    )
    info["decimals"] = check_decimals(work)
    for app in PROGRAMS:
        info["builds"][app] = build_experiment(work, app)
        info["preflight"][app] = verify(work, app, 512, STUDY.arms)
        print("checked", app, flush=True)
    info["inputs"] = prepare(work, STUDY.arms)
    return info


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--core", type=int, default=4)
    cli.add_argument("--check-only", action="store_true")
    args = cli.parse_args()
    if args.core not in os.sched_getaffinity(0):
        cli.error("CPU unavailable")
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory() as work:
        info = preflight(Path(work), args.core)
        if args.check_only:
            with (args.out / "check.json").open("x", encoding="ascii", newline="\n") as f:
                json.dump(info, f, sort_keys=True, indent=2)
                f.write("\n")
        else:
            collect(Path(work), args.out, info, designs)
