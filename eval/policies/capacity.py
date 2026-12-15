"""Post-study analysis of a fixed ranking. This program never chooses an empirical answer."""

import argparse
import csv
import json
import statistics
import time
from pathlib import Path

from ..comparison import paired
from .grading import evaluate, prepare
from .materials import order
from .prompts import ASSISTANCE, CASES
from .study import ADMISSION


def observations():
    with ADMISSION.open() as f:
        approved = {r["task"]: r for r in csv.DictReader(f)}
    for t in CASES:
        info = ASSISTANCE[t.name]
        report = info["report"]
        indices = order(t.name, report)
        data = prepare(t, approved[t.name])
        results = []
        first_s = None
        for index in range(1, len(indices) + 1):
            start = time.monotonic()
            g = evaluate(t, "contrast", "axiom", str(indices.index(index) + 1), data)
            duration = time.monotonic() - start
            if index == 1:
                first_s = duration
            if g["outcome"] not in ("pass", "wrong") or "regressions" not in g:
                raise RuntimeError((t.name, index, g["outcome"]))
            results.append(int(g["outcome"] == "pass"))
        yield dict(
            task=t.name,
            application=t.public["app"],
            options=len(indices),
            passing=sum(results),
            first=results[0] if results else 0,
            prep_ms=info["prep_ms"],
            first_grade_ms=round(first_s * 1000, 3) if first_s is not None else "",
        )


def analyze(path):
    with path.open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    if [r["task"] for r in rows] != [t.name for t in CASES]:
        raise ValueError("foreign tasks")
    first = uniform = available = ceiling = seconds = 0
    by_app = {}
    for t, r in zip(CASES, rows, strict=True):
        count, n, a = (int(r[k]) for k in ("options", "passing", "first"))
        info = ASSISTANCE[t.name]
        if (
            count != len(info["report"]["choices"])
            or not 0 <= a <= n <= count
            or a > 1
            or t.public["app"] != r["application"]
            or float(r["prep_ms"]) != info["prep_ms"]
        ):
            raise ValueError("invalid ranking data")
        chance = n / count if count else 0
        first += a
        uniform += chance
        ceiling += int(n > 0)
        available += int(count > 0)
        seconds += (float(r["prep_ms"]) + float(r["first_grade_ms"] or 0)) / 1000
        by_app.setdefault(r["application"], []).append(a - chance)
    diff = [((statistics.mean(values), 0, 0), (0, 0, 0)) for values in by_app.values()]
    return dict(
        tasks=len(rows),
        available=available,
        automatic=first,
        expected_uniform=uniform,
        capacity=ceiling,
        first_stage_s=seconds,
        first_s_per_pass=seconds / first if first else None,
        first_minus_uniform_pp=paired({"all": diff})["points"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    if args.collect:
        with args.csv.open("x", encoding="ascii", newline="") as out:
            for i, row in enumerate(observations(), 1):
                if i == 1:
                    writer = csv.DictWriter(out, fieldnames=row, lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)
                out.flush()
                print(i, len(CASES), flush=True)
    print(json.dumps(analyze(args.csv), indent=2))


if __name__ == "__main__":
    main()
