"""Produce standalone binaries from the same C objects and pinned release toolchain."""

import hashlib
import os
import platform
import subprocess
import time
from pathlib import Path

from axiom.flow import MAX_FRAME
from axiom.flow_native import DRIVER, compile_flow
from axiom.native import llvm

from .data import load

HERE = Path(__file__).parent
ARMS = ("axiom", "matched", "idiomatic")
CFLAGS = ["-O2", "-std=c11", "-march=x86-64", "-Wall", "-Wextra", "-Werror", "-fno-lto"]
RFLAGS = [
    "--edition=2021",
    "-Dwarnings",
    "--crate-type=staticlib",
    "-Copt-level=3",
    "-Coverflow-checks=yes",
    "-Cpanic=abort",
    "-Ccodegen-units=1",
    "-Ctarget-cpu=x86-64",
    "-Crelocation-model=pic",
    "-Clto=off",
]
LFLAGS = ["-fno-lto", "-Wl,--gc-sections", "-lm", "-lpthread", "-ldl"]


def run(args):
    return subprocess.check_output(args, timeout=90, text=True).strip()


def environment():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("expected 64-bit Linux x86")
    rust = run(["rustc", "-vV"])
    if (
        "release: 1.90.0" not in rust
        or "LLVM version: 20.1.8" not in rust
        or llvm.llvm_version_info != (20, 1, 8)
    ):
        raise RuntimeError("expected pinned rustc and LLVM")
    return {
        "rust": rust,
        "cc": run(["cc", "--version"]).splitlines()[0],
        "linker": run(["ld", "--version"]).splitlines()[0],
        "llvm": list(llvm.llvm_version_info),
        "cflags": CFLAGS,
        "rustflags": RFLAGS,
        "ldflags": LFLAGS,
    }


def elapsed(t):
    return round((time.monotonic() - t) * 1000, 3)


def compile_c(source, output, flags):
    run(["cc", *CFLAGS, *flags, "-c", str(source), "-o", str(output)])


def tools(work, *, scalar=False):
    env = environment()
    flags = ["-DAX_SCALAR"] if scalar else []
    run(["cc", *CFLAGS, *flags, str(HERE / "process.c"), "-o", str(work / "process")])
    return env


def build(work, app, arms=ARMS, *, profile=False, by_scalar=False):
    flow = load(app)
    prefix = work / app
    prefix.mkdir()
    flags = [
        f"-DAX_STATE={max(1, flow.words)}",
        f"-DAX_OUTPUTS={len(flow.outputs)}",
        f"-DAX_FRAME={MAX_FRAME}",
        f"-DAX_INPUTS={len(flow.event)}",
    ]
    start = time.monotonic()
    compile_c(HERE / "caller.c", prefix / "kernel.o", flags)
    compile_c(DRIVER, prefix / "stdio.o", flags)
    compile_c(HERE / "caller.c", prefix / "private-kernel.o", [*flags, "-DAX_OWNED=1"])
    compile_c(DRIVER, prefix / "private-stdio.o", [*flags, "-DAX_OWNED=1"])
    info = {
        "shared_ms": elapsed(start),
        "identity": flow.identity,
        "state": "owned",
        "matched_decoder": "by_scalar" if by_scalar else "by_byte",
        "state_bytes": flow.words * 4,
        "arms": {},
    }
    if profile:
        compile_c(HERE / "caller.c", prefix / "diagnose.o", [*flags, "-DPROFILE"])
        compile_c(
            HERE / "caller.c", prefix / "private-diagnose.o", [*flags, "-DPROFILE", "-DAX_OWNED=1"]
        )
        compile_c(HERE / "probes.c", prefix / "probes.o", [])
    for arm in arms:
        start = time.monotonic()
        if arm == "axiom":
            obj = prefix / "axiom.o"
            module = compile_flow(flow, owned=True)
            obj.write_bytes(module.code)
        elif arm in ("matched", "idiomatic"):
            obj = prefix / (arm + ".a")
            run(
                [
                    "rustc",
                    *RFLAGS,
                    "--cfg",
                    app,
                    "--cfg",
                    arm,
                    *(["--cfg", "by_scalar"] if by_scalar and arm == "matched" else []),
                    str(HERE / "kernels.rs"),
                    "-o",
                    str(obj),
                ]
            )
        else:
            raise ValueError(arm)
        compile_ms = elapsed(start)
        programs = link_programs(
            prefix, arm, obj, profile, wrapper="private-" if arm == "axiom" else ""
        )
        info["arms"][arm] = {"compile_ms": compile_ms, "programs": programs}
    return info


def link_programs(prefix, arm, obj, profile, extra=(), *, wrapper=""):
    programs = {}
    for kind in ("kernel", "stdio"):
        start = time.monotonic()
        dest = prefix / f"{arm}-{kind}"
        run(
            [
                "cc",
                str(prefix / (wrapper + kind + ".o")),
                str(obj),
                *extra,
                *LFLAGS,
                "-o",
                str(dest),
            ]
        )
        link_ms = elapsed(start)
        stripped = dest.with_suffix(".stripped")
        run(["strip", "-o", str(stripped), str(dest)])
        programs[kind] = {
            "stripped_bytes": stripped.stat().st_size,
            "link_ms": link_ms,
            "bytes": os.stat(dest).st_size,
            "text": int(run(["size", str(dest)]).splitlines()[1].split()[0]),
            "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
        }
    if profile:
        allocators = ("malloc", "calloc", "realloc", "posix_memalign", "aligned_alloc")
        run(
            [
                "cc",
                str(prefix / (wrapper + "diagnose.o")),
                str(prefix / "probes.o"),
                str(obj),
                *extra,
                *["-Wl,--wrap=" + name for name in allocators],
                *LFLAGS,
                "-o",
                str(prefix / (arm + "-diagnose")),
            ]
        )
    return programs
