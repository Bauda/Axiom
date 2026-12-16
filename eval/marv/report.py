"""Reproduce the primary comparison and compare with independent no-model edits."""

import argparse
import csv
import json
from pathlib import Path

from axiom.core import digest
from eval.comparison import task_means, validate
from eval.policies.study import by_application
from eval.session_report import generation

from . import study
from .baseline import FIRST
from .interface import ARMS, CASES


def read(path):
    with path.open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def baseline(rows):
    admitted = {r["task"]: r for r in read(study.ADMISSION)}
    missing = {(name, arm) for name in admitted for arm in ARMS}
    ids = {}
    outputs = {}
    costs = {}
    for row in rows:
        t, arm = row["task"], row["arm"]
        if (t, arm) not in missing:
            raise ValueError("foreign or duplicate baseline")
        missing.remove((t, arm))
        spec = admitted[t]
        observed = row["observed"]
        n = int(spec["inputs"])
        reg, miss = int(row["regressions"]), int(row["missed"])
        passed = int(row["passed"])
        prepare, grade = int(row["prep_ns"]), int(row["grade_ns"])
        seconds = (prepare + grade) / 1e9
        if (
            ids.setdefault(t, row["first_id"]) != row["first_id"]
            or outputs.setdefault(t, observed) != observed
            or len(bytes.fromhex(observed)) != 32
            or int(row["cases"]) != n
            or passed != int(observed == spec["oracle"])
            or passed != int(reg + miss == 0)
            or not 0 <= reg <= int(spec["preserve"])
            or not 0 <= miss <= int(spec["change"])
            or min(prepare, grade) <= 0
            or seconds > 90
            or not 0 <= float(row["solver_ms"]) <= prepare / 1e6 + 0.01
            or int(row["queries"]) < 1
        ):
            raise ValueError("invalid no-model record")
        costs[t, arm + "-first"] = (passed, 0, seconds)
    if missing or digest("language-062-first", ids) != FIRST:
        raise ValueError("missing or different first choices")
    return costs


def report(attempts, first):
    validate(attempts, study)
    methods = task_means(attempts)
    base = baseline(first)
    methods.update(base)
    primary = by_application(methods, "infix-recovery", "marv-recovery", CASES)["all_apps"]
    firsts = {}
    for arm in ARMS:
        b = arm + "-first"
        total = sum(methods[t.name, b][0] for t in CASES)
        seconds = sum(methods[t.name, b][2] for t in CASES)
        firsts[arm] = dict(
            passed=total,
            attempts=len(CASES),
            seconds=round(seconds, 5),
            tokens=0,
            seconds_per_pass=round(seconds / total, 6) if total else None,
            comparisons={
                a: by_application(methods, a, b, CASES)["all_apps"] for a in study.VIEWS[arm]
            },
        )
    for r in attempts:
        if r["chosen"] == "first" and r["outcome"] != "timeout":
            stem = r["generation"] + "-first"
            if methods[r["task"], stem][0] != int(r["outcome"] == "pass"):
                raise ValueError("recovery differs from baseline")
    return dict(
        paid=0,
        generation=generation(attempts),
        primary=primary,
        gate=primary["points"][0] >= 5 and primary["points"][1] > 0,
        no_model=firsts,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("attempts", type=Path)
    p.add_argument("first", type=Path)
    args = p.parse_args()
    print(json.dumps(report(read(args.attempts), read(args.first)), indent=2))
