"""Instrument the C frame driver. Generated LLVM objects are checked separately."""

import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from axiom.flow import MAX_FRAME, parse_flow
from axiom.flow_native import DRIVER, compile_flow
from axiom.flow_runtime import Machine, frames, rejected, sample_frame

ROOT = Path(__file__).resolve().parents[1]


def corpus(flow):
    sample = sample_frame(flow)
    for n in (0, 1, 4095, 4096, 4097, 65532, 65535, 65536, 65537, 131072):
        yield b"3" * n + b"\n" + sample + b"\n"
    yield b"\n" * 70000
    rng = random.Random(101555)
    for i in range(4096):
        if i % 2:
            yield rng.randbytes(i % 257) + b"\n"
        else:
            pos = rng.randrange(len(sample))
            yield sample[:pos] + rng.randbytes(i % 5) + sample[pos + 1 :] + b"\n"
    yield b"1\t0\t0\t" + b"z" * MAX_FRAME


def check(path):
    flow = parse_flow(path.read_text(encoding="utf-8"))
    machine = Machine(flow)
    data = b"".join(corpus(flow))
    expected = b"".join(
        machine.reply(frame) if frame is not None else rejected(10) for frame in frames([data])
    )
    for opt in (0, 3):
        obj = compile_flow(flow, opt, owned=True)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "flow.o").write_bytes(obj.code)
            subprocess.run(
                [
                    "cc",
                    "-O1",
                    "-g",
                    "-std=c11",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=all",
                    "-fno-omit-frame-pointer",
                    "-no-pie",
                    "-DAX_OWNED=1",
                    f"-DAX_STATE={max(flow.words, 1)}",
                    f"-DAX_OUTPUTS={len(flow.outputs)}",
                    f"-DAX_FRAME={MAX_FRAME}",
                    str(DRIVER),
                    "flow.o",
                    "-o",
                    "driver",
                ],
                cwd=work,
                check=True,
                timeout=60,
            )
            actual = subprocess.run(
                [folder / "driver", "--stdio"],
                input=data,
                stdout=subprocess.PIPE,
                timeout=30,
                check=True,
            )
            if actual.stdout != expected:
                raise RuntimeError(f"mismatch for {path.name} O{opt}")
    return {"bytes": len(data), "replies": expected.count(b"\n"), "levels": [0, 3]}


if __name__ == "__main__":
    if sys.platform != "linux":
        raise RuntimeError("Linux GCC required")
    print(
        json.dumps(
            {p.stem: check(p) for p in sorted((ROOT / "examples/flows").glob("*.axf"))}, indent=2
        )
    )
