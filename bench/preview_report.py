"""Reproduce the 057 historical detection analysis from counts."""

import argparse
import csv
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

from eval.analysis import percentile
from tools.candidate_cold import CANDIDATE

from .preview_grade import public
from .previews import CAPACITY, METHODS


def load(path):
    attempts = public(Path("research/054-attempts.csv"))
    counts = public(Path("research/054-commits.csv"))
    with path.open(encoding="ascii", newline="") as stream:
        raw = list(csv.DictReader(stream))
    data = {}
    for (key, m), r in zip(((k, m) for k in counts for m in METHODS), raw, strict=True):
        if (key, m) != (r["id"], r["method"]):
            raise ValueError("unexpected selection")
        t = attempts[key]
        targets = counts[key]
        values = {k: int(v) for k, v in r.items() if k not in ("id", "method")}
        n = int(t["inputs"])
        if (
            min(values.values()) < 0
            or not 0 < values["observed"] <= min(CAPACITY, n)
            or not values["elapsed_ns"] > 0
            or not values["size"]
        ):
            raise ValueError("bounds")
        for b in (3, 6):
            observed = values[f"shown{b}"]
            failures = values[f"regressed{b}"] + values[f"missed{b}"]
            if observed != min(n, b) or failures > observed or observed > values["observed"]:
                raise ValueError("invalid exposure")
            values[f"visible{b}"] = int(bool(failures))
        for kind in ("regressed", "missed"):
            if not values[kind + "3"] <= values[kind + "6"] <= int(targets[kind]):
                raise ValueError("invalid prefix")
        total = int(targets["regressed"]) + int(targets["missed"])
        k = min(6, n)
        expected = 1 - math.comb(n - total, k) / math.comb(n, k)
        data[key, m] = dict(
            task=t["task"],
            fresh=t["task"] in CANDIDATE.fresh,
            arm=t["arm"],
            upgrade=t["upgrade"] == "True",
            wrong=total > 0,
            regressed=int(targets["regressed"]) > 0,
            missed=int(targets["missed"]) > 0,
            expected=expected,
            **values,
        )
    return data


def summarize(rows):
    if not rows:
        raise ValueError("empty group")
    times = [r["elapsed_ns"] / 1e6 for r in rows]
    return dict(
        n=len(rows),
        errors=sum(r["wrong"] for r in rows),
        expected_uniform=round(sum(r["expected"] for r in rows), 4),
        r=sum(r["regressed"] for r in rows),
        m=sum(r["missed"] for r in rows),
        **{
            name + str(b): sum(bool(r[name + str(b)]) for r in rows)
            for b in (3, 6)
            for name in ("visible", "regressed", "missed")
        },
        clean=sum(r["visible6"] for r in rows if not r["upgrade"]),
        upgrade=sum(r["visible6"] for r in rows if r["upgrade"]),
        max_bytes=max(r["size"] for r in rows),
        median_bytes=statistics.median(r["size"] for r in rows),
        median_ms=statistics.median(times),
        p95_ms=percentile(times, 0.95),
    )


def contrast(pairs):
    groups = defaultdict(list)
    for task, a, b in pairs:
        groups[task].append(a - b)

    def estimate(names):
        rows = [x for k in names for x in groups[k]]
        return 100 * sum(rows) / len(rows)

    names = sorted(groups)
    rng = random.Random(571013)
    values = [estimate(rng.choices(names, k=len(names))) for _ in range(10000)]
    return dict(
        tasks=len(names),
        gained=sum(a > b for _, a, b in pairs),
        lost=sum(b > a for _, a, b in pairs),
        points=[
            round(x, 4)
            for x in (estimate(names), percentile(values, 0.025), percentile(values, 0.975))
        ],
    )


def recommend(primary):
    eligible = [
        m
        for m in METHODS
        if primary[m]["visible6"] >= 12
        and primary[m]["regressed6"]
        and primary[m]["missed6"]
        and primary[m]["max_bytes"] <= 512
        and primary[m]["p95_ms"] < 100
    ]
    if not eligible:
        return None
    best = max(eligible, key=lambda m: primary[m]["visible6"])
    simple = [
        m
        for m in eligible
        if m in ("corners", "uniform", "spread")
        and primary[m]["visible6"] >= primary[best]["visible6"] - 1
    ]
    return max(simple, key=lambda m: primary[m]["visible6"]) if simple else best


def report(rows):
    keys = [
        key
        for (key, m), r in rows.items()
        if m == "contrast" and r["fresh"] and r["arm"] in ("guide", "goal") and r["wrong"]
    ]
    if len(keys) != 15:
        raise ValueError("changed reference population")
    primary = {m: summarize([rows[k, m] for k in keys]) for m in METHODS}
    return dict(
        group=primary,
        whole={m: summarize([r for (k, name), r in rows.items() if name == m]) for m in METHODS},
        histories={
            str(upgrade): {
                m: summarize([rows[k, m] for k in keys if rows[k, m]["upgrade"] == upgrade])
                for m in METHODS
            }
            for upgrade in (False, True)
        },
        paired=contrast(
            [
                (
                    rows[k, "contrast"]["task"],
                    rows[k, "contrast"]["visible6"],
                    rows[k, "spread"]["visible6"],
                )
                for k in keys
            ]
        ),
        next=recommend(primary),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data", type=Path)
    print(json.dumps(report(load(cli.parse_args().data)), indent=2, allow_nan=False))
