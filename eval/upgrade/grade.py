"""Grade the final submitted change only, after validating every sealed attempt."""

import argparse
import csv
import json
from pathlib import Path

from axiom.core import digest

from ..ledger import get, put, writer
from ..trial import grade_environment
from .admission import plans, row
from .corpus import INPUTS
from .dialogue import DEADLINE, language
from .public import ADMITTED, labels
from .run import sealed
from .study import inventory
from .tools import evaluate


def tables(tasks):
    with ADMITTED.open(encoding="ascii", newline="") as stream:
        admitted = list(csv.DictReader(stream))
    data = {}
    for (_, version, t, old, target), known in zip(plans(), admitted, strict=True):
        if any(known[k] != str(value) for k, value in row(t, old, target).items()):
            raise ValueError("unapproved grading data")
        if version:
            if t != tasks[t["id"]]:
                raise ValueError("changed user requirements")
            data[t["id"]] = (old, target)
    if set(tasks) != set(data):
        raise ValueError("unknown grade")
    return data


def behavior(task, lang, slots, data):
    r = evaluate(task, lang, slots, INPUTS)
    result = {k: r[k] for k in ("seconds", "solver_ns", "solver_calls")}
    if r["stage"] != "executed":
        return dict(**result, stage=r["stage"], inputs=0)
    if r["archive"] != task["compatibility"]:
        return dict(**result, stage="compatibility", inputs=0)
    old, target = data
    missed = regressed = 0
    for previous, y, got in zip(old, target, r["outputs"], strict=True):
        if y != got:
            if y == previous:
                regressed += 1
            else:
                missed += 1
    return dict(
        **result,
        stage="pass" if missed + regressed == 0 else "wrong",
        missed=missed,
        regressed=regressed,
        inputs=len(INPUTS),
        public=all(r["outputs"][INPUTS.index(tuple(xs))] == y for xs, y in task["examples"]),
        digest=digest("upgrade-result", [r["archive"], r["outputs"]]),
    )


def grade(task, record, data):
    final = record["final"]
    lang = language(record["job"]["arm"])
    spent = record["elapsed"] + record["prepare"]
    answer = final["edit"]
    result = dict(
        stage="deadline" if record["deadline"] else final["stage"],
        inputs=0,
        seconds=0.0,
        solver_ns=0,
        solver_calls=0,
    )
    if not record["deadline"] and final["stage"] == "passed":
        result = behavior(task, lang, answer, data)
        if result["stage"] not in ("pass", "wrong", "runtime") or not result.get("public", True):
            raise RuntimeError("public execution mismatch")
        if spent + result["seconds"] > DEADLINE:
            result["stage"] = "deadline"
    replay = None
    if lang == "axiom" and answer is not None and set(answer) == {"decision", *labels(task)}:
        # Keep a failed final edit as a failure even if its Python interpretation works.
        replay = behavior(task, "python", answer, data)
        replay["matches"] = bool(result.get("digest")) and result["digest"] == replay.get("digest")
        replay["within"] = spent + replay["seconds"] <= DEADLINE
    return dict(**result, transfer=replay)


def read(root, record):
    path = root / "grades" / (record["job"]["id"] + ".json")
    receipt = get(path, "verdict")
    if receipt["attempt"] != digest("upgrade-attempt", record):
        raise ValueError("foreign grade")
    return receipt["result"]


def score(root):
    attempts = sealed(root)
    manifest = get(root / "manifest.json", "manifest")
    tasks, _ = inventory()
    data = tables(tasks)
    with writer(root):
        judge = grade_environment()
        if judge != manifest["feedback"]["environment"]:
            raise ValueError("changed toolchain")
        stamp = root / "judge.json"
        if not stamp.exists():
            put(stamp, "judge", judge)
        if get(stamp, "judge") != judge:
            raise ValueError("invalid judge record")
        for i, (record, _) in enumerate(attempts, 1):
            job = record["job"]
            k = job["task"]
            path = root / "grades" / (job["id"] + ".json")
            if not path.exists():
                result = grade(tasks[k], record, data[k])
                put(path, "verdict", dict(attempt=digest("upgrade-attempt", record), result=result))
            read(root, record)
            if i % 20 == 0:
                print(i, "graded", flush=True)
        print(json.dumps(dict(graded=len(attempts), tasks=len(tasks))))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    score(cli.parse_args().trial)
