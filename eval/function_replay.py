"""Diagnostic only. Submit the same Python proposals to a frozen Axiom function editor."""

import argparse
import csv
import tempfile
from collections import Counter
from pathlib import Path

from axiom.core import Fault, digest
from axiom.familiar import revise
from axiom.native import build

from .conventional import unfence
from .judge import encode
from .pilot import make_plan, read
from .pilot_tasks import GRADERS, catalog, definition, vectors
from .sandbox import execute


def replay(row, task, answer):
    response = answer["reply"]
    if response["stop"] == "length":
        return "truncated"
    try:
        candidate, _ = revise(definition(task), unfence(response["output"]))
    except Fault as e:
        if e.code == "inconsistent" or e.info.get("detail", {}).get("code") in (
            "solver_missing",
            "solver_error",
        ):
            raise
        return e.code
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        build(candidate, path)
        inputs = vectors(task)
        p = execute(path, "native", encode(inputs), argv=("--batch",))
        if p.status != "ok":
            return p.status
        expected = [str(GRADERS[row["task"]](*xs)).lower().encode() for xs in inputs]
        return "pass" if p.stdout.splitlines() == expected else "wrong"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    tasks = {t[0]: t for t in catalog()}
    rows = []
    for row in make_plan():
        if row["arm"] != "python":
            continue
        answer = read(args.trial / "answers" / (row["id"] + ".json"))
        if (
            any(row[k] != answer[k] for k in row)
            or digest("answer", {k: answer[k] for k in ("stage", "reply")}) != answer["answer_id"]
        ):
            raise ValueError("altered generation")
        rows.append({"task": row["task"], "outcome": replay(row, tasks[row["task"]], answer)})
    with args.out.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=("task", "outcome"), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(Counter(r["outcome"] for r in rows))


if __name__ == "__main__":
    main()
