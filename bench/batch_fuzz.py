"""Differential checks of binary codecs and independently composed sequence transformations."""

import argparse
import json
import os
import random
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from axiom.batch import FORMATS, parse_batch
from axiom.batch_native import DRIVER, build_batch, compile_batch, flags
from axiom.batch_runtime import execute
from axiom.batch_verify import verify_batch

from .transition_fuzz import MODES, shrink


def wire(fmt, items):
    order = "big" if fmt.endswith("be") else "little"
    return b"".join(x.to_bytes(FORMATS[fmt], order) for x in items)


@dataclass(frozen=True)
class Case:
    program: object
    steps: list

    def expected(self, items):
        for op, arg in self.steps:
            if op == "fold":
                items = [max(items, default=0)]
            elif op == "running":
                acc, out = 0, []
                for x in items:
                    acc ^= x
                    out.append(acc)
                items = out
            elif op == "mix":
                items = [x ^ (x >> arg) for x in items]
            elif op == "scale":
                items = [123 * (x % arg) for x in items]
            elif op == "limit":
                items = [x % arg for x in items]
            elif op == "filter":
                items = [x for x in items if x % arg != 1]
            elif op == "sort":
                items = sorted(items, reverse=arg)
            elif op == "group":
                groups = {}
                for x in items:
                    groups.setdefault(x % arg, []).append(x)
                items = [v for k in sorted(groups) for v in groups[k]]
            elif op == "unique":
                items = [x for j, x in enumerate(items) if j == 0 or x != items[j - 1]]
            elif op == "take":
                items = items[:arg]
            else:
                raise RuntimeError("unhandled stage")
        return wire(self.program.output, items)


def generate(seed, n):
    rng = random.Random(seed)
    formats = tuple(FORMATS)
    inp = formats[seed % len(formats)]
    out = formats[seed // len(formats) % len(formats)]
    high = (1 << (FORMATS[out] * 8)) - 1
    text = [
        "batch = 1",
        'name = "generated"',
        f'input = "{inp}"',
        f'output = "{out}"',
        f"limit = {n}",
        'effects = ["read.stdin","write.stdout","alloc.temp"]',
        f'ensures = "x <= {high}"',
        "sample = [0]",
    ]
    steps = []

    def step(op, arg, formula):
        text.extend(("[[stage]]", f'name = "p{len(steps)}"', formula))
        steps.append((op, arg))

    for _ in range(rng.randint(3, 12)):
        selector = rng.randrange(9)
        k = rng.randint(2, 257)
        if selector == 0:
            s = rng.randint(1, 31)
            step("mix", s, f'map = "x ^ (x >> {s})"')
        elif selector == 1:
            step("scale", k, f'map = "123 * (x % {k})"')
        elif selector == 2:
            step("filter", k, f'where = "x % {k} != 1"')
        elif selector in (3, 4):
            order = selector == 4
            step("sort", order, 'sort = "desc"' if order else 'sort = "asc"')
        elif selector == 5:
            step("running", None, 'scan = "x ^ acc"\ninitial = 0\ninvariant = "True"')
        elif selector == 6:
            step("group", k, f'group = "x % {k}"\ngroups = {k}')
        elif selector == 7:
            step("unique", None, "unique = true")
        else:
            step("take", k, f"take = {k}")
    if high < 2**32 - 1:
        step("limit", high + 1, f'map = "x % {high + 1}"')
    if seed % 4 == 0:
        step("fold", None, f'reduce = "max(x, acc)"\ninitial = 0\ninvariant = "acc <= {high}"')
    return Case(parse_batch("\n".join(text)), steps)


def instrument(batch, path, opt, policy):
    obj = compile_batch(batch, opt, policy=policy)
    unit = path.with_suffix(".o")
    unit.write_bytes(obj.code)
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
            *["-D" + f for f in flags(batch)],
            str(DRIVER),
            str(unit),
            "-o",
            str(path),
        ],
        check=True,
        timeout=60,
    )


def actual(binary, data):
    p = subprocess.run([binary, "--stdio"], input=data, capture_output=True, timeout=15)
    if p.stderr:
        raise RuntimeError(p.stderr.decode(errors="replace")[-2000:])
    return p.returncode, p.stdout


def check(seed, n, sanitize):
    case = generate(seed, n)
    batch = case.program
    proof = verify_batch(batch)
    if proof["status"] != "proved":
        raise RuntimeError((seed, proof))
    bad = parse_batch(batch.source().replace('ensures = "@le x ', 'ensures = "@gt x '))
    refuted = verify_batch(bad)
    if (
        refuted["status"] != "refuted"
        or refuted.get("code") != "postcondition"
        or not refuted.get("replayed")
    ):
        raise RuntimeError(("escaped mutation", seed, refuted))
    rng = random.Random(seed ^ 3741269)
    width = FORMATS[batch.input]
    top = (1 << (8 * width)) - 1
    samples = [
        [],
        [top],
        [0, top, 0, 1, 1, top - 1, top],
        [rng.randint(0, top) for _ in range(n)],
        [rng.choice([0, 1, top, rng.randint(0, 7)]) for _ in range(n - 1)],
    ]
    inputs = []
    for items in samples:
        data = wire(batch.input, items)
        expected = case.expected(items)
        if execute(batch, data) != expected:
            raise RuntimeError(("interpreter", seed))
        inputs.append((data, (0, expected), items))
    invalid = [bytes(width * (n + 1))]
    if width > 1:
        invalid.append(bytes(width * n - 1))
    with tempfile.TemporaryDirectory() as work:
        for i, (opt, policy) in enumerate(MODES):
            path = Path(work) / (f"test{i}" + (".exe" if os.name == "nt" else ""))
            if sanitize:
                instrument(batch, path, opt, policy)
            else:
                build_batch(batch, path, opt, policy=policy)
            for data, want, items in inputs:
                if actual(path, data) != want:

                    def fails(xs, binary=path):
                        return actual(binary, wire(batch.input, xs)) != (0, case.expected(xs))

                    raise RuntimeError(("native mismatch", seed, opt, policy, shrink(items, fails)))
            for data in invalid:
                if actual(path, data) != (2, b""):
                    raise RuntimeError(("malformed input", seed, opt, policy, len(data)))
    return (len(inputs) + len(invalid)) * len(MODES), sum(map(len, samples)) * len(MODES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--programs", type=int, default=5)
    parser.add_argument("--seed", type=int, default=231080)
    parser.add_argument("--records", type=int, default=4096)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.programs <= 4096 or not 8 <= args.records <= 1048576:
        parser.error("invalid size")
    total = cases = 0
    for i in range(args.programs):
        runs, records = check(args.seed + i, args.records, args.sanitize)
        cases += runs
        total += records
        if i % 10 == 9:
            print(i + 1, args.programs, flush=True)
    print(
        json.dumps(
            {
                "seed": args.seed,
                "programs": args.programs,
                "records": args.records,
                "sanitized_c": args.sanitize,
                "batches": cases,
                "valid_input_words": total,
                "mutations_rejected": args.programs,
                "differences": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
