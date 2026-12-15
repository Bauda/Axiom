"""Executable tutorials. The compiler has no fixture-specific rules."""

import hashlib
import random
import subprocess
import tempfile
from pathlib import Path

from .core import Fault
from .evaluate import run
from .native import build
from .parse import parse
from .verify import verify

MIDPOINT = """def midpoint lo:u32 hi:u32 -> u32
effects pure
pre le lo hi
post eq int result div add int lo int hi 2
body ?
"""
RETRY = """def retry tries:u32 cap:u32 -> u32
effects pure
post eq int result min int cap mul int tries 3
body ?
"""
LIMIT = 2**32 - 1
SEED = 3017


def batch(exe, cases):
    data = "".join(" ".join(str(x).lower() for x in args) + "\n" for args in cases)
    proc = subprocess.run(
        [str(exe), "--batch"], input=data, text=True, capture_output=True, timeout=30
    )
    lines = proc.stdout.splitlines()
    if proc.returncode or len(lines) != len(cases):
        raise Fault("comparison", exit=proc.returncode, expected=len(cases), actual=len(lines))
    return lines


def tutorial(name):
    if name == "midpoint":
        sketch = parse(MIDPOINT)
        wrong = "div add lo hi 2"
        solution = "add lo div sub hi lo 2"

        def oracle(x, y):
            return str((x + y) // 2) if x <= y else "!3"
    elif name == "retry":
        sketch = parse(RETRY)
        wrong = "min cap mul tries 3"
        solution = "if gt tries div cap 3 cap mul tries 3"

        def oracle(x, y):
            return str(min(x * 3, y))
    else:
        raise Fault("usage", expected="midpoint or retry")
    bad = sketch.put(wrong)
    rejection = verify(bad)
    if (
        rejection.get("code") != "overflow"
        or rejection.get("status") != "refuted"
        or not rejection.get("replayed")
    ):
        raise Fault(
            "comparison" if rejection["status"] in ("proved", "inconsistent") else "unverified",
            detail=rejection,
        )
    valid = sketch.put(solution)
    proof = verify(valid)
    if proof["status"] != "proved":
        raise Fault("unverified", detail=proof)
    rng = random.Random(SEED)
    values = [0, 1, 2, 3, 2**31, LIMIT - 1, LIMIT]
    cases = [(a, b) for a in values for b in values]
    cases.extend((rng.getrandbits(32), rng.getrandbits(32)) for _ in range(4096))
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "demo.exe"
        meta = build(valid, exe)
        try:
            build(bad, exe)
        except Fault as e:
            if e.code != "unverified" or e.info["detail"].get("code") != "overflow":
                raise
        else:
            raise Fault("comparison", reason="accepted refuted edit")
        if hashlib.sha256(exe.read_bytes()).hexdigest() != meta["sha256"]:
            raise Fault("comparison", reason="artifact changed")
        lines = batch(exe, cases)
    rejected = 0
    for args, actual in zip(cases, lines, strict=True):
        expected = oracle(*args)
        try:
            reference = str(run(valid, args))
        except Fault as e:
            if e.code != "precondition":
                raise
            rejected += 1
            reference = "!3"
        if expected != actual or actual != reference:
            raise Fault(
                "comparison", inputs=args, expected=expected, native=actual, evaluator=reference
            )
    return {
        "status": "passed",
        "example": name,
        "bad_edit": wrong,
        "rejection": rejection,
        "edit": solution,
        "proof": proof,
        "artifact": meta["sha256"],
        "artifact_preserved": True,
        "seed": SEED,
        "cases": len(cases),
        "precondition_rejections": rejected,
        "mismatches": 0,
        "sample": [
            {"inputs": args, "actual": lines[i]}
            for i, args in enumerate(cases[:49])
            if i in (0, 6, 9, 16, 32, 42, 48)
        ],
    }
