"""Sanitize the frozen study and recompute task-stratified paired intervals."""

import argparse
import csv
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from axiom.core import digest

from .pilot import ARMS, VIEWS, make_plan, read

METHODS = ["math", "checked", "strict", "same-python", "python", "rust", "prefix", "grammar"]
PAIRS = [
    ("math", "checked"),
    ("math", "strict"),
    ("math", "same-python"),
    ("math", "python"),
    ("math", "rust"),
    ("grammar", "prefix"),
]


def export(trial, out):
    info = read(trial / "manifest.json")
    if info["order"] != make_plan():
        raise ValueError("unexpected study")
    table = []
    for cell in info["order"]:
        answer = read(trial / "answers" / (cell["id"] + ".json"))
        if (
            any(answer[k] != v for k, v in cell.items())
            or digest("request", answer["request"]) != cell["prompt_id"]
        ):
            raise ValueError("altered generation")
        if (
            digest("answer", {k: answer[k] for k in ("stage", "reply", "reason") if k in answer})
            != answer["answer_id"]
        ):
            raise ValueError("altered answer")
        reply = answer.get("reply", {})
        usage = reply.get("usage", {})
        for view in VIEWS.get(cell["arm"], [cell["arm"]]):
            g = read(trial / "grades" / (cell["id"] + "-" + view + ".json"))
            if (
                any(g[k] != v for k, v in cell.items())
                or g["answer_id"] != answer["answer_id"]
                or g["view"] != view
            ):
                raise ValueError("altered grade identity")
            detail = g.get("detail", {}).get("detail", {})
            table.append(
                {
                    "task": cell["task"],
                    "family": cell["family"],
                    "generation": cell["arm"],
                    "view": view,
                    "outcome": g["outcome"],
                    "cause": detail.get("code", ""),
                    "stop": reply.get("stop", ""),
                    "input": usage.get("prompt_tokens", ""),
                    "output": usage.get("completion_tokens", ""),
                    "cached": usage.get("prompt_tokens_details", {}).get("cached_tokens", ""),
                    "request_ms": round(answer["elapsed"] * 1000, 3),
                    "grade_ms": round(g["grade_s"] * 1000, 3),
                    "build_ms": round(g["build_s"] * 1000, 3) if "build_s" in g else "",
                    "run_ms": round(g["run_s"] * 1000, 3) if "run_s" in g else "",
                    "cases": g.get("cases", ""),
                }
            )
    with out.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=table[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


def percentile(values, p):
    x = sorted(values)
    i = p * (len(x) - 1)
    left = math.floor(i)
    return x[left] + (x[math.ceil(i)] - x[left]) * (i - left)


def paired(groups, runs=10000, seed=3017):
    """Fixed stratum weights. Each sample retains all arms for each drawn task."""
    rng = random.Random(seed)
    arrays = list(groups.values())
    total = sum(map(len, arrays))
    if not total:
        raise ValueError("no tasks")
    samples = []
    for _ in range(runs):
        samples.append(100 * sum(sum(rng.choices(a, k=len(a))) for a in arrays) / total)
    return [
        100 * sum(map(sum, arrays)) / total,
        percentile(samples, 0.025),
        percentile(samples, 0.975),
    ]


def report(rows):
    keyed = {(r["task"], r["view"]): r for r in rows}
    expected = [(c["task"], v) for c in make_plan() for v in VIEWS.get(c["arm"], [c["arm"]])]
    if len(rows) != len(keyed) or set(expected) != set(keyed):
        raise ValueError("incomplete or duplicated study")
    report = {
        "tasks": len(expected) // len(METHODS),
        "requests": len(make_plan()),
        "methods": {},
        "paired_pp": {},
    }
    for v in METHODS:
        selected = [r for r in rows if r["view"] == v]
        accepted = [r for r in selected if r["outcome"] == "pass"]
        count = len(accepted)
        latency = [(float(r["request_ms"]) + float(r["grade_ms"])) / 1000 for r in selected]
        success_time = [(float(r["request_ms"]) + float(r["grade_ms"])) / 1000 for r in accepted]
        agg = {
            "outcomes": dict(Counter(r["outcome"] for r in selected)),
            "passed": count,
            "per_family": dict(Counter(r["family"] for r in accepted)),
            "latency_median_s": round(statistics.median(latency), 4),
            "latency_p95_s": round(percentile(latency, 0.95), 4),
            "successful_median_s": round(statistics.median(success_time), 4) if count else None,
            "sum_time_per_pass_s": round(sum(latency) / count, 4) if count else None,
            "request_s": round(sum(float(r["request_ms"]) for r in selected) / 1000, 4),
            "grade_s": round(sum(float(r["grade_ms"]) for r in selected) / 1000, 4),
        }
        for k in ("input", "output", "cached"):
            agg[k] = sum(int(r[k]) for r in selected) if all(r[k] != "" for r in selected) else None
        agg["tokens_per_pass"] = (
            (agg["input"] + agg["output"]) / count
            if count and agg["input"] is not None and agg["output"] is not None
            else None
        )
        report["methods"][v] = agg
    report["tokens"] = (
        sum(report["methods"][a][k] for a in ARMS for k in ("input", "output"))
        if all(
            report["methods"][a]["input"] is not None and report["methods"][a]["output"] is not None
            for a in ARMS
        )
        else None
    )
    for a, b in PAIRS:
        groups = defaultdict(list)
        for t in (r for r in rows if r["view"] == a):
            x = keyed[t["task"], b]
            if x["family"] != t["family"]:
                raise ValueError("stratum mismatch")
            groups[t["family"]].append(int(t["outcome"] == "pass") - int(x["outcome"] == "pass"))
        report["paired_pp"][f"{a} minus {b}"] = paired(groups)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--from-trial", type=Path)
    args = parser.parse_args()
    if args.from_trial:
        export(args.from_trial, args.csv)
    with args.csv.open(newline="") as stream:
        print(json.dumps(report(list(csv.DictReader(stream))), indent=2))


if __name__ == "__main__":
    main()
