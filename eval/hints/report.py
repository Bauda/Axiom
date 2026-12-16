"""Audit anonymized first-reply replays, with paired estimates clustered by project."""

import argparse
import csv
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from ..analysis import percentile
from ..comparison import paired
from ..rewire.report import load as original
from ..rewire.report import observation
from ..rewire.study import inventory
from .choose import METHODS, SOURCES, STATIC, identity, order, roster

PREVIOUS = Path("research/035-attempts.csv")
OTHERS = ("python", "rust", "menu", "calls")
TEXT = {"task", "method", "source", "id", "status", "snapshot", "outcome", "stop", "output_digest"}


def parse(row):
    decoded = {}
    for k, v in row.items():
        if k in TEXT:
            decoded[k] = v
        elif v == "" and k in ("regressed", "missed"):
            decoded[k] = None
        else:
            decoded[k] = float(v) if k.endswith("_ms") else int(v)
            if not 0 <= decoded[k] < math.inf:
                raise ValueError("invalid meter")
    return decoded


def validate(r, want, ref):
    if any(r[k] != v for k, v in want.items()):
        raise ValueError("altered order")
    numeric = r["method"] not in STATIC
    if numeric:
        if (
            r["id"] != ref["id"]
            or not 0 < r["first_ms"] <= ref["active_ms"] + 0.01
            or not r["input"]
            or any(r[k] > ref[k] for k in ("input", "output", "visible"))
        ):
            raise ValueError("not a first turn")
    elif any(r[k] for k in ("input", "output", "visible", "first_ms")):
        raise ValueError("inference for static control")
    full = r["status"] == "proved"
    if (
        r["status"] not in ("proved", "timeout", "exhausted")
        or r["outcome"] not in ("pass", "wrong", "timeout", "exhausted", "deadline")
        or (r["outcome"] == "deadline") != (r["total_ms"] > 90000)
        or (not full and r["outcome"] not in (r["status"], "deadline"))
        or not 0 <= r["trials"] <= min(48, r["pool"])
        or r["examined"] > 24576
        or r["names"] > r["mentions"]
        or r["mentions"] > 256
        or r["prep_ms"] + r["rank_ms"] > r["search_ms"] + 0.001
        or abs(r["first_ms"] + r["search_ms"] + r["grade_ms"] - r["total_ms"]) > 0.001
    ):
        raise ValueError("invalid work or outcome")
    if full:
        if (
            not r["trials"]
            or not r["queries"]
            or not r["inputs"]
            or not 0 < r["native_ms"] <= r["grade_ms"]
            or r["search_ms"] >= 6000
            or not all(re.fullmatch("[a-f0-9]{64}", r[k]) for k in ("snapshot", "output_digest"))
            or r["regressed"] + r["missed"] > r["inputs"]
            or r["outcome"] not in ("pass", "wrong", "deadline")
            or (
                r["outcome"] != "deadline"
                and (r["outcome"] == "pass") != (r["regressed"] + r["missed"] == 0)
            )
        ):
            raise ValueError("not an evaluated program")
    elif (
        r["snapshot"]
        or r["inputs"]
        or r["grade_ms"]
        or r["native_ms"]
        or r["output_digest"]
        or r["regressed"] is not None
        or r["missed"] is not None
    ):
        raise ValueError("grades on failed search")
    if r["method"] == "first" and (r["outcome"] == "pass") != bool(ref["first"]):
        raise ValueError("changed first-choice verdict")
    if r["method"] == "small" and r["outcome"] == "pass" and not ref["covered"]:
        raise ValueError("unavailable choice")


def group(r):
    return r["method"] if r["method"] in STATIC else r["source"] + "-" + r["method"]


