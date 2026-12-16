"""Exercise late dictionary fallback, stable ranks and independent wire formats."""

import argparse
import hashlib
import json
import os
import random
import tempfile
from pathlib import Path

from axiom.batch import parse_batch
from axiom.batch_native import build_batch
from axiom.batch_runtime import execute

from .batch_fuzz import MODES, actual, instrument, wire
from .batches.data import load

SEED = 283271
MASK = 2**32 - 1
HASH = 0x9E3779B1


def samples():
    rng = random.Random(SEED)

    def slot(i, tail=0):
        return (((i << 23) | tail) * pow(HASH, -1, 2**32)) & MASK

    def repeat(items, n):
        return rng.choices(items, k=n)

    edge = [0, MASK, 1 << 31, (1 << 31) - 1, 1, 255, 256, 65535, 65536]
    yield []
    yield [MASK]
    yield edge
    for n in (255, 256, 257):
        yield repeat(edge, n)
        yield [MASK] * n
    yield list(range(4096, 0, -1))
    yield [rng.getrandbits(32) for _ in range(8192)]
    # 128 distinct keys fit. Adding one key at the last item must fall back
    # without any write to the source before radix reads it.
    distinct = [slot(i) for i in range(128)]
    yield distinct + repeat(distinct, 4096)
    yield distinct + repeat(distinct, 4096) + [slot(128)]
    # All keys hash to the final slot. Probe four wraps to slot two.
    collide = [slot(511, i) for i in range(5)]
    yield collide[:4] + repeat(collide[:4], 2048)
    yield collide[:4] + repeat(collide[:4], 2048) + [collide[4]]
    # Deliberately keep several high words per low word to test stable scatter.
    yield [(rng.randrange(65536) << 16) | rng.randrange(12) for _ in range(8192)]


def variants():
    yield "order", load("order"), sorted
    yield "routes", load("routes"), lambda xs: sorted(xs, key=lambda n: n % 4096)

    def alternative(name, output, stages):
        base = f"""
batch = 1
name = "{name}"
input = "u32be"
output = "{output}"
limit = 8192
effects = ["read.stdin","write.stdout","alloc.temp"]
ensures = "True"
sample = [0,1,65536,4294967295]
"""
        return parse_batch(
            base
            + "".join(f'\n[[stage]]\nname = "step{i}"\n{stage}\n' for i, stage in enumerate(stages))
        )

    yield (
        "desc",
        alternative("desc", "u32le", ['sort = "desc"']),
        lambda xs: sorted(xs, reverse=True),
    )
    for count in (1, 65536):
        k = "buckets" + str(count)
        stage = f'group = "x % {count}"\ngroups = {count}'
        yield (
            k,
            alternative(k, "u32be", [stage]),
            lambda xs, n=count: sorted(xs, key=lambda x: x % n),
        )

    def mixed(xs):
        a = sorted(xs, reverse=True)
        a = sorted(a, key=lambda x: x % 3)
        a = [x & 255 for x in a if x % 5 != 1]
        return sorted(a, key=lambda x: x % 17)

    yield (
        "mixed",
        alternative(
            "mixed",
            "u8",
            [
                'sort = "asc"',
                'sort = "desc"',
                'group = "x % 3"\ngroups = 3',
                'where = "x % 5 != 1"',
                'map = "x & 255"',
                'group = "x % 17"\ngroups = 17',
            ],
        ),
        mixed,
    )


def check(sanitize=False, rust=False):
    totals = {"programs": 0, "datasets": 0, "native": 0, "rust": 0, "words": 0}
    sha = hashlib.sha256()
    for name, batch, oracle in variants():
        totals["programs"] += 1
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            programs = []
            for j, (opt, policy) in enumerate(MODES):
                exe = root / (f"test{j}" + (".exe" if os.name == "nt" else ""))
                if sanitize:
                    instrument(batch, exe, opt, policy)
                else:
                    build_batch(batch, exe, opt, policy=policy)
                programs.append(("native", exe))
            if rust and name in ("order", "routes"):
                from .batches.build import build

                arms = ("matched", "idiomatic")
                build(root, name, arms)
                programs.extend(("rust", root / name / (a + "-stdio")) for a in arms)
            for i, xs in enumerate(samples()):
                data = wire(batch.input, xs)
                required = wire(batch.output, oracle(xs))
                if execute(batch, data) != required:
                    raise RuntimeError(("interpreter", name, i))
                totals["datasets"] += 1
                sha.update(len(data).to_bytes(4, "little") + data)
                sha.update(len(required).to_bytes(4, "little") + required)
                for key, exe in programs:
                    if actual(exe, data) != (0, required):
                        raise RuntimeError((name, exe.name, i))
                    totals[key] += 1
                    totals["words"] += len(xs)
    return dict(seed=SEED, **totals, sanitized_c=sanitize, sha256=sha.hexdigest(), differences=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--rust", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check(args.sanitize, args.rust)))
