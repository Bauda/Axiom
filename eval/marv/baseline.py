"""Independent, public-only no-model choices and their post-selection check."""

import argparse
import csv
import time
from dataclasses import asdict
from pathlib import Path

from axiom.core import digest
from axiom.flow import parse_flow
from axiom.flow_cli import edit
from bench.repair_study import suggest
from eval.ledger import get, put

from .interface import ARMS, CASES, Edit
from .recovery import render

FIRST = "6b6b9db0f4efbf2cb7ebd71565f1be3a67784841f0f462931e6dfd746db607a6"


def collect():
    records = {}
    for task in CASES:
        start = time.monotonic_ns()
        flow = parse_flow(task.public["program"])
        result = suggest(task.public, "relations")
        c = result["choices"][0]
        changed = edit(flow, c["rule"], "when", c["when"])
        if changed.identity != c["id"]:
            raise ValueError("first id mismatch")
        guard = next(r.guard for r in changed.rules if r.name == c["rule"])
        ns = time.monotonic_ns() - start
        row = dict(
            first_id=c["id"],
            options=len(result["choices"]),
            prep_ns=ns,
            queries=result["queries"],
            solver_ms=result["solver_ms"],
            arms={},
        )
        for arm in ARMS:
            tick = time.monotonic_ns()
            item = render(flow, arm, c["rule"], guard)
            row["arms"][arm] = dict(
                edit=asdict(item) if item else None, render_ns=time.monotonic_ns() - tick
            )
        records[task.name] = row
    return records


def identity(rows):
    if (
        set(rows) != {t.name for t in CASES}
        or digest("language-062-first", {k: v["first_id"] for k, v in rows.items()}) != FIRST
        or any(set(r["arms"]) != set(ARMS) for r in rows.values())
    ):
        raise ValueError("different first choices")
    return digest(
        "language-062-edits",
        {k: {a: x["edit"] for a, x in v["arms"].items()} for k, v in rows.items()},
    )


def produce(root):
    from .choose import public_only

    public_only()
    rows = collect()
    public_only()
    fingerprint = identity(rows)
    print("first", FIRST, "edits", fingerprint, flush=True)
    put(root / "baseline.json", "language-062-first", rows)


def read(root):
    result = get(root / "baseline.json", "language-062-first")
    if identity(result) != "6ad9d325d9ecd23a7daeca7ed1d319fbb81a04aab2334d9de799317209fba654":
        raise ValueError("unexpected first-choice translation")
    return result


def compare(root, output):
    from eval.policies.grading import prepare
    from eval.trial import grade_environment, manifest

    from . import study
    from .admit import expected, run
    from .choose import preselected

    env = grade_environment()
    env["tools"].update(study.external_tools())
    preselected(root, manifest(root, study)["order"], env)
    baseline = read(root)
    admitted = expected()
    rows = []
    for t in CASES:
        base = baseline[t.name]
        flow, raw, target, old = prepare(t, admitted[t.name])
        seen = set()
        for arm in ARMS:
            item = base["arms"][arm]
            start = time.monotonic_ns()
            if item["edit"] is None:
                raise ValueError("unsupported translation")
            result = run(flow, arm, Edit(**item["edit"]), raw, target, old)
            ns = time.monotonic_ns() - start
            if (
                result["outcome"] not in ("pass", "wrong")
                or int(result["cases"]) != int(admitted[t.name]["inputs"])
                or "regressions" not in result
            ):
                raise ValueError((t.name, arm, "baseline build or execution failure"))
            seen.add(result["observed"])
            rows.append(
                dict(
                    task=t.name,
                    arm=arm,
                    first_id=base["first_id"],
                    observed=result["observed"],
                    passed=int(result["outcome"] == "pass"),
                    cases=result["cases"],
                    regressions=result["regressions"],
                    missed=result["missed"],
                    prep_ns=base["prep_ns"] + item["render_ns"],
                    grade_ns=ns,
                    queries=base["queries"],
                    solver_ms=base["solver_ms"],
                )
            )
        if len(seen) != 1:
            raise ValueError((t.name, "translation changed behavior"))
    with output.open("x", encoding="ascii", newline="") as out:
        w = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "baseline rows")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial", type=Path)
    p.add_argument("--compare", type=Path)
    args = p.parse_args()
    if args.compare:
        compare(args.trial, args.compare)
    else:
        produce(args.trial)
