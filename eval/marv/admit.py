"""Repeat native and conventional admission on the frozen study toolchain."""

import argparse
import csv
import hashlib
from pathlib import Path

from axiom.flow_cli import edit
from eval.policies import engine, study
from eval.policies.apps import APPS
from eval.policies.grading import prepare

from . import policy
from .interface import ARMS, CASES, source
from .recovery import attested, render


def run(flow, arm, edit_, raw, target, old):
    if edit_:
        changed, lang, override = attested(flow, arm, edit_)
    else:
        changed, lang, override = flow, "axiom" if arm in ("infix", "prefix") else arm, None
    if lang == "marv":
        return policy.tested(changed, raw, target, override, previous=old)
    return engine.tested(changed, lang, raw, target, override, previous=old)


def expected():
    with study.ADMISSION.open(encoding="ascii") as f:
        return {r["task"]: r for r in csv.DictReader(f)}


def collect():
    approved = expected()
    apps = {a.name: a for a in APPS}
    for t in CASES:
        flow, raw, target, old = prepare(t, approved[t.name])
        app = t.public["app"]
        step = int(t.name.rsplit("_", 1)[1])
        change = apps[app].changes[step - 1]
        desired = edit(flow, change.rule, "when", change.desired)
        guard = next(r.guard for r in desired.rules if r.name == change.rule)
        for arm in ARMS:
            proposal = render(flow, arm, change.rule, guard)
            if proposal is None:
                raise ValueError("intended behavior cannot be expressed")
            for base in (True, False) if step == 1 else (False,):
                text = source(flow, arm)
                item = run(flow, arm, None if base else proposal, raw, old if base else target, old)
                if item["outcome"] != "pass":
                    raise ValueError((t.name, arm, base, item["outcome"]))
                yield dict(
                    task=app if base else t.name,
                    arm=arm,
                    prompt_program=hashlib.sha256(text.encode()).hexdigest(),
                    inputs=item["cases"],
                    observed=item["observed"],
                    candidate=item["candidate_id"],
                    passed=1,
                )
        if step == 4:
            print("admitted", app, flush=True)


def audit(rows):
    expected_rows = {}
    for t, r in expected().items():
        app = t.rsplit("_", 1)[0]
        for arm in ARMS:
            expected_rows[t, arm] = r["inputs"], r["oracle"]
            expected_rows[app, arm] = r["inputs"], r["original"]
    for row in rows:
        key = row["task"], row["arm"]
        if (
            key not in expected_rows
            or expected_rows.pop(key) != (str(row["inputs"]), row["observed"])
            or str(row["passed"]) != "1"
            or any(len(bytes.fromhex(row[k])) != 32 for k in ("candidate", "prompt_program"))
        ):
            raise ValueError("invalid admission")
    if expected_rows:
        raise ValueError("missing admission rows")
    print(len(rows), "programs", sum(int(r["inputs"]) for r in rows), "transitions")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("table", type=Path)
    p.add_argument("--collect", action="store_true")
    args = p.parse_args()
    if args.collect:
        table = list(collect())
        audit(table)
        with args.table.open("x", encoding="ascii", newline="") as out:
            w = csv.DictWriter(out, fieldnames=table[0], lineterminator="\n")
            w.writeheader()
            w.writerows(table)
    else:
        with args.table.open(encoding="ascii") as f:
            audit(list(csv.DictReader(f)))
