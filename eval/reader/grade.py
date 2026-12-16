"""Recheck every compiled candidate on Linux after all decisions are sealed."""

import argparse
import json
from pathlib import Path

from axiom.core import digest
from eval.ledger import put
from eval.local import sha

from .study import METHODS, sealed

HISTORY = "aa7ddd82163e202e30ee661264245284c429686a24861483e28aa7a472e39cc3"


def history():
    from bench.relative import read

    path = Path("research/039-grades.csv")
    if sha(path) != HISTORY:
        raise ValueError("unexpected historical grades")
    records = [r for r in read(path) if r["method"] == "relations"]
    lookup = {(r["study"], r["task"]): r for r in records}
    if len(lookup) != 80 or len(records) != 80:
        raise ValueError("expected 80 unique tasks")
    return lookup


def recheck(rows):
    from axiom.flow_cli import edit
    from axiom.guard_search import fits
    from axiom.policy_examples import read_examples
    from bench.relative import read
    from eval.policies import study as policy
    from eval.policies.engine import tested
    from eval.policies.materials import encode
    from eval.review import study as review

    past = history()
    checked = {}
    for s, study in (("020", policy), ("031", review)):
        approvals = {r["task"]: r for r in read(study.ADMISSION)}
        for task in study.CASES:
            row = rows[len(checked)]
            if (s, task.name) != (row["study"], row["task"]):
                raise ValueError("grade order differs")
            ref = past[s, task.name]
            ids = [c["id"] for c in row["cards"]]
            if (
                digest("relative-039-order", ids) != ref["order"]
                or len(ids) != len(set(ids))
                or len(ids) != len(ref["answers"])
            ):
                raise ValueError("different proposal identities")
            approval = approvals[task.name]
            flow, raw, target, old = study.prepare_grade(task, approval)
            _, h = read_examples(flow, encode(task.public["examples"]))
            actual = []
            for c in row["cards"]:
                candidate = edit(flow, c["rule"], "when", c["when"])
                if candidate.identity != c["id"] or not fits(candidate, h):
                    raise ValueError("unapproved candidate")
                g = tested(candidate, "axiom", raw, target, previous=old)
                if (
                    g["outcome"] not in ("pass", "wrong")
                    or int(g["cases"]) != int(approval["inputs"])
                    or "regressions" not in g
                ):
                    raise ValueError("backend or oracle failure")
                actual.append("1" if g["outcome"] == "pass" else "0")
            if "".join(actual) != ref["answers"]:
                raise ValueError("historical verdict changed")
            checked[s, task.name] = dict(mask=ref["answers"], cases=int(approval["inputs"]))
            if len(checked) % 5 == 0:
                print("rechecked", len(checked), len(rows), flush=True)
    if set(checked) != set(past):
        raise ValueError("partial recheck")
    return checked


def grade(path, output):
    from bench.relative import write
    from eval.session_report import boards

    rows, ranking, start, costs = sealed(path)
    checked = recheck(rows)
    counts = []
    total = 0
    for row, choices in zip(rows, ranking["results"], strict=True):
        s, t = row["study"], row["task"]
        case = checked[s, t]
        mask = case["mask"]
        total += len(mask) * case["cases"]
        for method in METHODS:
            result = choices[method].copy()
            index = result.pop("order")[0] if result["eligible"] else -1
            result["eligible"] = int(result["eligible"])
            counts.append(
                dict(
                    study=s,
                    task=t,
                    app=row["app"],
                    method=method,
                    options=len(mask),
                    position=index + 1,
                    passed=int(index >= 0 and mask[index] == "1"),
                    cases=case["cases"],
                    **result,
                )
            )
    board = path / "board.csv"
    telemetry = boards(board.read_text().splitlines()) if board.exists() else None
    cards = [c["counts"] for r in rows for c in r["cards"]]
    report = dict(
        ranking=digest("ledger/reader-061-ranking", ranking),
        worker=start["worker"],
        preflight={k: v for k, v in start["preflight"].items() if k != "probes"},
        tokens=ranking["counts"],
        costs={k: v for k, v in costs.items() if k not in ("ticks", "overhead")},
        setup_ns=start["setup_ns"],
        rank_ns=sum(costs["overhead"]),
        board=telemetry,
        verified=len(cards),
        cases=total,
        consequences={k: sum(c[k] for c in cards) for k in cards[0]},
    )
    put(path / "grade.json", "reader-061-grade", dict(report=report, counts=counts))
    write(output, counts)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    grade(args.root, args.output)
