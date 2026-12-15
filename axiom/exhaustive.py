"""Check a complete small scalar domain using only the concrete semantics."""

import hashlib
import itertools
import math
import time
from pathlib import Path

from . import VERSION
from .core import BOUNDS, Fault, digest
from .evaluate import evaluate, run

MAX_ROWS = 65536


def cardinality(d):
    return math.prod(2 if t == "bool" else BOUNDS[t][1] - BOUNDS[t][0] + 1 for t in d.types)


def complete(d, timeout_ms=3000):
    """Two passes preserve the priority of totality of pre over any body failure."""
    started = time.perf_counter_ns()
    deadline = started + timeout_ms * 1_000_000
    total = cardinality(d)
    checked = admitted = executed = 0
    inputs = dict(
        definition=d.identity,
        version=VERSION,
        method="enumerate-v1",
        timeout_ms=timeout_ms,
        source={
            f: hashlib.sha256(Path(__file__).with_name(f).read_bytes()).hexdigest()
            for f in ("core.py", "evaluate.py", "exhaustive.py")
        },
    )

    def finish(status, **more):
        return dict(
            status=status,
            scope="all scalar inputs",
            method="enumerate",
            key=digest("verification", inputs),
            domain=total,
            pre_checked=checked,
            admitted=admitted,
            executed=executed,
            solver_calls=0,
            timeout_ms=timeout_ms,
            ms=round((time.perf_counter_ns() - started) / 1e6, 3),
            **more,
        )

    def rejected(xs, e):
        if e.code not in ("zero_divisor", "overflow", "shift_range", "postcondition"):
            return finish("unsupported", **e.json())
        try:
            run(d, xs)
        except Fault as second:
            if (e.at, e.code) == (second.at, second.code):
                return finish(
                    "refuted",
                    **e.json(),
                    witness=dict(zip(d.names, xs, strict=True)),
                    replayed=True,
                )
        return finish("inconsistent", code="replay_mismatch")

    if d.holes:
        return finish("unsupported", code="hole", at=d.holes[0]["at"])
    if total > MAX_ROWS:
        return finish("unsupported", code="limit", resource="enumeration", maximum=MAX_ROWS)
    # Construct only after bounding the exact product, including the arity-zero case.
    columns = [
        (False, True) if t == "bool" else range(BOUNDS[t][0], BOUNDS[t][1] + 1) for t in d.types
    ]
    valid = []
    for xs in itertools.product(*columns):
        if time.perf_counter_ns() >= deadline:
            return finish("unknown", code="timeout")
        try:
            ok = evaluate(d.pre, xs, "pre")
        except Fault as e:
            return rejected(xs, e)
        checked += 1
        if ok:
            valid.append(xs)
            admitted += 1
    if time.perf_counter_ns() >= deadline:
        return finish("unknown", code="timeout")
    if not valid:
        return finish("refuted", code="vacuous", at="pre")
    for xs in valid:
        if time.perf_counter_ns() >= deadline:
            return finish("unknown", code="timeout")
        try:
            run(d, xs)
        except Fault as e:
            return rejected(xs, e)
        executed += 1
    if time.perf_counter_ns() >= deadline:
        return finish("unknown", code="timeout")
    if checked != total or admitted != executed:
        return finish("inconsistent", code="replay_mismatch")
    return finish("proved")
