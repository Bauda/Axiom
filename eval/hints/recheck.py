"""Audit 053 short-list hint behavior through the installed command dispatcher."""

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path

from axiom import VERSION
from axiom.cli import dispatch
from axiom.core import digest

from ..ledger import get
from ..rewire.public import project
from ..rewire.study import inventory
from .choose import roster, verify_guides
from .report import load


def audit(guides=None):
    tasks, menus = inventory()
    expected = {}
    if guides is not None:
        jobs = roster(tasks, menus)
        drafts = verify_guides(jobs, get(guides, "035-guides"))
        rows, _, _ = load(Path("research/053-outcomes.csv"))
        expected = {r["id"]: r["snapshot"] for r in rows if r["method"] == "small"}
        if set(drafts) != set(expected):
            raise ValueError("incomplete guide set")
    else:
        jobs = []
        drafts = {}
    outcomes = Counter()
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "app.axm"
        examples = Path(work) / "cases.json"
        for task_id, t in tasks.items():
            source.write_text(json.dumps(project(t)), encoding="utf-8")
            examples.write_text(json.dumps({"examples": t["examples"]}), encoding="utf-8")
            cmd = ["module", "suggest", str(source), t["target"], str(examples)]
            menu = menus[task_id]
            choices = menu["options"]

            def checked(suffix, cmd=cmd, choices=choices, menu=menu, task_id=task_id):
                result = dispatch(cmd + suffix)
                if (
                    result["status"] != "suggested"
                    or result["options"] != choices
                    or digest("decision", result["decision"])
                    != digest("decision", menu["decision"])
                ):
                    raise ValueError((task_id, "changed menu"))
                return result

            if "advice" in checked([]):
                raise ValueError("unexpected advice")
            outcomes["menus"] += 1
            if not jobs:
                for option in choices:
                    chosen = checked(["--hint", option["expression"]])["advice"]
                    if option["choice"] not in chosen["best"]:
                        raise ValueError((task_id, "missing exact evidence"))
                    outcomes["self_checks"] += 1
                continue
            for job in jobs:
                if job["task"] != task_id:
                    continue
                hint = drafts[job["id"]]["text"]
                chosen = checked(["--hint", hint])["advice"]
                top = chosen["preferred"]
                if top is None:
                    # The 053 control retained the first option in the absence of evidence.
                    outcomes["no_overlap"] += 1
                    top = 1
                elif len(chosen["best"]) > 1:
                    outcomes["tie"] += 1
                else:
                    outcomes["unique"] += 1
                if choices[top - 1]["snapshot"] != expected.pop(job["id"]):
                    raise ValueError((job["id"], "different selection"))
                outcomes["matched"] += 1
            print(task_id, outcomes["matched"], flush=True)
    if expected:
        raise ValueError("incomplete check")
    return {"version": VERSION, **outcomes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guides", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.guides), sort_keys=True))


if __name__ == "__main__":
    main()
