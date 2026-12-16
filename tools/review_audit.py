"""Audit what happened after the first proved draft. Run after the final answers are sealed."""

import argparse
import csv
import textwrap
from pathlib import Path

from axiom.core import digest
from axiom.familiar import revise
from axiom.parse import parse
from axiom.preview import display, sample
from eval.cold import observations, review_transition
from eval.cold_review import REVIEW
from eval.ledger import get

from .candidate_behavior import compare


def inspect(cell, grade, lesson):
    """Recover every ready draft from the last successful write, independent of the model."""
    job = cell["job"]
    old = parse(lesson.source)
    latest = first = None
    n = visible = shown = writes = 0
    arm = job["arm"]
    for event in cell["session"]["events"]:
        q, r = event["request"], event["result"]
        if q.get("op") != "guide":
            continue
        if r.get("action") == "write":
            if first:
                writes += 1
            if "ref" in r.get("observation", {}):
                text = q["text"].strip().replace("\r\n", "\n").split(None, 1)[1]
                latest, _ = revise(old, textwrap.dedent(text))
                if (latest != old) != r["observation"]["changed"]:
                    raise ValueError("different revision")
        if not review_transition(r):
            continue
        if not latest or latest == old or r["observation"]["status"] != "proved":
            raise ValueError("missing edit")
        n += 1
        rows = sample(old, latest)
        expect = arm in ("preview", "review")
        text = display(old.names, [(x, *pair) for x, pair in rows.items()])
        if (
            not rows
            or expect != bool(q.get("preview"))
            or expect != (text in r["display"])
            or expect != ("old -> edit" in r["display"])
        ):
            raise ValueError("unexpected evidence")
        if not first:
            first = latest
            shown = len(rows)
            visible = sum(lesson.oracle(*x) != after for x, (_, after) in rows.items())
    final = cell["snapshot"]["after"]["source"]
    committed = grade["committed"]
    if committed and (latest != parse(final) or not first):
        raise ValueError("unexplained publication")
    first_errors = 0
    if first:
        a = compare(lesson, first.source())
        first_errors = a["regressed"] + a["missed"]
    if committed:
        b = compare(lesson, final)
        if bool(b["regressed"] + b["missed"]) != (grade["native"] == "wrong"):
            raise ValueError("native disagreement")
    return first.identity if first else None, dict(
        id=job["id"],
        ready=n,
        first_errors=first_errors,
        sample=shown,
        exposed=visible,
        writes_after=writes,
        changed_after=int(bool(committed and first != latest)),
    )


def audit(root):
    by_task = {}
    rows = []
    for cell in observations(root, REVIEW):
        job = cell["job"]
        record = get(root / "grades" / (job["id"] + ".json"), "cold-grade")
        if record["cell"] != digest("cell", cell) or record["result"]["id"] != job["id"]:
            raise ValueError("grade mismatch")
        token, row = inspect(cell, record["result"], REVIEW.case(job["task"]))
        by_task.setdefault(job["task"], []).append(token)
        rows.append((job["task"], row))
    for name, row in rows:
        keys = by_task[name]
        same = None not in keys and len(keys) == len(REVIEW.arms) and len(set(keys)) == 1
        yield {**row, "same_first": int(same)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    rows = list(audit(args.root))
    with args.out.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
