"""Build the public examples and two checked Rust controls with a common driver."""

import time
from pathlib import Path

from axiom.batch_native import DRIVER, compile_batch, flags

from ..streams.build import ARMS, RFLAGS, compile_c, elapsed, link_programs, run
from ..streams.build import HERE as SHARED
from .data import load

HERE = Path(__file__).parent


def build(work, app, arms=ARMS, *, profile=False):
    batch = load(app)
    prefix = work / app
    prefix.mkdir()
    macros = ["-D" + text for text in flags(batch)]
    layout = [flag for flag in macros if "=" in flag]
    start = time.monotonic()
    compile_c(HERE / "caller.c", prefix / "kernel.o", layout)
    compile_c(DRIVER, prefix / "stdio.o", layout)
    info = {"shared_ms": elapsed(start), "identity": batch.identity, "arms": {}}
    if profile:
        compile_c(HERE / "caller.c", prefix / "diagnose.o", [*layout, "-DPROFILE"])
        compile_c(SHARED / "probes.c", prefix / "probes.o", [])
    for arm in arms:
        start = time.monotonic()
        extra = []
        if arm == "axiom":
            obj = prefix / "axiom.o"
            unit = compile_batch(batch)
            obj.write_bytes(unit.code)
            if unit.metadata["inputs"]["helpers"]:
                helpers = prefix / "helpers.o"
                compile_c(DRIVER, helpers, [*macros, "-DAX_NO_DRIVER"])
                extra.append(str(helpers))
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
                    str(HERE / "kernels.rs"),
                    "-o",
                    str(obj),
                ]
            )
        else:
            raise ValueError(arm)
        compile_ms = elapsed(start)
        programs = link_programs(prefix, arm, obj, profile, extra)
        info["arms"][arm] = {"compile_ms": compile_ms, "programs": programs}
    return info
