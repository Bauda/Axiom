"""Check native Marv transitions against all the independent 020 tables."""

import argparse
import csv
import statistics
from pathlib import Path

from axiom.flow import names
from axiom.flow_cli import edit

from ..policies.admission import sha
from ..policies.apps import APPS
from ..policies.grading import prepare
from ..policies.prompts import CASES
from ..policies.study import ADMISSION
from .build import COMPILER
from .policy import expression, program, tested


def replacement(flow, change):
    expected = edit(flow, change.rule, "when", change.desired)
    amended = next(rule for rule in expected.rules if rule.name == change.rule)
    choice = (change.rule, expression(amended.guard, names(flow.scope)))
    if program(expected) != program(flow, choice):
        raise ValueError("edit changed more than one condition")
    return choice


def collect():
    with ADMISSION.open(encoding="ascii") as f:
        approved = {r["task"]: r for r in csv.DictReader(f)}
    apps = {a.name: a for a in APPS}
    for t in CASES:
        flow, raw, target, old = prepare(t, approved[t.name])
        app = apps[t.public["app"]]
        index = int(t.name.rsplit("_", 1)[1])
        if index == 1:
            yield inspect(app.name, flow, raw, old, old, None)
        override = replacement(flow, app.changes[index - 1])
        yield inspect(t.name, flow, raw, old, target, override)


def inspect(task, flow, raw, previous, expected, override):
    result = tested(flow, raw, expected, override, previous=previous)
    if result["outcome"] != "pass" or result["regressions"] or result["missed"]:
        raise RuntimeError((task, result))
    return dict(
        task=task,
        compiler=COMPILER,
        source=sha(program(flow, override).encode()),
        events=sha(raw),
        oracle=sha(expected),
        **result,
    )


def audit(rows):
    with ADMISSION.open(encoding="ascii") as f:
        admitted = list(csv.DictReader(f))
    keyed = {r["task"]: r for r in rows}
    keys = [r["task"] for r in admitted]
    names = {k.rsplit("_", 1)[0] for k in keys}
    if set(keyed) != names | set(keys) or len(keyed) != len(rows):
        raise ValueError("missing or duplicate task")
    for a in admitted:
        for version in ("original", "oracle"):
            name = a["task"] if version == "oracle" else a["task"].rsplit("_", 1)[0]
            r = keyed[name]
            if (
                r["compiler"] != COMPILER
                or r["observed"] != r["oracle"]
                or r["observed"] != a[version]
                or r["events"] != a["events"]
                or int(r["cases"]) != int(a["inputs"])
                or r["outcome"] != "pass"
                or int(r["regressions"])
                or int(r["missed"])
                or any(len(bytes.fromhex(r[k])) != 32 for k in ("candidate_id", "source"))
                or any(not 0 < float(r[k]) < 90 for k in ("build_s", "run_s"))
            ):
                raise ValueError("admission mismatch for " + name)
    for k in (names, keys):
        print(len(k), "programs", sum(int(keyed[name]["cases"]) for name in k), "cases")
    for stage in ("build_s", "run_s"):
        values = [float(r[stage]) for r in rows]
        print(stage, "total", round(sum(values), 3), "median", round(statistics.median(values), 5))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    if args.collect:
        if args.path.exists():
            parser.error("use a new path")
        rows = list(collect())
        audit(rows)
        with args.path.open("x", encoding="ascii", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        with args.path.open(encoding="ascii") as f:
            audit(list(csv.DictReader(f)))


if __name__ == "__main__":
    main()
