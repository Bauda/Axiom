"""Reproduce the 058 paired contrasts and separate proof, review and correction."""

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

from eval.analysis import percentile
from eval.cold import BUDGET, compare
from eval.cold_review import REVIEW


def paired(rows, a, b):
    passed = {(t["task"], t["arm"]): int(t["outcome"] == "pass") for t in rows}
    effects = [
        [
            passed[lesson.name, a] - passed[lesson.name, b]
            for lesson in REVIEW.lessons
            if lesson.upgrade == flag
        ]
        for flag in (False, True)
    ]
    if [len(v) for v in effects] != [12, 12]:
        raise ValueError("history strata")
    rng = random.Random(580123)
    values = [
        100 * sum(rng.choice(block) for block in effects for _ in block) / 24 for _ in range(10000)
    ]
    flat = effects[0] + effects[1]
    return dict(
        gained=flat.count(1),
        lost=flat.count(-1),
        points=[
            round(x, 3)
            for x in (100 * sum(flat) / 24, percentile(values, 0.025), percentile(values, 0.975))
        ],
    )


def read(path):
    with path.open(newline="", encoding="ascii") as f:
        return list(csv.DictReader(f))


def detail(row, stage):
    if row["id"] != stage["id"]:
        raise ValueError("stage id")
    lesson = REVIEW.case(row["task"])
    n, errors, size, exposed, writes, changed, same = (
        int(stage[k])
        for k in (
            "ready",
            "first_errors",
            "sample",
            "exposed",
            "writes_after",
            "changed_after",
            "same_first",
        )
    )
    committed = row["committed"] == "True"
    wrong = row["native"] == "wrong"
    if (
        not 0 <= n <= int(row["turns"])
        or writes < 0
        or writes > int(row["patches"])
        or changed not in (0, 1)
        or same not in (0, 1)
        or errors > len(lesson.domain())
        or not 0 <= exposed <= min(errors, size)
        or size != (min(6, len(lesson.domain())) if n else 0)
        or (not n and (errors or writes or committed or same))
        or (changed and (not committed or n < 2 or not writes))
        or committed != (row["native"] in ("pass", "wrong"))
        or (committed and not changed and bool(errors) != wrong)
    ):
        raise ValueError("invalid review summary")
    return dict(
        reached=int(n > 0),
        screens=n,
        first_wrong=int(errors > 0),
        would_expose=int(exposed > 0),
        wrote_again=int(writes > 0),
        wrote_after_exposed=int(writes > 0 and exposed > 0),
        revised=changed,
        fixed=int(errors > 0 and row["native"] == "pass"),
        spoiled=int(n and errors == 0 and wrong),
        lost_to_no_commit=int(n and errors == 0 and not committed),
        wrong_commit=int(wrong),
        wrong_after_exposed=int(wrong and exposed > 0),
        same_first=same,
        charged_s=float(row["seconds"]) if row["outcome"] == "pass" else BUDGET,
    )


def stats(path, audit):
    groups = compare(path, REVIEW)["fresh"]
    rows = read(path)
    histories = {}
    details = {k: Counter() for k in groups}
    for r, s in zip(rows, read(audit), strict=True):
        info = detail(r, s)
        checks = (info["same_first"], int(s["first_errors"]), int(s["exposed"]))
        histories.setdefault(r["task"], []).append(checks)
        details[r["arm"]].update(info)
    for checks in histories.values():
        if any(s[0] for s in checks) and len(set(checks)) != 1:
            raise ValueError("inconsistent first edit")
    for k, g in groups.items():
        d = details[k]
        g.update(d)
        g["charged_per_pass"] = d["charged_s"] / g["passed"] if g["passed"] else None
        for field in ("setup_s", "reopen_s", "grade_s", "model_s", "tool_s"):
            g[field] = sum(float(r[field]) for r in rows if r["arm"] == k)
    changes = {
        a + "_vs_" + b: paired(rows, a, b)
        for a, b in (
            ("review", "reminder"),
            ("preview", "goal"),
            ("reminder", "goal"),
            ("review", "goal"),
            ("review", "preview"),
        )
    }
    r = groups["review"]
    advance = changes["review_vs_reminder"]["points"][1] > 0 and all(
        r["passed"] >= g["passed"] + 3
        and r["wrong_commit"] <= g["wrong_commit"]
        and g["tokens_per_pass"] is not None
        and r["tokens_per_pass"] <= 1.2 * g["tokens_per_pass"]
        for g in (groups["goal"], groups["reminder"])
    )
    return dict(groups=groups, paired=changes, advance=advance)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("attempts", type=Path)
    cli.add_argument("audit", type=Path)
    opts = cli.parse_args()
    print(json.dumps(stats(opts.attempts, opts.audit), indent=2, allow_nan=False))
