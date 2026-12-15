"""Diagnostic only. Submit the same full functions to Axiom's verified change interface."""

import argparse
import csv
import time
from collections import Counter
from pathlib import Path

from eval import decoding
from eval.change_judge import grade_one
from eval.changes import prepared
from eval.ledger import get
from eval.trial import TASKS, attempt, verdict


def transfer(root):
    m = get(root / "manifest.json", "manifest")
    if m["study"] != decoding.STUDY:
        raise ValueError("unexpected study")
    for job in m["order"]:
        if not job["arm"].endswith("-python"):
            continue
        t = TASKS[job["task"]]
        a = attempt(root, job)
        if a["messages"] != decoding.request(t, job["arm"]) or a["stage"] != "generated":
            raise ValueError("changed request or missing answer")
        [view] = decoding.VIEWS[job["arm"]]
        old = verdict(root, job, view, a)
        data = prepared(t)
        start = time.monotonic()
        g = grade_one(t, "axiom-transfer", a, data)
        yield dict(
            kind="replay",
            task=t.name,
            method=view,
            id=job["id"],
            python=old["outcome"],
            axiom=g["outcome"],
            cause=g.get("detail", {}).get("detail", {}).get("code", ""),
            grade_ms=round((time.monotonic() - start) * 1000, 3),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with args.out.open("x", encoding="ascii", newline="") as stream:
        counts = Counter()
        for i, row in enumerate(transfer(args.trial)):
            if not i:
                writer = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            stream.flush()
            counts[row["method"], row["python"], row["axiom"]] += 1
    print(counts)


if __name__ == "__main__":
    main()
