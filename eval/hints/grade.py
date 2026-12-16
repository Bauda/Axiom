"""Independently execute every distinct selection only after the whole schedule is sealed."""

import argparse
import csv
import time
from pathlib import Path

from axiom import VERSION
from axiom.compose import amended
from axiom.core import digest
from axiom.modules import execute, resolve
from axiom.wiring import connect

from ..ledger import get
from ..rewire.dialogue import DEADLINE
from ..rewire.grade import behavior, tables
from ..rewire.public import project
from ..rewire.study import inventory
from .choose import roster, validate


def execute_one(t, r, data):
    start = time.monotonic()
    doc = project(t)
    expr = r["expression"]
    proof = connect(doc, t["target"], expr, {"examples": t["examples"]})
    if proof["status"] != "proved" or proof["snapshot"] != r["snapshot"]:
        raise ValueError("unreproducible selection")
    module = resolve(amended(doc, t["target"], proof["replacement"]))
    if module.snapshot != r["snapshot"]:
        raise ValueError("reloaded a different module")
    observations = [execute(module, x) for x in data[0]]
    run = behavior(t, "axiom", expr, data)
    if run["digest"] != digest("rewire-result", observations):
        raise RuntimeError("interpreter and isolated executable disagree")
    return dict(
        outcome=run["stage"],
        inputs=run["inputs"],
        missed=run["missed"],
        regressed=run["regressed"],
        output_digest=run["digest"],
        native_ms=1000 * run["seconds"],
        grade_ms=1000 * (time.monotonic() - start),
    )


def evidence(rows, tasks, data):
    seen = {}
    for i, r in enumerate(rows):
        if i % 76 == 0:
            print(i, "of", len(rows), len(seen), "distinct", flush=True)
        k = r["task"]
        if not r["snapshot"]:
            grade = dict(
                outcome=r["status"],
                inputs=0,
                missed=None,
                regressed=None,
                output_digest="",
                native_ms=0.0,
                grade_ms=0.0,
            )
        else:
            key = k, r["snapshot"]
            if key not in seen:
                seen[key] = r["expression"], execute_one(tasks[k], r, data[k])
            expr, grade = seen[key]
            if expr != r["expression"]:
                raise RuntimeError("ambiguous snapshot")
        report = {name: value for name, value in r.items() if name not in ("expression", "seconds")}
        charged = r["seconds"] * 1000 + r["search_ms"] + grade["grade_ms"]
        row = dict(**report, **grade, first_ms=r["seconds"] * 1000, total_ms=charged)
        if charged > 1000 * DEADLINE:
            row["outcome"] = "deadline"
        yield {
            key: round(value, 4) if type(value) is float else value for key, value in row.items()
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seal", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    batch = get(args.seal, "053-selections")
    if batch["compiler"] != VERSION:
        raise ValueError("changed compiler")
    tasks, menus = inventory()
    validate(batch["rows"], tasks, roster(tasks, menus))
    rows = list(evidence(batch["rows"], tasks, tables(tasks)))
    with args.csv.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("checked", len(rows), "decisions")


if __name__ == "__main__":
    main()
