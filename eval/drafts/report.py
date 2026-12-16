"""Audit 038 decisions and calculate paired estimates by application."""

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from ..analysis import percentile
from ..comparison import paired
from ..distance_replay import REFERENCE, TRIALS, read, references
from ..trial import DEADLINE
from .collect import ARMS
from .grade import cost
from .predict import MAX_POINTS, METHODS, select

SEED = 380711
COMPILER = "0.1.0.dev22"
VARY = (
    "method",
    "selected",
    "outcome",
    "checked",
    "regressions",
    "missed",
    "grade_ms",
    "grade_queries",
    "grade_solver_ms",
    "total_ms",
)
CONTRASTS = (
    ("combined", "first"),
    ("combined", "gate"),
    ("gate", "first"),
    ("overlap", "first"),
    ("cautious", "first"),
)


def audit(row, ref, checks):
    method = row["method"]
    terms = json.loads(row["terms"])
    defined = int(row["defined"])
    wins, losses = int(row["wins"]), int(row["losses"])
    if (
        row["kind"] != "diagnostic-038"
        or row["compiler"] != COMPILER
        or method not in METHODS
        or row["gate"] not in ("proved", "missing", "examples", "refuted")
        or not 0 <= defined <= int(row["points"]) <= MAX_POINTS
        or (row["gate"] == "missing" and defined)
        or wins < 0
        or losses < 0
        or wins + losses > defined
        or not 0 <= len(terms) == int(row["options"]) <= 6
        or any(
            type(a) is not int or type(b) is not int or not 0 <= a <= b <= defined for a, b in terms
        )
    ):
        raise ValueError("foreign decision")
    if (
        any(
            row[k] != ref[k]
            for k in ("study", "task", "id", "seed", "input", "output", "request_ms")
        )
        or row["locate_ms"] != ref["prep_ms"]
    ):
        raise ValueError("receipt mismatch")
    for k, v in row.items():
        if k.endswith("_ms") and (not math.isfinite(float(v)) or float(v) < 0):
            raise ValueError("invalid cost")
        if k.endswith("_queries") and int(v) < 0:
            raise ValueError("invalid query count")
    chosen = select(terms, wins, losses, row["gate"] == "proved")[method]
    total = cost(row, method, chosen) + float(row["grade_ms"])
    if int(row["selected"]) != chosen or abs(total - float(row["total_ms"])) > 0.00051:
        raise ValueError("altered decision or charge")
    result = row["outcome"]
    if (
        not result
        or result in ("infrastructure", "interrupted")
        or (total > 1000 * DEADLINE and result != "timeout")
    ):
        raise ValueError("ineligible result")
    if (result == "absent") != (not chosen) or (
        chosen > 0 and result not in ("pass", "wrong", "timeout")
    ):
        raise ValueError("unscored suggestion")
    if result in ("pass", "wrong") and (
        int(row["checked"]) != checks
        or int(row["regressions"]) < 0
        or int(row["missed"]) < 0
        or ((int(row["regressions"]) + int(row["missed"]) == 0) != (result == "pass"))
    ):
        raise ValueError("invalid checks")
    if method == "direct" and (result == "pass" and row["gate"] != "proved"):
        raise ValueError("winning draft failed public check")


def validate(rows, source=REFERENCE):
    expected = {}
    for s in TRIALS:
        admissions = {r["task"]: int(r["inputs"]) for r in read(s.ADMISSION)}
        for (_, view), ref in references(s, source).items():
            if ref["generation"] == ARMS[s] and view.startswith("axiom-"):
                for m in METHODS:
                    expected[ref["id"], m] = ref, admissions[ref["task"]]
    clocks = {}
    scores = {}
    for r in rows:
        key = (r["id"], r["method"])
        if key not in expected:
            raise ValueError("duplicate or misassigned decision")
        audit(r, *expected.pop(key))
        shared = {k: v for k, v in r.items() if k not in VARY}
        if clocks.setdefault(r["id"], shared) != shared:
            raise ValueError("inconsistent evidence")
        action = (r["study"], r["task"], r["selected"], r["seed"] if r["selected"] == "-1" else "")
        result = tuple(r[k] for k in VARY[2:-1])
        if r["outcome"] != "timeout" and scores.setdefault(action, result) != result:
            raise ValueError("inconsistent execution")
    if expected:
        raise ValueError("missing decisions")


def summarize(rows):
    passes = sum(r["outcome"] == "pass" for r in rows)
    first = rows[0]["method"] == "first"
    tokens = 0 if first else sum(int(r["input"]) + int(r["output"]) for r in rows)
    seconds = [float(r["total_ms"]) / 1000 for r in rows]
    return dict(
        passes=passes,
        attempts=len(rows),
        outcomes=Counter(r["outcome"] for r in rows),
        admitted=sum(r["selected"] == "-1" and r["gate"] == "proved" for r in rows),
        overruled=sum(int(r["selected"]) > 1 for r in rows),
        regressed=sum(int(r["regressions"] or 0) > 0 for r in rows),
        missed=sum(int(r["missed"] or 0) > 0 for r in rows),
        tokens_per_pass=round(tokens / passes, 2) if passes else None,
        seconds_per_pass=round(sum(seconds) / passes, 3) if passes else None,
        median=round(statistics.median(seconds), 3),
        p95=round(percentile(seconds, 0.95), 3),
        until=round(
            statistics.mean(
                elapsed if r["outcome"] == "pass" else DEADLINE
                for elapsed, r in zip(seconds, rows, strict=True)
            ),
            3,
        ),
    )


def compare(rows, a, b):
    app = {(s.STUDY, t.name): t.public["app"] for s in TRIALS for t in s.CASES}
    applications = defaultdict(list)
    by_id = defaultdict(dict)
    for r in rows:
        if r["method"] in (a, b):
            by_id[r["id"]][r["method"]] = r
    gains = losses = 0
    for group in by_id.values():
        ra, rb = group[a], group[b]
        yes, no = ra["outcome"] == "pass", rb["outcome"] == "pass"
        gains += int(yes and not no)
        losses += int(no and not yes)
        key = ra["study"], app[ra["study"], ra["task"]]
        applications[key].append((int(yes), int(no)))
    groups = defaultdict(list)
    for (study, _), outcomes in sorted(applications.items()):
        if len(outcomes) != 12:
            raise ValueError("missing application tasks")
        means = [(statistics.mean(part), 0, 0) for part in zip(*outcomes, strict=True)]
        groups[study].append(means)
    return dict(gains=gains, losses=losses, points=paired(groups, seed=SEED)["points"])


def report(rows, source=REFERENCE):
    validate(rows, source)
    result = {}
    for name in [s.STUDY for s in TRIALS] + ["both"]:
        part = [r for r in rows if name == "both" or r["study"] == name]
        direct = [r for r in part if r["method"] == "direct"]
        result[name] = dict(
            drafts=Counter(r["gate"] for r in direct),
            scenarios=sum(int(r["points"]) for r in direct),
            defined=sum(int(r["defined"]) for r in direct),
            methods={m: summarize([r for r in part if r["method"] == m]) for m in METHODS},
            paired={f"{a}/{b}": compare(part, a, b) for a, b in CONTRASTS},
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    parser.add_argument("--references", type=Path, default=REFERENCE)
    args = parser.parse_args()
    print(json.dumps(report(read(args.table), args.references), indent=2))
