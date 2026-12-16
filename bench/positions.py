"""Descriptive controls on the frozen 031 selections. Cannot choose new candidates."""

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean

from eval.comparison import validate
from eval.review import study
from eval.review.capacity import cluster


def load(name):
    with Path(f"research/031-{name}.csv").open(encoding="ascii") as f:
        return list(csv.DictReader(f))


def position(row, grades):
    task = study.LOOKUP[row["task"]]
    options = study.choices(task, row["generation"])
    if sorted(options) != list(range(1, len(grades) + 1)) or set(grades) - set("01"):
        raise ValueError("unmatched menu")
    choice = int(row["selected"]) if row["selected"] else None
    digit = options.index(choice) + 1 if choice else 0
    right = {i for i, index in enumerate(options, 1) if grades[index - 1] == "1"}
    if grades and (digit in right) != (row["outcome"] == "pass"):
        raise ValueError("selected answer disagrees with table")
    return task.public["app"], row["seed"], len(options), digit, right


def analyze(rows, grades):
    if set(grades) != set(study.LOOKUP):
        raise ValueError("missing or foreign menu")
    summary = {}
    for view in ("axiom-ranked", "axiom-shuffled", "axiom-quick"):
        controls = [position(r, grades[r["task"]]) for r in rows if r["view"] == view]
        controls = [c for c in controls if c[2]]
        same = [c for c in controls if c[2] == 6]
        # Hold seed fixed and take display positions (including no answer) from
        # all the six-way decisions in other applications. No refit on outcomes.
        transfer = sum(
            mean(d in right for a, s, _, d, _ in same if a != app and s == seed)
            for app, seed, _, _, right in same
        )
        summary[view] = {
            "displayed": Counter(d for _, _, _, d, _ in controls),
            "correct_tasks_at_position": Counter(
                d for _, s, _, _, right in controls if int(s) == study.SEEDS[0] for d in right
            ),
            "six_way": len(same),
            "actual": sum(d in right for _, _, _, d, right in same),
            "other_application_position": round(transfer, 4),
            "uniform": sum(len(right) for _, _, _, _, right in same) / 6,
        }
    first = [
        (
            study.LOOKUP[r["task"]].public["app"],
            int(grades[r["task"]].startswith("1")) - int(r["outcome"] == "pass"),
        )
        for r in rows
        if r["view"] == "python-located"
    ]
    summary["first_minus_python"] = cluster(first)
    return summary


if __name__ == "__main__":
    rows = load("attempts")
    validate(rows, study)
    table = load("capacity")
    grades = {t["task"]: t["answers"] for t in table}
    if len(grades) != len(table):
        raise ValueError("duplicate task")
    print(json.dumps(analyze(rows, grades), indent=2, sort_keys=True))
