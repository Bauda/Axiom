"""After capture, freeze public-only decisions. Never import the task oracle here."""

import argparse
import sys
from pathlib import Path

from axiom.core import digest
from axiom.flow import parse_flow
from eval.ledger import claim, get, put, writer
from eval.trial import attempt, grade_environment, manifest

from . import study
from .baseline import read as baseline
from .interface import Edit
from .recovery import allowed, decide, direct


def public_only():
    if any(
        n in sys.modules
        for n in ("eval.policies.admission", "eval.policies.apps", "eval.marv.admit")
    ):
        raise ValueError("use a new public-only decision process")


def key(answer, tools):
    return digest("language-062-input", [digest("attempt", answer), tools])


def verify(row, answer, result):
    flow = parse_flow(study.LOOKUP[row["task"]].public["program"])
    item, status = direct(flow, row["arm"], answer)
    if status != result["status"] or item != (
        Edit(**result["direct"]) if result["direct"] else None
    ):
        raise ValueError("direct response changed")
    if result["decision"] is not None and not allowed(flow, row["arm"], Edit(**result["decision"])):
        raise ValueError("malformed replacement")
    search = result["search"]
    if result["trigger"] == "kept":
        if not item or result["decision"] != result["direct"] or search["first_id"] is not None:
            raise ValueError("changed an accepted edit")
    elif answer["stage"] == "generated":
        if (not item and result["trigger"] != status) or (
            not search["options"] and result["decision"]
        ):
            raise ValueError("missing public failure")
        if bool(search["options"]) != (search["first_id"] is not None):
            raise ValueError("search mismatch")
    if (
        type(result["direct_ns"]) is not int
        or type(result["tested_ns"]) is not int
        or type(result["total_ns"]) is not int
        or result["direct_ns"] <= 0
        or result["tested_ns"] < 0
        or result["direct_ns"] + result["tested_ns"] > result["total_ns"]
    ):
        raise ValueError("missing decision cost")
    return result


def validated(root, order, env):
    tools = digest("judge", env)
    items = {}
    firsts = baseline(root)
    for row in order:
        id_ = row["id"]
        a = attempt(root, row)
        k = key(a, tools)
        if get(root / "decision-claims" / id_, "started")["job"] != k:
            raise ValueError("foreign decision")
        record = get(root / "decisions" / (id_ + ".json"), "language-062-choice")
        if record["key"] != k:
            raise ValueError("mismatched attempt")
        r = verify(row, a, record["result"])
        first = r["search"]["first_id"]
        if r["trigger"] != "kept" and a["stage"] == "generated":
            expected = firsts[row["task"]]
            if (
                first != expected["first_id"]
                or r["search"]["options"] != expected["options"]
                or r["decision"] != expected["arms"][row["arm"]]["edit"]
            ):
                raise ValueError("inconsistent fallback")
        items[id_] = r
    if len(items) != len(order) or len(list((root / "decisions").glob("*.json"))) != len(order):
        raise ValueError("incorrect decision set")
    return items


def receipt(items, env):
    return dict(
        count=len(items), id=digest("language-062-decisions", items), env=digest("judge", env)
    )


def preselected(root, order, env):
    data = get(root / "selected.json", "language-062-seal")
    choices = validated(root, order, env)
    if data != receipt(choices, env):
        raise ValueError("changed choices")
    return choices


def select(root):
    public_only()
    if sys.platform != "linux":
        raise RuntimeError("run in the Linux judge environment")
    study.require_compiler(study.VERSION)
    baseline(root)
    order = manifest(root, study)["order"]
    env = grade_environment()
    env["tools"].update(study.external_tools())
    tools = digest("judge", env)
    with writer(root):
        if (root / "selected.json").exists() or (root / "judge.json").exists():
            raise ValueError("decisions closed")
        for row in order:
            attempt(root, row)
        for i, row in enumerate(order, 1):
            id_ = row["id"]
            a = attempt(root, row)
            k = key(a, tools)
            dest = root / "decisions" / (id_ + ".json")
            if not dest.exists():
                if not claim(root / "decision-claims" / id_, k):
                    raise ValueError("unresolved prior decision")
                result = decide(study.LOOKUP[row["task"]], a)
                put(dest, "language-062-choice", dict(key=k, result=verify(row, a, result)))
            if i % 20 == 0:
                print("selected", i, len(order), flush=True)
        public_only()
        data = receipt(validated(root, order, env), env)
        put(root / "selected.json", "language-062-seal", data)
        print("sealed", data["count"], data["id"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial", type=Path)
    select(p.parse_args().trial)
