"""Retrospective upper bounds only. No selection, proposed source or scored candidate."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from axiom.core import Fault
from axiom.evaluate import run
from axiom.familiar import revise

from . import decoding
from .change_judge import clean
from .changes import CASES, prepared
from .ledger import get
from .trial import attempt

PROFILE = ("reason-python", "greedy-python", "sample-python")


def read(root):
    manifest = get(root / "manifest.json", "manifest")
    if manifest["study"] != decoding.STUDY:
        raise ValueError("unexpected study")
    answers = {}
    for job in manifest["order"]:
        if job["arm"] not in PROFILE:
            continue
        key = (job["task"], job["arm"])
        answer = attempt(root, job)
        if key in answers or answer["stage"] != "generated":
            raise ValueError("missing or duplicate answer")
        answers[key] = answer["reply"]
    if set(answers) != {(task.name, p) for task in CASES for p in PROFILE}:
        raise ValueError("incomplete")
    return answers


def outputs(task, answer, inputs):
    if answer["stop"] == "length" or answer.get("rejection"):
        return None
    try:
        d, _ = revise(task.base(), clean(answer["output"]), delta=True)
    except Fault as e:
        if e.code == "inconsistent" or e.info.get("detail", {}).get("code") in (
            "replay_mismatch",
            "solver_missing",
            "solver_error",
        ):
            raise
        return None
    return [run(d, args) for args in inputs]


def partition(values):
    return tuple(values.index(v) for v in values)


def direction(values):
    old = values[0]
    return (partition(values), tuple((v > old) - (v < old) for v in values))


def upper(old, proposals, want):
    if not proposals:
        return dict(whole=0, agreement=0, directed=0, pointwise=0)
    feasible = {}
    signed = {}
    pointwise = True
    for *values, expected in zip(old, *proposals, want, strict=True):
        # Shared outputs are fixed, including a shared wrong change.
        indices = (
            set(range(1, len(values))) if len(set(values[1:])) == 1 else set(range(len(values)))
        )
        admissible = {i for i in indices if values[i] == expected}
        pointwise &= bool(admissible)
        for groups, key in ((feasible, partition(values)), (signed, direction(values))):
            if key not in groups:
                groups[key] = admissible.copy()
            else:
                groups[key].intersection_update(admissible)
    return dict(
        whole=int(any(candidate == want for candidate in proposals)),
        agreement=int(all(feasible.values())),
        directed=int(all(signed.values())),
        pointwise=int(pointwise),
    )


def rows(root):
    answers = read(root)
    for task in CASES:
        plain, augmented, want = prepared(task)
        old = [args[-1] for args in augmented]
        out = [outputs(task, answers[task.name, p], plain) for p in PROFILE]
        for n in (1, 2, 3):
            use = [seq for seq in out[:n] if seq is not None]
            yield dict(
                kind="upper-bound",
                task=task.name,
                profiles=n,
                admitted=len(use),
                inputs=len(want),
                **upper(old, use, want),
            )


def report(path):
    expected = {(task.name, n) for task in CASES for n in (1, 2, 3)}
    counts = {n: Counter() for n in (1, 2, 3)}
    with path.open(encoding="ascii") as f:
        for row in csv.DictReader(f):
            n = int(row["profiles"])
            key = (row["task"], n)
            indicators = {k: int(row[k]) for k in ("whole", "agreement", "directed", "pointwise")}
            bits = list(indicators.values())
            if (
                key not in expected
                or row["kind"] != "upper-bound"
                or not 0 <= int(row["admitted"]) <= n
                or bits != sorted(bits)
                or not set(bits) <= {0, 1}
            ):
                raise ValueError("invalid row")
            expected.remove(key)
            counts[n].update(indicators)
    if expected:
        raise ValueError("missing rows")
    return dict(kind="upper-bound", eligible=False, counts=counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    if args.replay:
        with args.csv.open("x", encoding="ascii", newline="") as stream:
            for i, row in enumerate(rows(args.replay)):
                if not i:
                    w = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
                    w.writeheader()
                w.writerow(row)
    print(json.dumps(report(args.csv), sort_keys=True))


if __name__ == "__main__":
    main()
