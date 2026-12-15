"""Check native decoding against strict Python Unicode on all byte pairs and scalar encodings."""

import argparse
import hashlib
import itertools
import json
import random
import struct
import subprocess
import tempfile
from pathlib import Path

from axiom.flow import parse_flow
from axiom.flow_native import compile_flow
from axiom.native import link_with

ROOT = Path(__file__).resolve().parents[1]
ROW = struct.Struct("<5I")


def probes(full):
    yield b""
    for size in (1, 2):
        for v in itertools.product(range(256), repeat=size):
            yield bytes(v)
    for n in range(0x110000 if full else 0):
        if not 0xD800 <= n <= 0xDFFF:
            yield chr(n).encode("utf-8")
    for first in (0xC1, 0xC2, 0xDF, 0xE0, 0xE1, 0xED, 0xEE, 0xEF, 0xF0, 0xF1, 0xF3, 0xF4, 0xF5):
        for second in range(256):
            for tail in (b"", b"\x80", b"\x80\xbf", b"\xbf\xbf", b"\xc0\xbf", b"\xbf\x7f"):
                yield bytes((first, second)) + tail
    rng = random.Random(150247)
    for i in range(2048):
        yield rng.randbytes(i % 255)


def oracle(raw):
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        text = None
    if text is None or any(c in text for c in "\t\r\n\0"):
        return (13, 0, 0, 0, 0)
    h = 0x811C9DC5
    for b in raw:
        h = ((h ^ b) * 0x1000193) % (2**32)
    return (0, len(raw), len(text), h, 7)


def edges():
    """Each scalar width, every truncated tail and delimiters across word and page ends."""
    tails = [b"", b"\0", b"\t", b"\r", b"\n", b"\x7f", b"\x80", b"\xff"]
    for n in (128, 2047, 2048, 55295, 57344, 65535, 65536, 1114111):
        scalar = chr(n).encode()
        tails += [scalar[:i] for i in range(1, len(scalar) + 1)]
        for i in range(1, len(scalar)):
            for bad in (0x01, 0x7F, 0xC0, 0xFF):
                tails.append(scalar[:i] + bytes([bad]) + scalar[i + 1 :])
    for n in (*range(40), *range(240, 264), *range(4076, 4093)):
        for tail in tails:
            if len(tail) <= n:
                yield b"q" * (n - len(tail)) + tail


def check(full, *, edge=False):
    flow = parse_flow((ROOT / "examples/flows/utf8.axf").read_text(encoding="utf-8"))
    data = bytearray()
    expected = bytearray()
    accepted = 0

    def corpus():
        return edges() if edge else probes(full)

    for raw in corpus():
        if edge:
            data.extend(len(raw).to_bytes(2, "little"))
        else:
            data.append(len(raw))
        data.extend(raw)
        row = oracle(raw)
        accepted += int(row[0] == 0)
        expected.extend(ROW.pack(*row))
    builds = {}
    for opt in (0, 3):
        obj = compile_flow(flow, opt)
        with tempfile.TemporaryDirectory() as work:
            exe = link_with(obj, Path(work), ROOT / "bench/probe.c", ["AX_LONG=1"] if edge else [])
            actual = subprocess.run(
                [exe], input=data, stdout=subprocess.PIPE, timeout=60, check=True
            ).stdout
        if expected != actual:
            for i, raw in enumerate(corpus()):
                pos = i * ROW.size
                if actual[pos : pos + ROW.size] != expected[pos : pos + ROW.size]:
                    raise RuntimeError(f"mismatch at O{opt} for {raw.hex()}")
            raise RuntimeError("unexpected extra output")
        builds[opt] = obj.metadata["object_sha256"]
    return dict(
        full=full,
        edge=edge,
        records=len(expected) // ROW.size,
        accepted=accepted,
        objects=builds,
        input=hashlib.sha256(data).hexdigest(),
        output=hashlib.sha256(expected).hexdigest(),
        comparisons=2 * len(expected) // ROW.size,
        mismatches=0,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true")
    mode.add_argument("--edge", action="store_true", help="boundary alignment corpus")
    args = parser.parse_args()
    print(json.dumps(check(args.full, edge=args.edge), indent=2))
