"""Audit the public 054 rows and resample matched tasks within installation history."""

import argparse
import csv
import json
import random
import runpy
from pathlib import Path

from eval.cold import compare


def interval(rows, fresh, a, b):
    selected = {}
    upgrades = {}
    for row in rows:
        name = row["task"]
        if name in fresh and row["arm"] in (a, b):
            if name in upgrades and row["upgrade"] != upgrades[name]:
                raise ValueError("unpaired history")
            if row["arm"] in selected.setdefault(name, {}):
                raise ValueError("duplicate arm")
            upgrades[name] = row["upgrade"]
            selected[name][row["arm"]] = row["outcome"] == "pass"
    if set(selected) != fresh or any(set(v) != {a, b} for v in selected.values()):
        raise ValueError("missing pair")
    effects = {k: v[a] - v[b] for k, v in selected.items()}
    blocks = [
        [effects[k] for k in sorted(fresh) if upgrades[k] == flag] for flag in ("False", "True")
    ]
    if list(map(len, blocks)) != [6, 6]:
        raise ValueError("unexpected group size")
    rng = random.Random(540733)
    totals = sorted(
        sum(rng.choice(block) for block in blocks for _ in block) for _ in range(10_000)
    )
    return dict(
        gained=sum(v == 1 for v in effects.values()),
        lost=sum(v == -1 for v in effects.values()),
        points=round(100 * sum(effects.values()) / len(fresh), 3),
        interval=[round(100 * totals[i] / len(fresh), 3) for i in (250, 9749)],
    )


def stats(path, design):
    result = compare(path, design)
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    result["matched_fresh"] = {
        a + "_vs_" + b: interval(rows, design.fresh, a, b)
        for a, b in (("guide", "packet"), ("goal", "guide"))
    }
    return result


def audit(path, commit_path, design):
    """Post hoc check of the public, count-only interpretation of every commit."""
    with path.open(newline="", encoding="ascii") as file:
        expected = {r["id"]: r for r in csv.DictReader(file) if r["committed"] == "True"}
    result = {}
    with commit_path.open(newline="", encoding="ascii") as file:
        for record in csv.DictReader(file):
            row = expected.pop(record["id"], None)
            if not row:
                raise ValueError("foreign commit")
            lesson = design.case(row["task"])
            parts = {k: int(record[k]) for k in ("regressed", "corrected", "preserved", "missed")}
            good = not (parts["regressed"] or parts["missed"])
            if (
                any(n < 0 for n in parts.values())
                or sum(parts.values()) != int(row["inputs"])
                or sum(parts.values()) != len(lesson.domain())
                or row["native"] != ("pass" if good else "wrong")
                or any(record[k] not in ("True", "False") for k in ("all_names", "same"))
            ):
                raise ValueError("invalid interpretation")
            stage = "fresh" if lesson.name in design.fresh else "repeat"
            acc = result.setdefault(
                stage + "_" + row["arm"],
                dict(
                    commits=0,
                    wrong=0,
                    damaged=0,
                    wrong_all_names=0,
                    unchanged=0,
                    **dict.fromkeys(parts, 0),
                ),
            )
            acc["commits"] += 1
            acc["wrong"] += not good
            acc["damaged"] += bool(parts["regressed"])
            acc["wrong_all_names"] += not good and record["all_names"] == "True"
            acc["unchanged"] += record["same"] == "True"
            for k, n in parts.items():
                acc[k] += n
    if expected:
        raise ValueError("missing commit")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--commits", type=Path)
    args = parser.parse_args()
    candidate = runpy.run_path(Path(__file__).with_name("candidate_cold.py"))["CANDIDATE"]
    report = stats(args.file, candidate)
    if args.commits:
        report["commits"] = audit(args.file, args.commits, candidate)
    print(json.dumps(report, indent=2, sort_keys=True))
