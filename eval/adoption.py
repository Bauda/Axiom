"""Post-study diagnostics for 014. Count surface call markers without exporting answers."""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

from . import reapply
from .comparison import validate
from .trial import attempt, schedule


def markers(text):
    return {
        "prior": int(bool(re.search(r"\bprior\s*\(", text))),
        "original": int(bool(re.search(r"\boriginal\s*\(", text))),
        "previous": int(bool(re.search(r"\bprevious\s*\(", text))),
        "declaration": int(bool(re.search(r"(?m)^\s*def\s+\w+\s*\(", text))),
    }


def extract(trial, output):
    with output.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["id", *markers("")], lineterminator="\n")
        writer.writeheader()
        for row in schedule(reapply):
            entry = attempt(trial, row)
            if entry["stage"] != "generated":
                raise ValueError("incomplete trial")
            writer.writerow(dict(id=row["id"], **markers(entry["reply"]["output"])))


def counts(records, flags):
    validate(records, reapply)
    jobs = {row["id"]: row["arm"] for row in schedule(reapply)}
    presence = {a: Counter() for a in reapply.VIEWS}
    for r in flags:
        arm = jobs.pop(r["id"], None)
        if not arm or r.keys() != {"id", *markers("")}:
            raise ValueError("unexpected marker entry")
        values = {k: int(r[k]) for k in markers("")}
        if not set(values.values()) <= {0, 1}:
            raise ValueError("nonbinary marker")
        presence[arm].update(values)
    if jobs:
        raise ValueError("missing marker record")
    by_key = {(r["id"], r["view"]): r for r in records}
    losses = {}
    for pair in ("prior", "reuse", "light"):
        accepted = [r for r in records if r["view"] == "python-" + pair and r["outcome"] == "pass"]
        rejected = [
            q for r in accepted if (q := by_key[r["id"], "axiom-" + pair])["outcome"] != "pass"
        ]
        losses[pair] = {
            "python_pass": len(accepted),
            "lost": len(rejected),
            "axiom_only": sum(
                r["view"] == "axiom-" + pair
                and r["outcome"] == "pass"
                and by_key[r["id"], "python-" + pair]["outcome"] != "pass"
                for r in records
            ),
            "families": Counter(q["family"] for q in rejected),
            "outcome": Counter(
                "/".join(filter(None, (q["outcome"], q["cause"]))) for q in rejected
            ),
        }
    return {"surface_markers": presence, "shared_answer_losses": losses}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("markers", type=Path)
    parser.add_argument("--private", type=Path, help="extract markers to a new file from a trial")
    args = parser.parse_args()
    if args.private:
        extract(args.private, args.markers)
    with (
        args.records.open("r", encoding="ascii") as f,
        args.markers.open("r", encoding="ascii") as g,
    ):
        print(json.dumps(counts(list(csv.DictReader(f)), csv.DictReader(g)), indent=2))


if __name__ == "__main__":
    main()
