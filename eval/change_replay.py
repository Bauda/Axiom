"""Non-confirmatory replay with the current compiler. Never edit the original trial."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from axiom.core import digest

from .change_judge import grade_one
from .changes import CASES, prepared
from .ledger import get
from .trial import attempt, schedule, verdict

SOURCE_007 = "6c26e7b0a8bd61e451fd6bab7740be0258fc11a2ac0a0e8bf6a57e6a5dd11f52"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    m = get(args.trial / "manifest.json", "manifest")
    if (
        m.get("kind") != "empirical"
        or digest("sources", m["sources"]) != SOURCE_007
        or m["order"] != schedule()
    ):
        raise ValueError("expected the original change trial")
    tasks = {t.name: t for t in CASES}
    active = None
    rows = []
    for job in m["order"]:
        if job["arm"] not in ("short", "delta"):
            continue
        t = tasks[job["task"]]
        if active != t.name:
            data = prepared(t)
            active = t.name
        a = attempt(args.trial, job)
        view = "axiom-" + job["arm"]
        grade = grade_one(t, view, a, data)
        old = verdict(args.trial, job, view, a)
        rows.append(
            {"task": t.name, "view": view, "initial": old["outcome"], "replay": grade["outcome"]}
        )
    with args.out.open("x", newline="") as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    print(Counter((r["view"], r["replay"]) for r in rows))
    print([r for r in rows if r["initial"] != r["replay"]])


if __name__ == "__main__":
    main()
