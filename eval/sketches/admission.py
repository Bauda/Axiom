"""Cross-language admission on every input, with separately executable negative controls."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from axiom.compose import amended
from axiom.core import digest
from axiom.modules import execute, resolve
from axiom.wiring import connect

from ..rewire.admission import examples, oracle, verify, write_json
from ..rewire.corpus import Change
from ..rewire.public import project
from .catalog import applications, document
from .mutations import ALTERNATIVES


def fingerprint(app, outputs):
    return digest("sketch-table", list(zip(app.inputs(), outputs, strict=True)))


def check_mutant(app, task, expected, expression, *, run):
    doc = project(task)
    change = Change("deliberate near miss", expression, None)
    proof = connect(doc, task["target"], expression)
    if proof["status"] != "proved":
        raise RuntimeError(("unproved mutation", task["id"], proof))
    graph = resolve(amended(doc, task["target"], proof["replacement"]))
    inputs = app.inputs()
    observed = [execute(graph, x) for x in inputs]
    mistakes = sum(a != b for a, b in zip(expected, observed, strict=True))
    public = all(observed[inputs.index(tuple(xs))] == y for xs, y in task["examples"])
    if mistakes == 0:
        raise ValueError(("unchanged mutation", task["id"]))
    if run and verify(app, change, task, observed, False) != graph.snapshot:
        raise ValueError("unreproducible negative control")
    return dict(
        mutation=graph.snapshot,
        mutant_table=fingerprint(app, observed),
        differences=mistakes,
        public_pass=int(public),
    )


def inventory():
    apps = applications()
    if (
        len(apps) != 20
        or len({a.slug for a in apps}) != 20
        or set(ALTERNATIVES) != {a.slug for a in apps}
        or sorted(Counter(a.family for a in apps).values()) != [4] * 5
    ):
        raise ValueError("unbalanced inventory")
    for app in apps:
        data = document(app)
        old = oracle(app, app.old)
        seen = set()
        for i, c in enumerate((app.old, *app.changes)):
            task = {**data, "id": f"{app.slug}_{i}", "request": c.text}
            target = oracle(app, c)
            n = sum(a != b for a, b in zip(old, target, strict=True))
            if tuple(target) in seen or (i and not 0 < n < len(target)):
                raise ValueError("indistinct or degenerate")
            seen.add(tuple(target))
            yield app, i, c, task, old, target, n


def material(*, run):
    tasks, records = [], []
    for app, i, c, task, old, target, n in inventory():
        mutant = dict(mutation="", mutant_table="", differences=0, public_pass=0)
        if i:
            task["examples"] = examples(app, old, target, len(tasks))
            tasks.append(task)
            mutant = check_mutant(app, task, target, ALTERNATIVES[app.slug][i - 1], run=run)
        snapshot = verify(app, c, task, target, i == 0) if run else ""
        records.append(
            dict(
                task=task["id"],
                app=app.slug,
                family=app.family,
                inputs=len(target),
                changed=n,
                preserved=len(target) - n,
                table=fingerprint(app, target),
                snapshot=snapshot,
                **mutant,
            )
        )
        if run:
            print(task["id"], flush=True)
    if len(tasks) != 40 or len(records) != 60:
        raise ValueError("incomplete")
    return tasks, records


def tables(tasks, path):
    with path.open(encoding="ascii", newline="") as stream:
        admitted = list(csv.DictReader(stream))
    data = {}
    for (app, i, _c, t, old, target, n), row in zip(inventory(), admitted, strict=True):
        if (
            row["task"] != t["id"]
            or row["table"] != fingerprint(app, target)
            or int(row["inputs"]) != len(target)
            or int(row["changed"]) != n
        ):
            raise ValueError("changed grading data")
        if i:
            t["examples"] = examples(app, old, target, len(data))
            if tasks[t["id"]] != t:
                raise ValueError("changed task")
            data[t["id"]] = (app.inputs(), old, target)
    if len(data) != 40 or set(data) != set(tasks):
        raise ValueError("incomplete tasks")
    return data


def write(public, admitted):
    if public.exists() or admitted.exists():
        raise ValueError("use new paths")
    tasks, records = material(run=True)
    write_json(public, tasks)
    with admitted.open("x", encoding="ascii", newline="") as stream:
        f = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
        f.writeheader()
        f.writerows(records)
    tables({t["id"]: t for t in tasks}, admitted)
    print(
        "admitted",
        len(tasks),
        sum(r["inputs"] for r in records),
        sum(r["inputs"] for r in records if r["mutation"]),
        sum(r["differences"] for r in records),
        sum(r["public_pass"] for r in records),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("public", type=Path)
    cli.add_argument("admission", type=Path)
    args = cli.parse_args()
    write(args.public, args.admission)
