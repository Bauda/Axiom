"""Checked scalar development kernels. Linux x86-64, paired samples, no model inference."""

import argparse
import csv
import hashlib
import json
import os
import platform
import random
import struct
import subprocess
import tempfile
import time
from pathlib import Path

from axiom.evaluate import run
from axiom.native import compile_object
from axiom.parse import parse

U32 = 2**32 - 1
SEED = 77731
NAMES = ["midpoint", "retry", "distance", "cyclic", "window"]
ARMS = ["axiom", "matched", "idiom"]


def oracle(name, a, b):
    if not (0 <= a <= U32 and 0 <= b <= U32):
        return 0, 2
    if name == "midpoint":
        return ((a + b) // 2, 0) if a <= b else (0, 3)
    if name == "retry":
        return min(3 * a, b), 0
    if name == "distance":
        return abs(a - b), 0
    if name == "cyclic":
        return (a + b) % 24, 0
    if name == "window":
        return sum(a >= b + offset for offset in (0, 61, 3600)), 0
    raise ValueError(name)


def fixture(name, n, mode):
    rng = random.Random(SEED)
    values = []
    for _ in range(n):
        a, b = rng.getrandbits(32), rng.getrandbits(32)
        if mode == "edge":
            b = rng.choice([0, 1, 2, 23, 24, 60, 3599, 3600, 2**31, U32 - 1, U32, b])
            a = rng.choice(
                [0, 1, U32, b, min(U32, b + 60), min(U32, b + 61), min(U32, b + 3600), a]
            )
        elif name == "midpoint":
            a, b = sorted([a, b])
        elif name == "window":
            a = min(U32, max(0, b + rng.randrange(-2048, 6144)))
        values.append((a, b, *oracle(name, a, b)))
    return values


def call(args):
    return subprocess.check_output(args, timeout=60, text=True).strip()


def build(path, name, d, arm, policy):
    prefix = path / f"{name}-{arm}"
    obj = prefix.with_suffix(".o")
    start = time.perf_counter_ns()
    if arm == "axiom":
        module = compile_object(d, policy=policy)
        obj.write_bytes(module.code)
        metadata = module.metadata["inputs"]
    else:
        call(
            [
                "rustc",
                "-Copt-level=3",
                "-Coverflow-checks=yes",
                "-Cpanic=abort",
                "-Ctarget-cpu=x86-64",
                "-Ccodegen-units=1",
                "-Crelocation-model=pic",
                "-Clto=off",
                "--edition=2021",
                "--crate-type=lib",
                "--emit=obj",
                "--cfg",
                name,
                "--cfg",
                arm,
                "bench/pairs.rs",
                "-o",
                str(obj),
            ]
        )
        metadata = {}
    compiled = time.perf_counter_ns()
    call(["cc", "-fno-lto", str(path / "caller.o"), str(obj), "-o", str(prefix)])
    finish = time.perf_counter_ns()
    return prefix, {
        "arm": arm,
        "name": name,
        "compile_ms": (compiled - start) / 1e6,
        "link_ms": (finish - compiled) / 1e6,
        "object_size": obj.stat().st_size,
        "binary_size": prefix.stat().st_size,
        "metadata": metadata,
    }


def measure(binary, file, n, repeats):
    start = time.perf_counter_ns()
    result = call([str(binary), str(file), str(n), str(repeats)])
    total = time.perf_counter_ns() - start
    kernel, rss, checksum = map(int, result.split())
    if kernel <= 0 or rss <= 0:
        raise RuntimeError("no monotonic timing or Linux high-water mark")
    return {"kernel_ns": kernel, "process_ns": total, "rss_kib": rss, "checksum": checksum}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--calls", type=int, default=2**22)
    parser.add_argument("--core", type=int)
    parser.add_argument("--policy", choices=("guarded", "proved", "simplify"), default="simplify")
    args = parser.parse_args()
    if not 1 <= args.samples <= 1000 or not 2**16 <= args.calls <= 2**28:
        raise ValueError("outside measurement budget")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("use Linux x86-64")
    core = min(os.sched_getaffinity(0)) if args.core is None else args.core
    rust = call(["rustc", "-vV"])
    if "release: 1.90.0" not in rust or "LLVM version: 20.1.8" not in rust:
        raise RuntimeError("expected rustc 1.90.0 with LLVM 20.1.8")
    info = {
        "seed": SEED,
        "cpu_index": core,
        "samples": args.samples,
        "rust": rust,
        "cc": call(["cc", "--version"]).splitlines()[0],
        "linker": call(["ld", "--version"]).splitlines()[0],
        "builds": [],
        "inputs": {},
    }
    rng = random.Random(SEED)
    args.out.mkdir(exist_ok=False)
    with (
        tempfile.TemporaryDirectory() as work,
        (args.out / "samples.csv").open("x", newline="") as output,
    ):
        tmp = Path(work)
        call(
            [
                "cc",
                "-std=c11",
                "-O3",
                "-march=x86-64",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fno-lto",
                "-c",
                "bench/kernel.c",
                "-o",
                str(tmp / "caller.o"),
            ]
        )
        binaries = {}
        files = {}
        for name in NAMES:
            source = Path("examples" if name in ("midpoint", "retry") else "bench") / (name + ".ax")
            d = parse(source.read_text())
            for arm in ARMS:
                binary, metadata = build(tmp, name, d, arm, args.policy)
                binaries[name, arm] = binary
                (args.out / (binary.name + ".asm")).write_text(
                    call(["objdump", "-d", "--disassemble=ax_eval", str(binary)]).replace(
                        str(binary), binary.name
                    )
                )
                info["builds"].append(metadata)
            for n, mode in ((1024, "edge"), (65536, "random")):
                values = fixture(name, n, mode)
                for a, b, want, status in values:
                    if status == 0 and run(d, (a, b)) != want:
                        raise ValueError("reference mismatch")
                inp = tmp / f"{name}-{mode}.bin"
                inp.write_bytes(b"".join(struct.pack("<4q", *v) for v in values))
                info["inputs"][inp.name] = hashlib.sha256(inp.read_bytes()).hexdigest()
                files[name, n, mode] = inp
        (args.out / "manifest.json").write_text(json.dumps(info, indent=2))
        os.sched_setaffinity(0, {core})
        writer = None
        for round_id in range(args.samples):
            sequence = list(files)
            rng.shuffle(sequence)
            for name, n, mode in sequence:
                repeats = max(1, args.calls // n)
                order = list(ARMS)
                rng.shuffle(order)
                checks = set()
                for pos, arm in enumerate(order):
                    result = measure(binaries[name, arm], files[name, n, mode], n, repeats)
                    checks.add(result["checksum"])
                    row = {
                        "name": name,
                        "data": mode,
                        "n": n,
                        "sample": round_id,
                        "order": pos,
                        "arm": arm,
                        "calls": n * repeats,
                        **result,
                    }
                    if not writer:
                        writer = csv.DictWriter(output, fieldnames=row, lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                if len(checks) != 1:
                    raise RuntimeError("paired checksum mismatch")
            output.flush()
            print(round_id + 1, "/", args.samples, flush=True)


if __name__ == "__main__":
    main()
