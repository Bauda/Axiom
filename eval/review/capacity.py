"""Grade the fixed development menus after the final model answers are sealed."""

import argparse
import csv
import json
import math
import random
import statistics
import time
from collections import defaultdict
from pathlib import Path

from ..analysis import percentile
from ..comparison import validate
from . import study
from .admission import prepare
from .grading import evaluate
from .study import ADMISSION, ASSISTANCE, CASES


def collect():
    with ADMISSION.open() as f:
        approved = {r["task"]: r for r in csv.DictReader(f)}
    for t in CASES:
        info = ASSISTANCE[t.name]
        options = len(info["report"]["choices"])
        data = prepare(t, approved[t.name])
        results = []
        first_ms = ""
        for index in range(1, options + 1):
            start = time.monotonic()
            g = evaluate(t, "ranked", "axiom", str(index), data)
            duration = time.monotonic() - start
            if (
                g["outcome"] not in ("pass", "wrong")
                or "regressions" not in g
                or g["selected"] != index
            ):
                raise ValueError((t.name, index, g["outcome"]))
            if index == 1:
                first_ms = round(duration * 1000, 3)
            results.append("1" if g["outcome"] == "pass" else "0")
        yield dict(
            task=t.name,
            app=t.public["app"],
            answers="".join(results),
            prep_ms=info["prep_ms"],
            first_ms=first_ms,
        )


def cluster(items):
    groups = defaultdict(list)
    for app, x in items:
        groups[app].append(x)
    if not groups:
        return None
    values = list(groups.values())

    def change(draw):
        return 100 * statistics.mean(x for v in draw for x in v)

    rng = random.Random(31037)
    draws = [change(rng.choices(values, k=len(values))) for _ in range(10000)]
    return [
        round(x, 4) for x in (change(values), percentile(draws, 0.025), percentile(draws, 0.975))
    ]


def analyze(rows, records):
    if [r["task"] for r in rows] != [t.name for t in CASES]:
        raise ValueError("foreign tasks")
    first = total = capacity = available = seconds = expected = 0
    menu = {}
    for t, row in zip(CASES, rows, strict=True):
        info = ASSISTANCE[t.name]
        items = row["answers"]
        if (
            len(items) != len(info["report"]["choices"])
            or set(items) - set("01")
            or row["app"] != t.public["app"]
            or float(row["prep_ms"]) != info["prep_ms"]
            or bool(items) != (row["first_ms"] != "")
            or (items and not 0 < float(row["first_ms"]) < 90000)
        ):
            raise ValueError("different menu")
        total += len(items)
        first += int(items.startswith("1"))
        capacity += int("1" in items)
        available += int(bool(items))
        expected += items.count("1") / len(items) if items else 0
        seconds += (info["prep_ms"] + float(row["first_ms"] or 0)) / 1000
        menu[t.name] = items
    result = dict(
        tasks=len(rows),
        available=available,
        options=total,
        first=first,
        capacity=capacity,
        expected_uniform=expected,
        first_s=seconds,
        first_s_per_pass=seconds / first if first else None,
    )
    for view in ("axiom-ranked", "axiom-shuffled", "axiom-quick", "python-ranked"):
        dist = []
        retained = rescued = lost = selected = 0
        for r in records:
            if r["view"] != view:
                continue
            answers = menu[r["task"]]
            app = study.LOOKUP[r["task"]].public["app"]
            success = r["outcome"] == "pass"
            automatic = answers.startswith("1")
            if answers:
                selected += int(success)
                retained += int(r["selected"] == "1")
                rescued += int(success and not automatic)
                lost += int(automatic and not success)
                if (
                    r["selected"]
                    and r["outcome"] in ("pass", "wrong")
                    and (success != (answers[int(r["selected"]) - 1] == "1"))
                    and view != "python-ranked"
                ):
                    raise ValueError("different behavior on same selection")
            dist.append((app, int(success) - int(automatic), bool(answers)))
        result[view] = dict(
            first_picked=retained,
            passes_with_choices=selected,
            gained=rescued,
            lost=lost,
            minus_first=cluster((a, x) for a, x, _ in dist),
            with_choices_minus_first=cluster((a, x) for a, x, ok in dist if ok),
        )
    if not math.isfinite(seconds):
        raise ValueError("invalid cost")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempts", type=Path)
    parser.add_argument("table", type=Path)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    with args.attempts.open(encoding="ascii") as f:
        records = list(csv.DictReader(f))
    validate(records, study)
    if args.collect:
        if args.table.exists():
            parser.error("use a fresh table")
        rows = list(collect())
        with args.table.open("x", encoding="ascii", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    with args.table.open(encoding="ascii") as f:
        print(json.dumps(analyze(list(csv.DictReader(f)), records), indent=2))


if __name__ == "__main__":
    main()
