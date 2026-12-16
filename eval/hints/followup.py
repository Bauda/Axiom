"""Descriptive crossovers after 053. Does a larger pool recover new tasks?"""

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from ..comparison import paired
from .report import SOURCES, group, load, observation


def crossovers(rows, original, source, control):
    def index(records):
        return {(r["task"], r["seed"]): r for r in records}

    def passed(r):
        return r["outcome"] == "pass"

    def score(r):
        if "total_ms" in r:
            return int(passed(r)), r["input"] + r["output"], r["total_ms"] / 1000
        return observation(r)

    def cluster(records, app):
        values = [score(r) for r in records.values() if r["app"] == app]
        return tuple(map(statistics.mean, zip(*values, strict=True)))

    a = index(r for r in rows if group(r) == source + "-links")
    if "-" in control:
        b = index(r for r in rows if group(r) == control)
    else:
        b = index(r for r in original if r["arm"] == control)
    if not a or a.keys() != b.keys() or any(a[k]["app"] != b[k]["app"] for k in a):
        raise ValueError("unmatched control")
    apps = sorted({r["app"] for r in a.values()})
    return dict(
        gained=sum(passed(a[k]) and not passed(b[k]) for k in a),
        lost=sum(not passed(a[k]) and passed(b[k]) for k in a),
        prior_public_failure=sum(passed(a[k]) and not b[k]["public_pass"] for k in a)
        if "public_pass" in next(iter(b.values()))
        else None,
        **paired({"all": [(cluster(a, p), cluster(b, p)) for p in apps]}, seed=530719),
    )


def supplement(path):
    rows, base, n = load(path)
    positions = {(r["task"], r["snapshot"]): r for r in rows if r["snapshot"]}
    if len(positions) != n:
        raise ValueError("grade inventory")
    pools = [r for r in rows if r["method"] == "keywords"]
    return dict(
        pools=len(pools),
        stop=Counter(r["stop"] for r in pools),
        terms=[f(r["pool"] for r in pools) for f in (min, statistics.median, max)],
        shared_prep_s=sum(r["prep_ms"] for r in pools) / 1000,
        graded=sum(r["inputs"] for r in positions.values()),
        shared_grade_s=sum(r["grade_ms"] for r in positions.values()) / 1000,
        contrasts={
            s + "-links/" + c: crossovers(rows, base, s, c)
            for s in SOURCES
            for c in (s, "menu", s + "-small")
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    print(json.dumps(supplement(parser.parse_args().csv), indent=2))
