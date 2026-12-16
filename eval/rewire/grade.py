"""Score one frozen edit per attempt after complete generation. Linux judge only."""

import argparse
import csv
import json
from pathlib import Path

from axiom.core import digest

# This judge can run from a separate revision against a sealed checkout.
# Import every dependency from the original capture on PYTHONPATH.
from eval.ledger import get, put, writer
from eval.rewire.admission import examples, oracle
from eval.rewire.corpus import applications
from eval.rewire.dialogue import DEADLINE, language
from eval.rewire.run import sealed
from eval.rewire.study import ADMITTED, inventory
from eval.rewire.tools import evaluate
from eval.trial import grade_environment


def tables(tasks):
    with ADMITTED.open(encoding="ascii", newline="") as stream:
        admitted = {r["task"]: r for r in csv.DictReader(stream)}
    out = {}
    for app in applications():
        inputs = app.inputs()
        old = oracle(app, app.old)
        for i, c in enumerate((app.old, *app.changes)):
            key = app.slug + "_" + str(i)
            target = oracle(app, c)
            stamp = digest("rewire-inputs-and-answers", list(zip(inputs, target, strict=True)))
            if admitted[key]["table"] != stamp:
                raise ValueError("unapproved grading table")
            if i:
                data = {
                    **app.document(),
                    "id": key,
                    "request": c.text,
                    "examples": examples(app, old, target, len(out)),
                }
                if tasks[key] != data:
                    raise ValueError("changed examples or requirements")
                out[key] = inputs, old, target
    if set(out) != set(tasks) or len(admitted) != 50:
        raise ValueError("admission count")
    return out


def behavior(task, lang, expr, data, *, submission=False):
    inputs, old, target = data
    run = evaluate(task, lang, expr, inputs)
    # The conventional Python wrapper checks the result type and range on
    # every row. A public pass does not imply the remaining rows are legal.
    if (
        submission
        and lang == "python"
        and run["stage"] == "runtime"
        and run.get("detail", "").startswith("crash ")
        and run["detail"].endswith("ValueError: out of range")
    ):
        return dict(stage="runtime", seconds=run["seconds"], missed=None, regressed=None, inputs=0)
    if run["stage"] != "executed":
        raise RuntimeError(
            ("publicly accepted program failed to execute", task["id"], lang, run["stage"])
        )
    got = run["outputs"]
    for xs, y in task["examples"]:
        if got[inputs.index(tuple(xs))] != y:
            raise RuntimeError("public execution mismatch")
    missed = regressed = 0
    for previous, y, observed in zip(old, target, got, strict=True):
        if type(y) is not type(observed) or observed != y:
            if y == previous:
                regressed += 1
            else:
                missed += 1
    return dict(
        stage="pass" if not missed + regressed else "wrong",
        seconds=run["seconds"],
        missed=missed,
        regressed=regressed,
        inputs=len(inputs),
        digest=digest("rewire-result", got),
    )


def grade(task, record, data):
    final = record["final"]
    lang = language(record["job"]["arm"])
    spent = record["elapsed"] + record["prepare"]
    if record["deadline"] or final["stage"] != "passed":
        return dict(
            stage="deadline" if record["deadline"] else final["stage"],
            inputs=0,
            missed=None,
            regressed=None,
            seconds=0.0,
            transfer=None,
        )
    result = behavior(task, lang, final["edit"], data, submission=True)
    if spent + result["seconds"] > DEADLINE:
        result["stage"] = "deadline"
    transfer = None
    if lang == "axiom":
        control = behavior(task, "python", final["edit"], data)
        if control["digest"] != result["digest"]:
            raise RuntimeError("different results in Python")
        transfer = control["seconds"]
    return {**result, "transfer": transfer}


def read(root, record):
    path = root / "grades" / (record["job"]["id"] + ".json")
    receipt = get(path, "verdict")
    if receipt["attempt"] != digest("rewire-attempt", record):
        raise ValueError("foreign grade")
    return receipt["result"]


def capacity(tasks, menus, data):
    records = []
    for k, t in tasks.items():
        answers = []
        for o in menus[k]["options"]:
            value = behavior(t, "axiom", o["expression"], data[k])
            answers.append(dict(choice=o["choice"], **value))
        records.append(dict(task=k, app=t["app"], answers=answers))
    return records


def score(root):
    attempts = sealed(root)
    manifest = get(root / "manifest.json", "manifest")
    tasks, menus = inventory()
    data = tables(tasks)
    with writer(root):
        judge = grade_environment()
        if judge != manifest["feedback"]["environment"]:
            raise ValueError("changed conventional toolchain")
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
                put(path, "verdict", dict(attempt=digest("rewire-attempt", record), result=result))
            read(root, record)
            if i % 20 == 0:
                print(i, "graded", flush=True)
        path = root / "capacity.json"
        if not path.exists():
            put(path, "capacity", capacity(tasks, menus, data))
        records = get(path, "capacity")
        if [r["task"] for r in records] != list(tasks):
            raise ValueError("incomplete coverage")
        print(
            json.dumps(
                dict(
                    graded=len(attempts),
                    applications=len(records) // 4,
                    menus=len(records),
                    options=sum(len(r["answers"]) for r in records),
                )
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    score(parser.parse_args().trial)


if __name__ == "__main__":
    main()
