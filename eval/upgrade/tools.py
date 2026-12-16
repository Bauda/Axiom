"""Isolated checks for both adapters and the new decision. No feature oracles."""

import contextlib
import tempfile
import time
from pathlib import Path

from axiom.core import Fault
from axiom.module_native import build_module
from axiom.modules import execute, resolve
from axiom.revision import Editor
from axiom.verify import Budget

from ..rewire.tools import message, wire
from ..sandbox import execute as isolated
from .conventional import execute as conventional
from .conventional import parse_output, slots_ok
from .public import DECISION, LANGS, READOUT, labels, manual, project

ARCHIVE = tuple((n,) for n in range(256))


@contextlib.contextmanager
def meter():
    """Charge every actual query, including setup and native rebuild, in this single-thread judge."""
    original = Budget.query
    counts = {"solver_calls": 0, "solver_ns": 0}

    def timed(budget, *terms):
        before = budget.calls
        start = time.perf_counter_ns()
        try:
            return original(budget, *terms)
        finally:
            counts["solver_ns"] += time.perf_counter_ns() - start
            counts["solver_calls"] += budget.calls - before

    Budget.query = timed
    try:
        yield counts
    finally:
        Budget.query = original


def diagnostic(error):
    if error.get("status") in ("inconsistent", "unsupported") or error.get("code") in (
        "solver_error",
        "solver_missing",
        "replay_mismatch",
        "inconsistent",
    ):
        raise RuntimeError("unavailable proof or inconsistent replay")
    if "detail" in error and isinstance(error["detail"], dict):
        return diagnostic(error["detail"])
    keys = ("code", "at", "name", "expected", "actual", "op", "witness", "binding", "obligation")
    return message(str({k: error[k] for k in keys if k in error}))


def axiom_program(task, slots, original):
    doc = project(task) if original else manual(task, slots)
    editor = Editor(doc, DECISION)
    answer = editor.request(dict(op="formula", base=0, text=slots["decision"]))
    if answer["status"] not in ("proved", "unchanged"):
        return dict(stage="verify", detail=diagnostic(answer))
    return dict(stage="proved", document=editor.document())


def axiom(task, slots, original, inputs, work, feedback):
    try:
        result = axiom_program(task, slots, original)
    except Fault as e:
        return dict(stage="verify", detail=diagnostic(e.json()))
    if result["stage"] != "proved":
        return result
    doc = result["document"]
    module = resolve(doc)
    out = {"stage": "executed", "snapshot": module.snapshot}
    for key, entry, tests, hi in (
        ("archive", READOUT, ARCHIVE, 65535),
        ("outputs", DECISION, inputs, 255),
    ):
        reference = [execute(module, xs, entry) for xs in tests]
        if not feedback:
            target = work / key
            build_module(resolve({**doc, "entry": entry}), target)
            run = isolated(target, "native", b"".join(wire(xs) for xs in tests), argv=("--batch",))
            if run.status != "ok" or parse_output(run.stdout, len(tests), hi) != reference:
                raise RuntimeError("native Axiom output differs from interpreter")
        out[key] = reference
    return out


def evaluate(task, lang, slots, inputs, *, original=False, feedback=False):
    if lang not in LANGS:
        raise ValueError("language")
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as work, meter() as count:
        try:
            slots_ok(task, lang, slots, original)
        except (ValueError, RecursionError) as e:
            result = dict(stage="format", detail=message(str(e)))
        else:
            if lang == "axiom":
                result = axiom(task, slots, original, inputs, Path(work), feedback)
            else:
                lines = [wire(xs) for xs in (*ARCHIVE, *inputs)]
                result = conventional(task, lang, slots, original, lines, Path(work))
    return {**result, **count, "seconds": time.monotonic() - start}


def check(task, lang, slots):
    inputs = [tuple(xs) for xs, _ in task["examples"]]
    result = evaluate(task, lang, slots, inputs, feedback=True)
    if result["stage"] != "executed":
        return result
    actual = result.pop("archive")
    computed = result.pop("outputs")
    changed = []
    for n, (expected, observed) in enumerate(zip(task["compatibility"], actual, strict=True)):
        if expected != observed:
            for name, want, got in zip(
                labels(task), divmod(expected, 256), divmod(observed, 256), strict=True
            ):
                if want != got and not any(m.startswith(name + "(") for m in changed):
                    changed.append(f"{name}({n}) expected {want}, got {got}")
    wrong = [
        f"decision{tuple(xs)} expected {y}, got {v}"
        for (xs, y), v in zip(task["examples"], computed, strict=True)
        if v != y
    ]
    return dict(
        **{k: v for k, v in result.items() if k != "stage"},
        stage="compatibility" if changed else "example" if wrong else "passed",
        detail=message(". ".join([*changed, *wrong])),
        compatible=not changed,
        feature_examples=not wrong,
    )