def load(path):
    baselines = original(PREVIOUS)
    reference = {(r["task"], r["seed"], r["arm"]): r for r in baselines}
    tasks, menus = inventory()
    jobs = roster(tasks, menus)
    fallback = {r["task"]: r for r in baselines}
    expected = (identity(k, m, j) for k, b in order(tasks, jobs) for m, j in b)
    grades = {}
    charges = {}
    pools = {}
    with path.open(encoding="ascii", newline="") as stream:
        rows = [parse(r) for r in csv.DictReader(stream)]
    for r, want in zip(rows, expected, strict=True):
        k = r["task"]
        source = reference.get((k, r["seed"], r["source"]), fallback[k])
        validate(r, want, source)
        if r["snapshot"]:
            item = tuple(
                r[t]
                for t in ("inputs", "output_digest", "missed", "regressed", "native_ms", "grade_ms")
            )
            if grades.setdefault((k, r["snapshot"]), item) != item:
                raise ValueError("grade changed")
        if r["id"]:
            cost = tuple(
                r[t]
                for t in ("input", "output", "visible", "first_ms", "names", "edges", "mentions")
            )
            if charges.setdefault(r["id"], cost) != cost:
                raise ValueError("different guides for one job")
        val = tuple(r[t] for t in ("pool", "examined", "prep_ms", "stop"))
        if pools.setdefault((k, r["method"] in ("first", "small")), val) != val:
            raise ValueError("changed material")
        r.update(app=source["app"], first=source["first"], covered=source["covered"])
    return rows, baselines, len(grades)


def describe(rows):
    passed = [r for r in rows if r["outcome"] == "pass"]
    n = len(passed)
    result = {
        k: sum(r[k] for r in rows)
        for k in (
            "input",
            "output",
            "visible",
            "queries",
            "examined",
            "trials",
            "inputs",
            "mentions",
            "edges",
        )
    }
    result.update(
        {
            k[:-3] + "_s": round(sum(r[k] for r in rows) / 1000, 4)
            for k in ("first_ms", "prep_ms", "rank_ms", "search_ms", "grade_ms", "total_ms")
        }
    )
    return dict(
        attempts=len(rows),
        outcomes=Counter(r["outcome"] for r in rows),
        passed=n,
        apps=Counter(r["app"] for r in passed),
        distinct=len({r["task"] for r in passed}),
        no_names=sum(not r["mentions"] for r in rows),
        outside=sum(1 - r["covered"] for r in passed),
        gained=sum(1 - r["first"] for r in passed),
        lost=sum(r["first"] for r in rows if r["outcome"] != "pass"),
        tokens_per_pass=(result["input"] + result["output"]) / n if n else None,
        seconds_per_pass=result["total_s"] / n if n else None,
        p95_ms=round(percentile([r["search_ms"] for r in rows], 0.95), 3),
        median_ms=round(statistics.median(r["search_ms"] for r in rows), 3),
        **result,
    )


def compare(path):
    rows, baseline, checks = load(path)
    groups = defaultdict(list)
    per_app = defaultdict(list)
    for r in rows:
        k = group(r)
        groups[k].append(r)
        per_app[k, r["app"]].append(
            (int(r["outcome"] == "pass"), r["input"] + r["output"], r["total_ms"] / 1000)
        )
    for r in baseline:
        if r["arm"] in OTHERS:
            per_app[r["arm"], r["app"]].append(observation(r))
    apps = sorted({r["app"] for r in baseline})
    means = {
        k: tuple(statistics.mean(v) for v in zip(*values, strict=True))
        for k, values in per_app.items()
    }

    def contrast(x, y):
        matched = [(means[x, a], means[y, a]) for a in apps]
        return paired({"all": matched}, seed=530719)

    pairs = [
        ("calls-links", k) for k in (*OTHERS, *STATIC, "calls-names", "calls-order", "calls-small")
    ]
    pairs.extend(
        (s + "-" + m, "menu")
        for s in SOURCES
        for m in METHODS
        if not (s == "calls" and m == "links")
    )
    evidence = {k: describe(v) for k, v in sorted(groups.items())}
    return dict(
        selections=len(rows),
        checked=checks,
        arms=evidence,
        contrasts={a + "/" + b: contrast(a, b) for a, b in pairs},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    print(json.dumps(compare(parser.parse_args().data), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
