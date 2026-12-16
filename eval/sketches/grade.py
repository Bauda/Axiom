"""Independent, complete execution only after committing all editor and branch decisions."""

import argparse
import json
from pathlib import Path

from axiom.core import digest

from ..ledger import get, put, writer
from ..rewire.dialogue import DEADLINE
from ..rewire.tools import evaluate
from ..trial import grade_environment
from ..upgrade.tools import meter
from .admission import tables
from .choose import language, review
from .feedback import candidate_error
from .paths import ADMITTED
from .study import inventory


def behavior(task, lang, edit, data, *, submission=False):
    inputs, old, target = data
    with meter() as usage:
        result = evaluate(task, lang, edit, inputs)
    out = dict(seconds=result["seconds"], **usage)
    if result["stage"] != "executed":
        if submission and candidate_error(lang, result):
            return dict(**out, stage="runtime", inputs=0, missed=None, regressed=None)
        raise RuntimeError(("cannot replay public pass", task["id"], lang, result["stage"]))
    got = result["outputs"]
    for xs, y in task["examples"]:
        value = got[inputs.index(tuple(xs))]
        if type(value) is not type(y) or value != y:
            raise RuntimeError("public execution mismatch")
    missed = regressed = 0
    for prior, y, v in zip(old, target, got, strict=True):
        if type(v) is not type(y) or v != y:
            if prior == y:
                regressed += 1
            else:
                missed += 1
    return dict(
        **out,
        stage="wrong" if missed + regressed else "pass",
        inputs=len(got),
        missed=missed,
        regressed=regressed,
        digest=digest("sketch-output", got),
    )


def grade(task, record, data):
    arm = record["job"]["arm"]
    lang = language(arm)
    final = record["final"]
    if record["deadline"] or final["stage"] != "passed":
        return dict(
            stage="deadline" if record["deadline"] else final["stage"],
            inputs=0,
            missed=None,
            regressed=None,
            seconds=0.0,
            solver_calls=0,
            solver_ns=0,
            transfer=None,
        )
    value = behavior(
        task, lang, final["edit"], data, submission=arm in ("python", "literal", "rust")
    )
    if value["seconds"] + record["elapsed"] + record["prepare"] > DEADLINE:
        value["stage"] = "deadline"
    transfer = None
    if lang == "axiom":
        transfer = behavior(task, "python", final["edit"], data)
        if transfer["digest"] != value["digest"]:
            raise RuntimeError("changed meaning in Python")
    return dict(**value, transfer=transfer)


def capacity(task, pair, data):
    result = {}
    known = {}
    for name in ("axiom", "dynamic"):
        tests = []
        for o in pair[name]["options"]:
            expr = o["expression"]
            value = behavior(task, "axiom" if name == "axiom" else "python", expr, data)
            if value["digest"] != known.setdefault(expr, value["digest"]):
                raise RuntimeError("different menu behavior")
            tests.append(dict(choice=o["choice"], **value))
        result[name] = tests
    return dict(task=task["id"], identity=digest("sketch-pair", pair), answers=result)


def read(root, record):
    r = get(root / "grades" / (record["job"]["id"] + ".json"), "verdict")
    if r["attempt"] != digest("sketch-attempt", record):
        raise ValueError("foreign grade")
    return r["result"]


def coverage(root, task, pair):
    r = get(root / "coverage" / (task["id"] + ".json"), "capacity")
    if (
        r["task"] != task["id"]
        or r["identity"] != digest("sketch-pair", pair)
        or set(r["answers"]) != {"axiom", "dynamic"}
    ):
        raise ValueError("foreign capacity")
    for name, answers in r["answers"].items():
        if [o["choice"] for o in pair[name]["options"]] != [v["choice"] for v in answers]:
            raise ValueError("missing option")
    return r["answers"]


def score(root):
    with writer(root):
        attempts = review(root)
        judge = grade_environment()
        if judge != get(root / "manifest.json", "manifest")["feedback"]["environment"]:
            raise ValueError("changed environment")
        tasks, menus = inventory()
        data = tables(tasks, ADMITTED)
        for i, (r, _) in enumerate(attempts, 1):
            j = r["job"]
            k = j["task"]
            p = root / "grades" / (j["id"] + ".json")
            if not p.exists():
                result = grade(tasks[k], r, data[k])
                put(p, "verdict", dict(attempt=digest("sketch-attempt", r), result=result))
            read(root, r)
            if i % 20 == 0:
                print(i, "graded", flush=True)
        for k, t in tasks.items():
            dest = root / "coverage" / (k + ".json")
            if not dest.exists():
                put(dest, "capacity", capacity(t, menus[k], data[k]))
            coverage(root, t, menus[k])
        print(json.dumps(dict(graded=len(attempts), tasks=len(tasks))))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    score(cli.parse_args().trial)
