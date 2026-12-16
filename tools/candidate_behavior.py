"""Audit accepted and rejected commits independently. Publish counts only."""

import argparse
import csv
import runpy
from pathlib import Path

from axiom.core import digest
from axiom.evaluate import run
from axiom.parse import parse
from eval.cold import observations
from eval.ledger import get


def compare(lesson, source):
    old = parse(lesson.source)
    result = parse(source)
    if old.interface != result.interface or result.name != old.name:
        raise ValueError("unexpected signature")
    missed = regressed = improved = preserved = 0
    for args in lesson.domain():
        want = lesson.oracle(*args)
        before = run(old, args)
        after = run(result, args)
        if type(after) is not type(want) or type(before) is not type(want):
            raise ValueError("wrong return type")
        if before == want:
            if after == want:
                preserved += 1
            else:
                regressed += 1
        elif after == want:
            improved += 1
        else:
            missed += 1
    used = set(result.names).intersection(result.body.text(result.names).split())
    return dict(
        preserved=preserved,
        regressed=regressed,
        corrected=improved,
        missed=missed,
        all_names=used == set(result.names),
        same=old.identity == result.identity,
    )


def counts(root, design):
    for cell in observations(root, design):
        job = cell["job"]
        record = get(root / "grades" / (job["id"] + ".json"), "cold-grade")
        if record["cell"] != digest("cell", cell):
            raise ValueError("wrong grade")
        grade = record["result"]
        if not grade["committed"]:
            continue
        row = compare(design.case(job["task"]), cell["snapshot"]["after"]["source"])
        failures = row["missed"] + row["regressed"]
        successes = row["preserved"] + row["corrected"]
        if (
            grade["id"] != job["id"]
            or grade["native"] != ("wrong" if failures else "pass")
            or grade["inputs"] != failures + successes
        ):
            raise ValueError("native verdict differs")
        yield dict(id=job["id"], **row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    design = runpy.run_path(Path(__file__).with_name("candidate_cold.py"))["CANDIDATE"]
    data = list(counts(args.root, design))
    with args.csv.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=data[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    print("checked", len(data), "commits")
