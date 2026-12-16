"""Audit charges, paired project-level comparisons and crossover counts for 059."""

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from ..comparison import paired
from ..hints.choose import identity
from ..hints.report import describe, load, parse, validate
from ..rewire.report import observation
from ..rewire.study import inventory
from .choose import METHODS, blocks

HISTORY = Path("research/053-outcomes.csv")
CHARGE = ("input", "output", "visible", "first_ms", "names", "edges", "mentions")
GRADE = ("inputs", "output_digest", "missed", "regressed")


def read(path):
    previous, original, _ = load(HISTORY)
    links = {r["id"]: r for r in previous if r["source"] == "python" and r["method"] == "links"}
    earlier = [r for r in previous if r["source"] == "python" and r["method"] == "small"]
    conventional = {r["id"]: r for r in original if r["arm"] == "python"}
    tasks, menus = inventory()
    expect = (identity(j["task"], m, j) for j, methods in blocks(tasks, menus) for m in methods)
    with path.open(newline="", encoding="ascii") as f:
        rows = [parse(r) for r in csv.DictReader(f)]
    grades = {}
    source = {}
    same = equivalent = changed = 0
    for r, want in zip(rows, expect, strict=True):
        job = r["id"]
        base = conventional[job]
        ref = links[job]
        validate(r, want, base)
        if any(r[k] != ref[k] for k in CHARGE):
            raise ValueError("archive charge changed")
        if (
            not 0 <= r["complete"] <= r["prefixes"] <= 24576
            or r["peak"] > r["prefixes"] + 1
            or (r["method"] in ("full", "order") and r["prefixes"])
            or (r["method"] == "bound" and r["examined"])
        ):
            raise ValueError("search accounting")
        r.update(app=ref["app"], first=ref["first"], covered=ref["covered"])
        if r["method"] == "full":
            if r["snapshot"] == ref["snapshot"]:
                if any(r[k] != ref[k] for k in GRADE):
                    raise ValueError("inconsistent regrade")
                same += 1
            elif r["output_digest"] and r["output_digest"] == ref["output_digest"]:
                equivalent += 1
            else:
                changed += 1
        if r["snapshot"]:
            key = r["task"], r["snapshot"]
            grade = tuple(r[k] for k in (*GRADE, "native_ms", "grade_ms"))
            if grade != grades.setdefault(key, grade):
                raise ValueError("different results for one snapshot")
        source[job, r["method"]] = r
    for k in conventional:
        a, b, c = (source[k, m] for m in ("full", "bound", "union"))
        if (
            c["prep_ms"] + 0.001 < a["prep_ms"] + b["prep_ms"]
            or a["examined"] != c["examined"]
            or any(b[field] != c[field] for field in ("prefixes", "peak", "complete"))
            or not max(a["pool"], b["pool"]) <= c["pool"] <= a["pool"] + b["pool"]
        ):
            raise ValueError("shared search cost")
    return (
        rows,
        earlier,
        list(conventional.values()),
        dict(
            original=same,
            same_behavior=equivalent,
            different=changed,
            distinct=len(grades),
            inputs=sum(v[0] for v in grades.values()),
        ),
    )


def compare(path):
    rows, short, conventional, audit = read(path)
    groups = defaultdict(list)
    by_name = {}
    per_app = defaultdict(list)
    for r in rows + short:
        method = r["method"]
        groups[method].append(r)
        by_name[method, r["id"]] = r
        per_app[method, r["app"]].append(
            (int(r["outcome"] == "pass"), r["input"] + r["output"], r["total_ms"] / 1000)
        )
    for r in conventional:
        by_name["python", r["id"]] = r
        per_app["python", r["app"]].append(observation(r))
    means = {
        k: tuple(statistics.mean(v) for v in zip(*values, strict=True))
        for k, values in per_app.items()
    }
    apps = sorted({r["app"] for r in conventional})

    def contrast(x, y):
        c = paired({"all": [(means[x, a], means[y, a]) for a in apps]}, seed=590231)
        pairs = [(by_name[x, r["id"]], by_name[y, r["id"]]) for r in conventional]
        return dict(
            **c,
            gained=sum(a["outcome"] == "pass" and b["outcome"] != "pass" for a, b in pairs),
            lost=sum(a["outcome"] != "pass" and b["outcome"] == "pass" for a, b in pairs),
            both=sum(a["outcome"] == b["outcome"] == "pass" for a, b in pairs),
            matching=sum(
                a["output_digest"] == b["output_digest"]
                for a, b in pairs
                if "output_digest" in a and "output_digest" in b and a["output_digest"]
            ),
        )

    pairs = [("union", x) for x in ("full", "small", "python", "order", "bound")]
    pairs.extend((x, "full") for x in ("bound", "order"))
    contrasts = {x + "/" + y: contrast(x, y) for x, y in pairs}
    arms = {method: describe(group) for method, group in sorted(groups.items())}
    for method in METHODS:
        group = groups[method]
        arms[method].update(
            stops=Counter(r["stop"] for r in group),
            success_by_stop=Counter(r["stop"] for r in group if r["outcome"] == "pass"),
            prefixes=sum(r["prefixes"] for r in group),
            complete=sum(r["complete"] for r in group),
            max_queue=max(r["peak"] for r in group),
            regressed=sum(bool(r["regressed"]) for r in group),
            missed=sum(bool(r["missed"]) for r in group),
        )
    u = arms["union"]
    diff = contrasts["union/full"]
    return dict(
        audit=audit,
        arms=arms,
        contrasts=contrasts,
        advance=bool(
            diff["gained"] - diff["lost"] >= 6
            and diff["points"][1] > 0
            and not u["outcomes"]["timeout"]
            and not u["outcomes"]["deadline"]
            and u["p95_ms"] < 3000
            and u["seconds_per_pass"]
            and arms["full"]["seconds_per_pass"]
            and u["seconds_per_pass"] <= 1.2 * arms["full"]["seconds_per_pass"]
        ),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("counts", type=Path)
    print(json.dumps(compare(cli.parse_args().counts), indent=2, allow_nan=False))
