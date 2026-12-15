"""Replay stateful histories against an independent model, two native builds and a wrong program."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from axiom.flow import parse_flow
from axiom.flow_native import build_flow
from axiom.flow_runtime import Machine, frames, rejected
from axiom.flow_verify import verify_flow

from .applications import APPS, cases

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = {
    "totals": ("amount <= 4294967295 - total", "amount < 4294967295 - total"),
    "kv": ("op == 3 and expect != rev", "op == 3 and expect != rev and value == 0"),
    "alerts": ("op == 3 and ready <= now", "op == 3"),
}


def source(app):
    return (ROOT / f"examples/flows/{app}.axf").read_text(encoding="utf-8")


def mutation(app):
    text = source(app)
    before, after = MUTATIONS[app]
    if text.count(before) != 1:
        raise ValueError("fixture changed")
    return parse_flow(text.replace(before, after))


def replay(f, data):
    model = Machine(f)
    return b"".join(
        rejected(10) if frame is None else model.reply(frame)
        for frame in frames(data[i : i + 37] for i in range(0, len(data), 37))
    )


def histories(app, n, seed):
    inputs = bytearray()
    outputs = bytearray()
    for data, want in cases(app, n, seed):
        inputs.extend(data)
        outputs.extend(want)
    return bytes(inputs), bytes(outputs)


def first(expected, actual):
    if actual == expected:
        return None
    for i, (a, b) in enumerate(zip(expected.split(b"\n"), actual.split(b"\n"), strict=False), 1):
        if a != b:
            return i
    return 1 + min(expected.count(b"\n"), actual.count(b"\n"))


def check(app, n, seed):
    flow = parse_flow(source(app))
    data, want = histories(app, n, seed)
    result = verify_flow(flow)
    if result["status"] != "proved":
        raise RuntimeError(result)
    count = want.count(b"\n")
    location = first(want, replay(flow, data))
    if location:
        raise RuntimeError((app, "reference disagreement", location))
    mut = mutation(app)
    if verify_flow(mut)["status"] != "proved":
        raise RuntimeError("expected weaker business contract")
    bad = first(want, replay(mut, data))
    if not bad:
        raise RuntimeError("mutation survived")
    native = {}
    with tempfile.TemporaryDirectory() as work:
        for opt in (0, 3):
            binary = Path(work) / f"app{opt}.exe"
            meta = build_flow(flow, binary, opt)
            actual = subprocess.run(
                [binary, "--stdio"], input=data, capture_output=True, timeout=30, check=True
            )
            index = first(want, actual.stdout)
            if index:
                raise RuntimeError((app, "native disagreement", index, opt))
            native[opt] = {"bytes": meta["size"], "object_bytes": meta["object"]["bytes"]}
    return dict(
        flow=flow.identity,
        state_bytes=4 * flow.words,
        inputs=count,
        bytes=len(data),
        input_sha=hashlib.sha256(data).hexdigest(),
        output_sha=hashlib.sha256(want).hexdigest(),
        mutation_rejected_at=bad,
        mismatches=0,
        comparisons=count * 3,
        native=native,
        obligations=len(result["obligations"]),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--random", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=61043)
    args = parser.parse_args()
    if not 0 <= args.random <= 200000:
        parser.error("choose 0..200000 random inputs per application")
    print(json.dumps({app: check(app, args.random, args.seed) for app in APPS}, indent=2))
