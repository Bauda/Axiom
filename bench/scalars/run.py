"""Scalar kernel and independent process timings, with crossed sizes and distributions."""

import argparse
import json
import os
import tempfile
import time
from functools import lru_cache
from pathlib import Path

from axiom import VERSION
from axiom.core import Fault
from axiom.evaluate import run as interpret
from axiom.native import RUNTIME, compile_object
from axiom.parse import parse

from ..batches.data import Data
from ..run import NAMES, fixture
from ..streams import profile
from ..streams.build import ARMS, HERE, RFLAGS, compile_c, elapsed, link_programs, run, tools
from ..streams.check import compare, sha
from ..streams.report import Layout, report
from ..streams.run import Case, collect

SEED = 360607
PROGRAMS = tuple(NAMES)
MODES = ("edge", "random")
SIZES = dict.fromkeys(PROGRAMS, (1024, 65536))
ROOT = Path(__file__).parent
RUST = [x for x in RFLAGS if not x.startswith("--crate-type=")] + ["--crate-type=lib", "--emit=obj"]


def designs():
    for name in PROGRAMS:
        for mode in MODES:
            for n in SIZES[name]:
                for kind in ("kernel", "process"):
                    yield Case(name, mode, n, kind)


def count(case, size):
    return 1 if case.stage == "process" else (2**22) // case.records


LAYOUT = Layout("scalar-release-1", SEED, PROGRAMS, ("kernel", "process", "rss"), designs, count)


@lru_cache
def definition(name):
    if name not in PROGRAMS:
        raise ValueError(name)
    return parse(
        (Path("examples" if name in ("midpoint", "retry") else "bench") / (name + ".ax")).read_text(
            encoding="ascii"
        )
    )


def datasets(name, n, mode):
    d = definition(name)
    source, reply = bytearray(), bytearray()
    for a, b, want, status in fixture(name, n, mode):
        try:
            got = interpret(d, (a, b))
        except Fault as e:
            if status != 3 or e.code != "precondition":
                raise
        else:
            if status or got != want:
                raise ValueError("independent scalar oracle mismatch")
        source.extend(f"{a} {b}\n".encode())
        reply.extend((f"!{status}\n" if status else f"{want}\n").encode())
    data = Data(bytes(source), bytes(reply), n)
    return {"kernel": data, "process": data}


def build(work, app, *, profile=False, sanitize=False):
    d = definition(app)
    prefix = work / app
    prefix.mkdir()
    start = time.monotonic()
    flags = (
        ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
        if sanitize
        else []
    )
    compile_c(ROOT / "caller.c", prefix / "kernel.o", flags)
    compile_c(RUNTIME, prefix / "stdio.o", ["-DAX_N=2", "-DAX_BOOLS=0", "-DAX_RETBOOL=0", *flags])
    info = dict(identity=d.identity, shared_ms=elapsed(start), arms={})
    if profile:
        compile_c(ROOT / "caller.c", prefix / "diagnose.o", ["-DPROFILE"])
        compile_c(HERE / "probes.c", prefix / "probes.o", [])
    for arm in ARMS:
        obj = prefix / (arm + ".o")
        start = time.monotonic()
        if arm == "axiom":
            image = compile_object(d)
            obj.write_bytes(image.code)
        else:
            variant = "idiom" if arm == "idiomatic" else arm
            run(["rustc", *RUST, "--cfg", app, "--cfg", variant, "bench/pairs.rs", "-o", str(obj)])
        info["arms"][arm] = dict(
            compile_ms=elapsed(start),
            programs=link_programs(
                prefix, arm, obj, profile, [*flags, "-no-pie"] if sanitize else []
            ),
        )
    return info


def profile_cases():
    return [c for c in designs() if c.stage == "kernel" and c.records == max(SIZES[c.program])]


def prepare(work, info, short=False, sanitize=False):
    for app in PROGRAMS:
        info["builds"][app] = build(work, app, sanitize=sanitize)
        expected = b"!2\n!2\n!2\n!2\n!2\n!2\n"
        raw = b"-1 0\n0 4294967296\n01 2\n0\nx 2\n0 2\x00\n"
        for arm in ARMS:
            compare(work, app, arm, "process", raw, expected, 6)
        info["preflight"][app] = len(ARMS) * 6
        for mode in MODES:
            for n in SIZES[app][:1] if short else SIZES[app]:
                for kind, data in datasets(app, n, mode).items():
                    case = Case(app, mode, n, kind)
                    for arm in ARMS:
                        compare(work, app, arm, kind, data.source, data.reply, n)
                    (work / case.name).write_bytes(data.source)
                    info["inputs"][case.name] = dict(
                        bytes=len(data.source),
                        in_sha256=sha(data.source),
                        out_sha256=sha(data.reply),
                        reply_bytes=len(data.reply),
                        repeats=count(case, len(data.source)),
                    )
                print("Verified", app, mode, n, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("op", choices=("check", "run", "report", "profile", "counters"))
    parser.add_argument("out", nargs="?", type=Path)
    parser.add_argument("--core", type=int)
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--short", action="store_true")
    parser.add_argument(
        "--sanitize",
        action="store_true",
        help="check the C harness and batch driver with ASan and UBSan",
    )
    args = parser.parse_args()
    if args.op != "check" and (not args.out or args.short or args.sanitize):
        parser.error("provide a directory and omit --short and --sanitize")
    if args.op == "report":
        print(json.dumps(report(args.out, layout=LAYOUT), indent=2))
        return
    if args.op == "counters":
        print(
            json.dumps(profile.report(args.out / "counters.csv", cases=profile_cases()), indent=2)
        )
        return
    available = os.sched_getaffinity(0)
    core = min(available) if args.core is None else args.core
    if core not in available or not 1 <= args.samples <= 1000:
        parser.error("core or samples")
    os.sched_setaffinity(0, {core})
    with tempfile.TemporaryDirectory() as root:
        work = Path(root)
        if args.op != "check":
            args.out.mkdir(exist_ok=False)
        if args.op == "profile":
            profile.collect_profile(
                work, args.out, core, 3, SEED, PROGRAMS, MODES, SIZES, build, datasets, count
            )
            return
        info = dict(
            study=LAYOUT.study,
            version=VERSION,
            seed=SEED,
            cpu_index=core,
            arms=list(ARMS),
            samples=args.samples,
            builds={},
            inputs={},
            preflight={},
            **tools(work, scalar=True),
        )
        info["rustflags"] = RUST
        prepare(work, info, args.short, args.sanitize)
        if args.op == "run":
            collect(work, args.out, info, designs)
        else:
            print(
                json.dumps(
                    dict(
                        preflight=sum(info["preflight"].values()),
                        native_datasets=len(info["inputs"]) * len(ARMS),
                        differences=0,
                        sanitized_c=args.sanitize,
                        fingerprint=sha(json.dumps(info["inputs"], sort_keys=True).encode()),
                    )
                )
            )


if __name__ == "__main__":
    main()
