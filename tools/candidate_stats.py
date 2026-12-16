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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    candidate = runpy.run_path(Path(__file__).with_name("candidate_cold.py"))["CANDIDATE"]
    print(json.dumps(stats(args.file, candidate), indent=2, sort_keys=True))
