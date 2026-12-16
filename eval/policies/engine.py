"""Compile and evaluate complete transition tables in the external judge."""

import hashlib
import tempfile
import time
from pathlib import Path

from axiom.flow_native import compile_flow
from axiom.native import deliver, link_with

from ..conventional import compile_rust
from ..sandbox import execute
from .render import program

DRIVER = Path(__file__).with_name("step.c")


def line(values):
    return (" ".join(str(int(v)) for v in values) + "\n").encode()


def compile_policy(path, flow, language, override=None):
    """Use exactly the same build for public example checks and final judging."""
    if language == "axiom":
        if (
            override is not None
            or len(flow.tables) != 1
            or flow.tables[0].rows != 1
            or len(flow.outputs) != 2
            or flow.text
        ):
            raise ValueError("only closed policy applications")
        obj = compile_flow(flow)
        flags = [f"INPUTS={len(flow.inputs)}", f"CELLS={len(flow.cells)}"]
        deliver(obj, path, lambda dest: link_with(obj, dest, DRIVER, flags))
    elif language in ("rust", "python"):
        code = program(flow, language == "rust", override, driver=True)
        if language == "rust":
            if compile_rust(code, path):
                return False
        else:
            path.write_text(code, encoding="utf-8")
    else:
        raise ValueError(language)
    return True


def tested(flow, language, data, expected, override=None, *, previous=None):
    """Caller owns the oracle. The isolated candidate receives only input tuples."""
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        if not compile_policy(path, flow, language, override):
            return {"outcome": "compile_error", "build_s": time.monotonic() - start}
        build = time.monotonic() - start
        result = execute(path, "python" if language == "python" else "native", data, wall=4)
        outcome = result.status
        details = {}
        if outcome == "ok":
            outcome = "pass" if result.stdout == expected else "wrong"
            if previous is not None:
                details = mismatches(previous, expected, result.stdout)
        return {
            **details,
            "outcome": outcome,
            "build_s": build,
            "run_s": result.elapsed,
            "input_bytes": len(data),
            "output_bytes": len(result.stdout),
            "candidate_id": hashlib.sha256(path.read_bytes()).hexdigest(),
            "observed": hashlib.sha256(result.stdout).hexdigest(),
            "cases": data.count(b"\n"),
        }


def mismatches(previous, expected, observed):
    old = previous.splitlines(keepends=True)
    target = expected.splitlines(keepends=True)
    got = observed.splitlines(keepends=True)
    if len(old) != len(target):
        raise ValueError("oracle length")
    if len(got) != len(old):
        return {}
    regressions = missed = 0
    for a, b, c in zip(old, target, got, strict=True):
        if b != c:
            if a == b:
                regressions += 1
            else:
                missed += 1
    return {"regressions": regressions, "missed": missed}
