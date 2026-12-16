"""Evaluate the fixed 038 decisions. The selector runs in a separate process."""

import argparse
import csv
import json
import subprocess
import time
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.policy import consistent
from axiom.policy_examples import read_examples

from ..distance_replay import REFERENCE, TRIALS, read, records
from ..ledger import get
from ..policies.engine import tested
from ..policies.materials import encode
from ..policies.meter import meter
from ..trial import DEADLINE
from .collect import ARMS, KIND, choices, familiar, ms
from .predict import METHODS, select


def cost(r, method, selected):
    """Charge each view as a standalone attempt, sharing actual computations only once."""
    if method == "direct":
        return float(r["request_ms"]) + float(r["locate_ms"])
    total = float(r["common_ms"])
    if method != "first":
        total += sum(float(r[k]) for k in ("request_ms", "locate_ms", "read_ms"))
    if method in ("gate", "combined"):
        total += float(r["check_ms"])
    if selected != -1:
        total += float(r["search_ms"])
        if method in ("overlap", "cautious", "combined"):
            total += float(r["probe_ms"]) + float(r["vote_ms"])
    return total


def experiment(study, root, plans, source):
    approval = {r["task"]: r for r in read(study.ADMISSION)}
    archive = {
        (job["task"], job["seed"]): (job, view, answer, ref)
        for job, view, answer, ref in records(root, study, source)
        if job["arm"] == ARMS[study]
    }
    if set(plans) != set(study.LOOKUP):
        raise ValueError("unmatched tasks")
    for num, task in enumerate(study.CASES, 1):
        data = study.prepare_grade(task, approval[task.name])
        flow, raw, target, old = data
        _, histories = read_examples(flow, encode(task.public["examples"]))
        plan = plans[task.name]
        options = list(choices(flow, plan["menu"]))
        if len(options) > 6 or any(
            not consistent(f, histories) or f.interface != flow.interface for f in options
        ):
            raise ValueError("invalid candidate")
        grades = {}
        for seed, vote in zip(study.SEEDS, plan["votes"], strict=True):
            job, view, answer, ref = archive.pop((task.name, seed))
            draft = familiar(flow, answer)
            proposed = select(vote["terms"], vote["wins"], vote["losses"], vote["gate"] == "proved")
            if (
                vote["id"] != job["id"]
                or digest("attempt", answer) != vote["answer"]
                or (draft.identity if draft is not None else "") != vote["draft"]
                or vote["actions"] != proposed
                or len(vote["terms"]) != len(options)
            ):
                raise ValueError("decision identity mismatch")
            common = dict(
                kind="diagnostic-038",
                compiler=VERSION,
                study=study.STUDY,
                task=task.name,
                seed=seed,
                id=job["id"],
                gate=vote["gate"],
                options=len(options),
                points=plan["points"],
                defined=vote["defined"],
                terms=json.dumps(vote["terms"], separators=(",", ":")),
                wins=vote["wins"],
                losses=vote["losses"],
                request_ms=ref["request_ms"],
                locate_ms=ref["prep_ms"],
                input=ref["input"],
                output=ref["output"],
                common_ms=plan["common_ms"],
                search_ms=plan["search_ms"],
                search_queries=plan["queries"],
                search_solver_ms=plan["solver_ms"],
                probe_ms=plan["probe_ms"],
                read_ms=vote["read_ms"],
                check_ms=vote["check_ms"],
                gate_queries=vote["gate_queries"],
                gate_solver_ms=vote["gate_solver_ms"],
                vote_ms=vote["vote_ms"],
            )
            start = time.monotonic()
            try:
                direct = study.grade_one(task, view, answer, data)
            except subprocess.TimeoutExpired:
                direct = {"outcome": "timeout"}
            grades[-1] = direct, ms(start), direct.get("queries", 0), direct.get("solver_ms", 0)
            grades[0] = {"outcome": "absent"}, 0, 0, 0
            if vote["gate"] == "proved" and direct["outcome"] not in ("pass", "wrong"):
                raise ValueError("admitted draft did not run")
            for action in sorted(set(proposed.values()) - grades.keys()):
                start = time.monotonic()
                with meter() as metrics:
                    # tested performs a new full proof and a native isolated execution.
                    g = tested(options[action - 1], "axiom", raw, target, previous=old)
                if g["outcome"] not in ("pass", "wrong"):
                    raise ValueError("verified candidate did not run")
                grades[action] = g, ms(start), metrics["queries"], metrics["solver_ms"]
            for method in METHODS:
                action = proposed[method]
                g, elapsed, queries, solver_ms = grades[action]
                total = cost(common, method, action) + elapsed
                yield dict(
                    **common,
                    method=method,
                    selected=action,
                    outcome=g["outcome"] if total <= 1000 * DEADLINE else "timeout",
                    checked=g.get("cases", ""),
                    regressions=g.get("regressions", ""),
                    missed=g.get("missed", ""),
                    grade_ms=elapsed,
                    grade_queries=queries,
                    grade_solver_ms=solver_ms,
                    total_ms=round(total, 3),
                )
        print(study.STUDY, num, len(study.CASES), flush=True)
    if archive:
        raise ValueError("ungraded job")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("roots", nargs=2, type=Path, metavar="TRIAL")
    parser.add_argument("--references", type=Path, default=REFERENCE)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("use an unused output path")
    data = get(args.plan, KIND)
    if data["compiler"] != VERSION or set(data["plans"]) != {s.STUDY for s in TRIALS}:
        raise ValueError("wrong compiler or study")
    rows = [
        row
        for study, root in zip(TRIALS, args.roots, strict=True)
        for row in experiment(study, root, data["plans"][study.STUDY], args.references)
    ]
    with args.out.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
