"""Separate path-sensitive link data from Rust executable instructions."""

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from .build import HERE, LFLAGS, RFLAGS, build, run


def section(exe, kind):
    out = exe.parent / kind
    run(["objcopy", "-O", "binary", "-j", "." + kind, str(exe), str(out)])
    return out.read_bytes()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect(work):
    program = "alerts"
    prefix = work / program
    build(work, program, arms=(), by_scalar=True)
    records = []
    for name in ("left", "also", "longer-directory-for-the-same-sources"):
        source = work / name
        source.mkdir()
        for part in ("parse.rs", "kernels.rs"):
            shutil.copyfile(HERE / part, source / part)
        obj = source / "matched.a"
        exe = source / "test"
        run(
            [
                "rustc",
                *RFLAGS,
                "--cfg",
                program,
                "--cfg",
                "matched",
                "--cfg",
                "by_scalar",
                str(source / "kernels.rs"),
                "-o",
                str(obj),
            ]
        )
        run(["cc", str(prefix / "kernel.o"), str(obj), *LFLAGS, "-o", str(exe)])

        code = section(exe, "text")
        constants = section(exe, "rodata")
        key = str(source).encode()

        records.append(
            dict(
                path_bytes=len(key),
                linked_text=int(run(["size", str(exe)]).splitlines()[1].split()[0]),
                code_bytes=len(code),
                code=digest(code),
                rodata=digest(constants),
                mentions=constants.count(key),
                normalized=digest(constants.replace(key, b"SRC")),
            )
        )
    return records


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(inspect(Path(work)), sort_keys=True, indent=2))
