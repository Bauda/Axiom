"""Cross-check the new installation exercises in an isolated Linux judge."""

import json
import runpy
import tempfile
from pathlib import Path

from axiom.evaluate import run
from axiom.native import build
from axiom.parse import parse
from axiom.verify import verify
from eval.change_judge import test as execute_reference

# Evaluator only. No import from the capture runner or the wheel.
ANSWERS = {
    "reserve": "sub stock min spend sub stock min stock 5",
    "night": "or ge mod hour 24 22 lt mod hour 24 6",
    "cycle": "if eq length 0 0 to_u8 mod add to_u32 index 1 to_u32 length",
    "beacon": "if alarm 4 add if ready 1 0 if active 2 0",
    "bundle": "min 15 mul div units 10 if voucher 2 1",
    "blend": "to_u8 div add mul to_u32 foreground 3 to_u32 background 4",
    "channelpair": "bxor band raw 7 shr raw 5",
    "tally": "if a ne b c and b c",
    "parcel": "or eq code 17 or eq code 33 eq code 65",
    "stairs": "add div amount 16 if gt amount 200 3 0",
    "blink": "ne lt mod frame 5 2 reverse",
    "settle": "if le due paid 0 if le sub due paid 2 0 sub due paid",
}


def reference(lesson):
    definition = parse(lesson.source).put(ANSWERS[lesson.name])
    proof = verify(definition)
    if proof["status"] != "proved":
        raise ValueError((lesson.name, proof))
    return definition


def check(lesson):
    row = lesson.admission()
    definition = reference(lesson)
    cases = lesson.domain()
    old = parse(lesson.source)
    expected = [lesson.oracle(*v) for v in cases]
    observed = [run(definition, v) for v in cases]
    if observed != expected or any(
        type(a) is not type(b) for a, b in zip(observed, expected, strict=True)
    ):
        raise ValueError(lesson.name)
    changed = sum(run(old, v) != y for v, y in zip(cases, expected, strict=True))
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        build(definition, path)
        native = execute_reference(path, "native", cases, expected)
    if not changed or native["outcome"] != "pass" or native["cases"] != len(cases):
        raise ValueError((lesson.name, changed, native["outcome"]))
    return {**row, "changed": changed, "interpreter": len(cases), "native": native["cases"]}


if __name__ == "__main__":
    lessons = runpy.run_path(Path(__file__).with_name("candidate_cold.py"))["FRESH"]
    if {t.name for t in lessons} != set(ANSWERS):
        raise ValueError("answer inventory")
    for item in lessons:
        print(json.dumps(check(item), sort_keys=True), flush=True)
