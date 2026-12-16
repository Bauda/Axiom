"""Exhaustive agreement and deterministic public examples for study 035."""

import argparse
import csv
import json
import random
from pathlib import Path

from axiom.compose import amended
from axiom.core import digest
from axiom.modules import execute, resolve
from axiom.wiring import connect

from .corpus import applications
from .public import project
from .tools import LANGS, evaluate

SEED = 350513


def oracle(app, change):
    result = []
    for xs in app.inputs():
        y = change.oracle(*xs)
        if app.result == "bool":
            if type(y) is not bool:
                raise ValueError("boolean oracle")
        elif type(y) is not int or not 0 <= y <= 255:
            raise ValueError("byte oracle")
        result.append(y)
    return result


def examples(app, old, target, i):
    calls = app.inputs()
    changed = [j for j, (a, b) in enumerate(zip(old, target, strict=True)) if a != b]
    rng = random.Random(SEED + i)
    first = rng.choice(changed)
    second = rng.choice([j for j in range(len(target)) if j != first])
    return [[list(calls[j]), target[j]] for j in (first, second)]


def verify(app, change, task, expected, base):
    doc = project(task)
    target = task["target"]
    proof = connect(doc, target, change.expression)
    if proof["status"] != "proved":
        raise RuntimeError(proof)
    linked = resolve(amended(doc, target, proof["replacement"]))
    if base and resolve(doc).snapshot != linked.snapshot:
        raise ValueError("original application differs")
    inputs = app.inputs()
    outputs = [execute(linked, x) for x in inputs]
    if outputs != expected:
        raise RuntimeError("interpreter disagrees")
    for lang in LANGS:
        s = change.expression
        if lang == "rust":
            s = s.replace("api.", "api::")
        run = evaluate(task, lang, s, inputs)
        if run["stage"] != "executed":
            raise RuntimeError((task["id"], lang, run))
        if run["outputs"] != expected:
            raise RuntimeError((task["id"], lang, "reference mismatch"))
    return linked.snapshot


def admit():
    tasks, records = [], []
    for app in applications():
        t = app.document()
        old = oracle(app, app.old)
        seen = set()
        for i, c in enumerate((app.old, *app.changes)):
            task = {**t, "id": app.slug + "_" + str(i), "request": c.text}
            target = oracle(app, c)
            n = sum(a != b for a, b in zip(old, target, strict=True))
            if tuple(target) in seen or (i and not n):
                raise ValueError("indistinct")
            seen.add(tuple(target))
            if i:
                task["examples"] = examples(app, old, target, len(tasks))
                tasks.append(task)
            snapshot = verify(app, c, task, target, i == 0)
            records.append(
                dict(
                    task=task["id"],
                    app=app.slug,
                    family=app.family,
                    inputs=len(target),
                    changed=n,
                    preserved=len(target) - n,
                    table=digest(
                        "rewire-inputs-and-answers", list(zip(app.inputs(), target, strict=True))
                    ),
                    snapshot=snapshot,
                    executions="python rust axiom interpreter",
                )
            )
            print(task["id"], flush=True)
    if len(tasks) != 40 or len(records) != 50:
        raise ValueError("incomplete")
    return tasks, records


def write_json(path, data):
    with path.open("x", encoding="ascii", newline="\n") as f:
        json.dump(data, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("admission", type=Path)
    args = parser.parse_args()
    if args.public.exists() or args.admission.exists():
        raise ValueError("use new paths")
    tasks, records = admit()
    write_json(args.public, tasks)
    with args.admission.open("x", encoding="ascii", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(records)


if __name__ == "__main__":
    main()
