"""Recheck the sealed direct editors from 020 and 031 without calling a model."""

import argparse
import csv
import json
import math
import subprocess
import time
from collections import Counter
from pathlib import Path

from axiom import VERSION
from axiom.core import digest

from .comparison import validate
from .ledger import get
from .local import MODEL_SHA
from .policies import study as policy
from .review import study as review
from .trial import DEADLINE, attempt, grade_environment, schedule, verdict

TRIALS = {
    policy: "5c2b9a617f2cb9d03dc053be9e9864987b911a8c9bc84d59bca941a8b66b9a3d",
    review: "8707f0ccce844cc9ba452651abd7d9167dc7d092421e3df1eba4da7a68a04f64",
}
REFERENCE = Path("research")
DIRECT = {"axiom-direct", "axiom-located"}


def read(path):
    with path.open(encoding="ascii", newline="") as stream:
        return list(csv.DictReader(stream))


def references(study, source=REFERENCE):
    number = study.STUDY[-3:]
    rows = read(source / f"{number}-attempts.csv")
    validate(rows, study)
    return {(r["id"], r["view"]): r for r in rows}


def records(root, study, source=REFERENCE):
    original = get(root / "manifest.json", "manifest")
    if (
        original.get("kind") != "empirical"
        or original["study"] != study.STUDY
        or digest("study-sources", original["sources"]) != TRIALS[study]
        or original["weights"] != MODEL_SHA
        or original["order"] != schedule(study)
    ):
        raise ValueError("foreign trial")
    env = grade_environment()
    if hasattr(study, "external_tools"):
        env["tools"].update(study.external_tools())
    if get(root / "judge.json", "judge") != env:
        raise ValueError("different grading environment")
    refs = references(study, source)
    for job in original["order"]:
        views = study.VIEWS[job["arm"]]
        for view in DIRECT.intersection(views):
            answer = attempt(root, job)
            if answer["stage"] != "generated":
                raise ValueError("ineligible answer")
            for projection in views:
                g = verdict(root, job, projection, answer)
                ref = refs[job["id"], projection]
                usage = answer["reply"]["usage"]
                if (
                    g["judge_id"] != digest("judge", env)
                    or g["outcome"] != ref["outcome"]
                    or round(answer["elapsed"] * 1000, 3) != float(ref["request_ms"])
                    or answer["prep_ms"] != float(ref["prep_ms"])
                    or usage["prompt_tokens"] != int(ref["input"])
                    or usage["completion_tokens"] != int(ref["output"])
                ):
                    raise ValueError("receipt mismatch")
            yield job, view, answer, refs[job["id"], view]


def collect(root, study, source=REFERENCE):
    admission = {r["task"]: r for r in read(study.ADMISSION)}
    cache = {}
    for i, (job, view, answer, ref) in enumerate(records(root, study, source), 1):
        task = study.LOOKUP[job["task"]]
        if task.name not in cache:
            cache[task.name] = study.prepare_grade(task, admission[task.name])
        start = time.monotonic()
        try:
            trial = study.grade_one(task, view, answer, cache[task.name])
        except subprocess.TimeoutExpired:
            trial = {"outcome": "timeout"}
        elapsed = time.monotonic() - start
        if elapsed + answer["elapsed"] + answer["prep_ms"] / 1000 > DEADLINE:
            trial["outcome"] = "timeout"
        yield dict(
            kind="diagnostic",
            compiler=VERSION,
            study=study.STUDY,
            id=job["id"],
            view=view,
            task=task.name,
            seed=str(job["seed"]),
            before=ref["outcome"],
            after=trial["outcome"],
            checked=trial.get("cases", ""),
            regressions=trial.get("regressions", ""),
            missed=trial.get("missed", ""),
            grade_ms=round(elapsed * 1000, 3),
        )
        if i % 20 == 0:
            print(study.STUDY, i, flush=True)


def summarize(rows, study, source=REFERENCE):
    from .review.capacity import cluster

    refs = references(study, source)
    expected = {key for key in refs if key[1] in DIRECT}
    counts = {r["task"]: int(r["inputs"]) for r in read(study.ADMISSION)}
    for row in rows:
        key = row["id"], row["view"]
        if key not in expected or row["kind"] != "diagnostic" or row["study"] != study.STUDY:
            raise ValueError("duplicate or misassigned replay")
        expected.remove(key)
        ref = refs[key]
        ms = float(row["grade_ms"])
        if (
            row["task"] != ref["task"]
            or row["seed"] != ref["seed"]
            or row["before"] != ref["outcome"]
            or not math.isfinite(ms)
            or ms < 0
            or row["after"] in ("", "infrastructure", "interrupted")
        ):
            raise ValueError("ineligible replay")
        if row["after"] == "pass" and (
            int(row["checked"]) != counts[ref["task"]]
            or int(row["missed"]) != 0
            or int(row["regressions"]) != 0
            or ms + float(ref["prep_ms"]) + float(ref["request_ms"]) > 1000 * DEADLINE + 0.002
        ):
            raise ValueError("ineligible success")
    if expected:
        raise ValueError("incomplete replay")
    result = {}
    for view in sorted({r["view"] for r in rows}):
        part = [r for r in rows if r["view"] == view]
        pairs = [(r["before"] == "pass", r["after"] == "pass") for r in part]
        result[view] = {
            "attempts": len(part),
            "before": sum(a for a, b in pairs),
            "after": sum(b for a, b in pairs),
            "gains": sum(b and not a for a, b in pairs),
            "losses": sum(a and not b for a, b in pairs),
            "points": cluster(
                (study.LOOKUP[r["task"]].public["app"], int(b) - int(a))
                for r, (a, b) in zip(part, pairs, strict=True)
            ),
            "changed": dict(
                Counter(r["before"] + "/" + r["after"] for r in part if r["before"] != r["after"])
            ),
            "tables": sum(r["checked"] != "" for r in part),
            "cases_on_pass": sum(int(r["checked"]) for r in part if r["after"] == "pass"),
        }
    return result


def analyze(rows, source=REFERENCE):
    if len({r["compiler"] for r in rows}) != 1 or any(
        not r["compiler"] or r["study"] not in {s.STUDY for s in TRIALS} for r in rows
    ):
        raise ValueError("inconsistent replays")
    return {
        s.STUDY: summarize([r for r in rows if r["study"] == s.STUDY], s, source) for s in TRIALS
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    parser.add_argument("--collect", nargs=2, type=Path, metavar=("STUDY020", "STUDY031"))
    parser.add_argument(
        "--references",
        type=Path,
        default=REFERENCE,
        help="directory with the original 020-attempts.csv and 031-attempts.csv",
    )
    args = parser.parse_args()
    if args.collect:
        if args.table.exists():
            parser.error("use a new destination")
        rows = [
            r
            for s, p in zip(TRIALS, args.collect, strict=True)
            for r in collect(p, s, args.references)
        ]
        analyze(rows, args.references)
        with args.table.open("x", encoding="ascii", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps(analyze(read(args.table), args.references), indent=2))
