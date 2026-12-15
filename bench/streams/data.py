"""Synthetic event sources, external application oracles and ABI fixtures."""

import random
import struct
from dataclasses import dataclass
from pathlib import Path

from axiom.flow import MAX_FRAME, parse_flow
from axiom.flow_runtime import STATUS, Machine, decode, frames, rejected

from ..applications import APPS, MAX, ORACLES, cases, line

ROOT = Path("examples/flows")
PROGRAMS = (*APPS, "utf8")
DISTRIBUTIONS = ("local", "wide")
SEED = 223741
SIZES = {a: (4096, 65536) if a != "utf8" else (512, 8192) for a in PROGRAMS}


def load(app):
    return parse_flow((ROOT / (app + ".axf")).read_text(encoding="utf-8"))


def labels(app, wide):
    if app == "utf8":
        if wide:
            return [
                (s * 96).encode()
                for s in ("snow and rain", "leaf \U0001f341", "pi \u03c0 \u4e2d", "\u00e0b\u00e7d")
            ] + [b"a" * 4000]
        return [b"", b"order", b"new item", b"z" * 48, b"t" * 151]
    if wide:
        return [
            b"x" * 96,
            "pi \u03c0".encode(),
            "\U0001f341".encode() * 21,
            "caf\u00e9".encode(),
            b"",
            b"item",
        ]
    return [b"red", b"green", b"blue", b"23456789", b"u" * 21]


def events(app, n, distribution):
    """The generator never asks a tested implementation which input to issue next."""
    if app not in PROGRAMS or distribution not in DISTRIBUTIONS:
        raise ValueError("unknown fixture")
    wide = distribution == "wide"
    rng = random.Random(SEED + PROGRAMS.index(app) * 2 + int(wide))
    words = labels(app, wide)
    keys = 4096 if wide else 16
    for i in range(n):
        if app == "totals":
            if wide and i % 103 == 0:
                yield 4096, 17, b"bad key"
            else:
                value = MAX if wide and i % 211 == 0 else rng.randrange(20000)
                yield rng.randrange(keys), value, rng.choice(words)
        elif app == "utf8":
            yield rng.getrandbits(32), rng.choice(words)
        elif app == "kv":
            k = rng.randrange(keys)
            op = rng.choice((0, 0, 0, 0, 1, 1, 1, 2, 3))
            seq = 0 if op == 0 else i + 1
            v = rng.getrandbits(32) if op in (1, 3) else 0
            expect = rng.randrange(16) if op == 3 else 0
            now = i
            until = rng.choice((0, 0, i + 50, i + 3000)) if op in (1, 3) else 0
            if wide and i % 37 == 0:
                now = 0
            elif wide and i % 53 == 0:
                seq = 1
            yield op, k, seq, v, expect, now, until
        elif app == "alerts":
            j = i % 8
            if j == 0:
                account = rng.randrange(256 if wide else 4)
                topic = rng.randrange(128 if wide else 8)
                province = rng.randrange(32)
                generation = i + 1
                mask = 1 << province
                abort = wide and rng.randrange(4) == 0
            op = (0, 2, 3, 5, 3, 4, 6, 1)[j]
            until = (0, i + 64, i + 4, i + 1, i + 4, 0, 0, 0)[j]
            attempt = (0, 0, 0, 1, 0, 2, 0, 0)[j]
            if j == 7:
                generation += 1
            if abort and j == 1:
                province = (province + 1) % 32
            yield (
                op,
                account,
                topic,
                province,
                mask if op == 0 else 0,
                generation,
                attempt,
                i,
                until,
            )


def label_info(label):
    h = 2166136261
    for b in label:
        h = ((h ^ b) * 16777619) & MAX
    return len(label), len(label.decode("utf-8")), h


@dataclass(frozen=True)
class Stream:
    source: bytes
    reply: bytes
    count: int


def datasets(app, n, distribution):
    flow = load(app)
    expected = ORACLES[app]() if app in APPS else None
    machine = Machine(flow)
    plain, records, steps = bytearray(), bytearray(), bytearray()
    outputs, checks = bytearray(), bytearray()
    statuses = {rejected(k): k for k in STATUS}
    event_packer = struct.Struct(f"<{len(flow.event)}I")
    reply_packer = struct.Struct(f"<{1 + len(flow.outputs)}I")
    for event in events(app, n, distribution):
        row = line(1, *event)
        raw = row[:-1]
        args = event if not flow.text else (*event[:-1], *label_info(event[-1]))
        outcome = expected.send(*event) if expected is not None else line(*args[1:], args[0])
        if decode(flow, raw) != args or machine.reply(raw) != outcome:
            raise RuntimeError(("oracle mismatch", app, distribution, len(plain)))
        plain.extend(row)
        records.extend(struct.pack("<I", len(raw)))
        records.extend(raw)
        steps.extend(event_packer.pack(*args))
        outputs.extend(outcome)
        if outcome.startswith(b"!"):
            checks.extend(reply_packer.pack(statuses[outcome], *[0] * len(flow.outputs)))
        else:
            checks.extend(reply_packer.pack(0, *map(int, outcome.split())))
    for table in machine.snapshot():
        for row in table:
            checks.extend(struct.pack(f"<{len(row)}I", *row))
    if not flow.words:
        checks.extend(bytes(4))
    answers = bytes(checks)
    return {
        "step": Stream(bytes(steps), answers, n),
        "frame": Stream(bytes(records), answers, n),
        "process": Stream(bytes(plain), bytes(outputs), n),
    }


def faults(app, n):
    """Frames with invalid digits, invalid UTF-8, block boundaries and EOF fragments."""
    flow = load(app)
    machine = Machine(flow)
    rng = random.Random(SEED)
    example = line(
        1,
        *[int(x) for x in flow.sample[: len(flow.inputs)]],
        *([flow.sample[-1].encode()] if flow.text else []),
    )
    edges = [
        b"\n",
        b"\r\n",
        b"01\t0\n",
        b"1\t00\n",
        b"1\t4294967296\t0\n",
        b"1\t42949672960\t0\n",
        b"2\t0\t0\n",
        b"\x00\n",
        b"1\t0\t\xed\xa0\x80\n",
        b"1\t0\t\xf4\x90\x80\x80\n",
        b"1\t0\t0\t\xc2\n",
        b"1\t0\t0\t\xff\n",
        b"1\t0\t0\t\x00\n",
        b"1\t0\t0\t\n",
        b"1\t+1\t2\n",
        b"1\t-1\t2\n",
        b"\t0\t1\n",
        b"1\t1\t0\t0\t0\t0\t0\t4294967296\t1\n",
        b"1\t0\t" + b"a" * (MAX_FRAME - 4) + b"\n",
        b"1\t0\t" + b"a" * (MAX_FRAME - 3) + b"\n",
        b"\xff" * 131073 + b"\n",
        example,
    ]
    blocks = bytearray(b"".join(edges))
    for _ in range(n):
        value = bytearray(example[:-1])
        pos = rng.randrange(len(value) + 1)
        value[pos : pos + rng.randrange(4)] = rng.randbytes(rng.randrange(1, 6))
        blocks.extend(value + b"\n")
        blocks.extend(example)
    blocks.extend(b"1\t1")
    replies = b"".join(
        rejected(10) if f is None else machine.reply(f) for f in frames([bytes(blocks)])
    )
    yield bytes(blocks), replies
    if app in APPS:
        inputs, answers = zip(*cases(app, n, SEED), strict=True)
        yield b"".join(inputs), b"".join(answers)
