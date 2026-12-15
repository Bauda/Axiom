"""Independent, fixed-width wire fixtures for full batch comparisons."""

import random
import struct
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from axiom.batch import parse_batch
from axiom.batch_runtime import execute

ROOT = Path(__file__).resolve().parents[2] / "examples" / "batches"
PROGRAMS = ("transcode", "peak", "readings", "order", "routes")
DISTRIBUTIONS = ("local", "wide")
SIZES = dict.fromkeys(PROGRAMS, (16384, 524288))
SEED = 241953


@lru_cache
def load(app):
    if app not in PROGRAMS:
        raise ValueError(app)
    return parse_batch((ROOT / (app + ".axb")).read_text(encoding="ascii"))


@dataclass(frozen=True)
class Data:
    source: bytes
    reply: bytes
    count: int


def oracle(app, xs):
    inp = ("<" if app not in ("readings", "transcode") else ">") + str(len(xs))
    source = struct.pack(inp + ("H" if app == "readings" else "I"), *xs)
    if app == "transcode":
        out = xs
    elif app == "peak":
        out = [max(xs, default=0)]
    elif app == "readings":
        out = [x // 10 + int(x % 10 >= 5) for x in xs if x <= 50000]
    elif app == "order":
        out = sorted(xs)
    elif app == "routes":
        bins = [[] for _ in range(4096)]
        for x in xs:
            bins[x % 4096].append(x)
        out = [v for lane in bins for v in lane]
    else:
        raise ValueError(app)
    reply = struct.pack("<" + str(len(out)) + ("H" if app == "readings" else "I"), *out)
    return Data(source, reply, len(xs))


def inputs(app, n, mode):
    rng = random.Random(SEED + PROGRAMS.index(app) * 31 + n + DISTRIBUTIONS.index(mode) * 73)
    width = 16 if app == "readings" else 32
    if mode == "wide":
        return [rng.getrandbits(width) for _ in range(n)]
    if app == "routes":
        return [(rng.getrandbits(20) << 12) | rng.getrandbits(5) for _ in range(n)]
    if app == "readings":
        return [65535 if i % 32 == 0 else rng.randrange(50001) for i in range(n)]
    domain = [0, 1, 2**32 - 1, 2**32 - 2] + [rng.getrandbits(32) for _ in range(28)]
    return rng.choices(domain, k=n)


def datasets(app, n, mode):
    item = oracle(app, inputs(app, n, mode))
    if execute(load(app), item.source) != item.reply:
        raise RuntimeError(("interpreter", app, n, mode))
    return {"kernel": item, "process": item}


def boundaries(app):
    high = 65535 if app == "readings" else 2**32 - 1
    for values in (
        [],
        [0],
        [high],
        [0, 1, 4, 5, 9, 10, 14, 15, 4095, 4096, 4097, 49999, 50000, 50001, high, high],
        list(range(2048, -1, -1)),
    ):
        item = oracle(app, values)
        if execute(load(app), item.source) != item.reply:
            raise RuntimeError(("boundary", app))
        yield item
