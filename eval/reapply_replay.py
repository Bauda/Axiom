"""Replay all 014 checked edit views without changing or issuing any model calls."""

import argparse
import csv
import json
import statistics
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path

from axiom import VERSION
from axiom.core import digest

from . import reapply as study
from .change_judge import grade_one
from .changes import prepared
from .comparison import paired, validate
from .ledger import get
from .local import MODEL_SHA
from .trial import DEADLINE, attempt, grade_environment, schedule, verdict

SOURCE_014 = "afb86adc502ae3477954a8af3149e721dc2b771c878d1f865f30543241f55d33"
RESULTS = Path("research/014-attempts.csv")
VIEWS = ("axiom-prior", "axiom-reuse", "axiom-light")


def references():
    with RESULTS.open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    validate(rows, study)
    return {(r["id"], r["view"]): r for r in rows}


def inputs(trial):
    m = get(trial / "manifest.json", "manifest")
    if (
        m.get("kind") != "empirical"
        or digest("sources", m["sources"]) != SOURCE_014
        or m["order"] != schedule(study)
        or m["weights"] != MODEL_SHA
    ):
        raise ValueError("expected 014 answers")
    judge = get(trial / "judge.json", "judge")
    if judge != grade_environment():
        raise ValueError("replay environment differs from the original judge")
    grades = references()
    answers = []
    for job in m["order"]:
        a = attempt(trial, job)
        for view in study.VIEWS[job["arm"]]:
            g = verdict(trial, job, view, a)
            if (
                g["judge_id"] != digest("judge", judge)
                or g["outcome"] != grades[job["id"], view]["outcome"]
            ):
                raise ValueError("original score mismatch")
            if view in VIEWS:
                answers.append((job, view, a))
    return answers, grades


def collect(trial):
    answers, grades = inputs(trial)
    tasks = {t.name: t for t in study.CASES}
    with study.ADMISSION.open() as f:
        admission = {r["task"]: r for r in csv.DictReader(f)}
    rows = []
    active = None
    for i, (job, view, a) in enumerate(answers, 1):
        t = tasks[job["task"]]
        if active != t.name:
            active = t.name
            data = prepared(t)
            approved = admission[t.name]
            if (
                approved["oracle"] != digest("change-oracle", list(data[1:]))
                or approved["prior"] != t.base().identity
            ):
                raise ValueError("replay oracle mismatch")
        start = time.monotonic()
        try:
            g = grade_one(t, view, a, data)
        except subprocess.TimeoutExpired:
            g = {"outcome": "timeout"}
        seconds = time.monotonic() - start
        result = g["outcome"] if seconds + a["elapsed"] <= DEADLINE else "timeout"
        proof = g.get("report", {}).get("intent", {})
        first = (proof.get("tried") or [{}])[0]
        rows.append(
            dict(
                kind="diagnostic",
                compiler=VERSION,
                id=job["id"],
                task=t.name,
                seed=job["seed"],
                view=view,
                initial=grades[job["id"], view]["outcome"],
                matched=grades[job["id"], "python-" + job["arm"]]["outcome"],
                replay=result,
                cause=g.get("detail", {}).get("detail", {}).get("code", ""),
                checked=g.get("cases", ""),
                uniqueness=proof.get("uniqueness", ""),
                screened=int(first.get("mode") == "reuse" and first.get("replayed", False)),
                calls=proof.get("solver_calls", ""),
                intent_ms=proof.get("ms", ""),
                grade_ms=round(seconds * 1000, 3),
            )
        )
        print(i, len(answers), flush=True)
    return rows


def difference(rows):
    groups = defaultdict(list)
    for t in study.CASES:
        part = [r for r in rows if r["task"] == t.name]
        pair = [
            (statistics.mean(r[k] == "pass" for r in part), 0, 0) for k in ("replay", "initial")
        ]
        groups[t.family].append(pair)
    return paired(groups)["points"]


def analyze(rows):
    grades = references()
    expected = {(i, v) for i, v in grades if v in VIEWS}
    with study.ADMISSION.open() as f:
        count = {r["task"]: int(r["inputs"]) for r in csv.DictReader(f)}
    for r in rows:
        key = r["id"], r["view"]
        if (
            key not in expected
            or r["kind"] != "diagnostic"
            or not r["replay"]
            or r["replay"] == "infrastructure"
        ):
            raise ValueError("duplicate or misassigned replay")
        expected.remove(key)
        ref = grades[key]
        if (
            ref["outcome"] != r["initial"]
            or ref["task"] != r["task"]
            or ref["seed"] != str(r["seed"])
            or grades[r["id"], "python-" + ref["generation"]]["outcome"] != r["matched"]
        ):
            raise ValueError("foreign attempt")
        if r["replay"] == "pass" and (
            int(r["checked"]) != count[r["task"]]
            or r["uniqueness"] not in ("independent", "preserve")
            or float(r["grade_ms"]) + float(ref["request_ms"]) > 1000 * DEADLINE + 0.001
        ):
            raise ValueError("ineligible success")
    if expected or len({r["compiler"] for r in rows}) != 1:
        raise ValueError("incomplete replay")
    result = {}
    for view in VIEWS:
        part = [r for r in rows if r["view"] == view]
        result[view] = {
            "points": difference(part),
            **{k: sum(r[k] == "pass" for r in part) for k in ("initial", "matched", "replay")},
            "joint": sum(r["matched"] == r["replay"] == "pass" for r in part),
            "gains": sum(r["initial"] != "pass" and r["replay"] == "pass" for r in part),
            "losses": sum(r["initial"] == "pass" and r["replay"] != "pass" for r in part),
            "outcomes": dict(Counter(r["replay"] for r in part)),
            "timeouts": sum(r["cause"] == "timeout" or r["replay"] == "timeout" for r in part),
            "checked_pass_inputs": sum(int(r["checked"]) for r in part if r["replay"] == "pass"),
            "independent": sum(r["uniqueness"] == "independent" for r in part),
            "screened": sum(int(r["screened"]) for r in part),
        }
    result["all_points"] = difference(rows)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--collect", type=Path, metavar="ORIGINAL_TRIAL")
    args = parser.parse_args()
    if args.collect:
        if args.csv.exists():
            parser.error("use fresh output")
        rows = collect(args.collect)
        analyze(rows)
        with args.csv.open("x", encoding="ascii", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    with args.csv.open(encoding="ascii") as f:
        print(json.dumps(analyze(list(csv.DictReader(f))), indent=2))


if __name__ == "__main__":
    main()
