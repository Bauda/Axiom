"""Make one prospective decision per arm. The ranker receives only one visible reply."""

import argparse
import time
from pathlib import Path

from axiom.call_expr import MAX_TEXT
from axiom.core import digest
from axiom.hints import advice

from ..hints.search import prepare, select
from ..ledger import claim, get, put, writer
from ..rewire.dialogue import DEADLINE
from ..rewire.public import project
from ..trial import grade_environment
from ..upgrade.tools import meter
from .feedback import public_check
from .run import sealed
from .study import SOURCE, branches, inventory, schedule


def language(arm):
    if arm in ("dynamic", "literal", "python"):
        return "python"
    if arm == "rust":
        return "rust"
    if arm in ("calls", "menu", "first", "guided", "expanded", "from_calls"):
        return "axiom"
    raise ValueError("unknown arm")


def draft(job, direct):
    """The remaining actions, their verdicts and model reasoning have no role here."""
    if job["arm"] == "first":
        if job["source"] or job["seed"]:
            raise ValueError("foreign automatic selection")
        return None
    record, events = direct[job["source"]]
    parent = record["job"]
    if (
        parent["arm"] != SOURCE[job["arm"]]
        or parent["id"] != job["source"]
        or any(parent[k] != job[k] for k in ("task", "task_id", "seed", "start"))
        or record["prepare"]
        or not events
        or events[0]["request"].get("kind") != "edit"
        or events[0]["request"].get("type") != "model"
    ):
        raise ValueError("foreign first turn")
    return events[0]


def short(task, arm, menus, text):
    menu = menus["dynamic" if arm == "dynamic" else "axiom"]
    options = menu["options"]
    if not options:
        return None, None, 0
    if arm == "first":
        return options[0]["expression"], 1, 0
    choice = advice(
        [k for k, _ in task["params"]], ["api." + f["name"] for f in task["api"]], options, text
    )
    i = choice["preferred"] or 1
    return options[i - 1]["expression"], i, len(choice["best"])


def decide(job, task, menus, first):
    """Charge the real first generation and all assistance anew, including failures."""
    t0 = time.monotonic()
    arm = job["arm"]
    raw = first["result"]["output"] if first else ""
    first_time = first["elapsed"] if first else 0
    prep = 0
    trials = pool = selected = ties = 0
    search = dict(solver_calls=0, solver_ns=0)
    stage = "empty"
    edit = None
    if arm == "literal":
        edit = raw
    elif len(raw) > MAX_TEXT:
        stage = "format"
    elif arm == "expanded":
        with meter() as search:
            doc = project(task)
            examples = {"examples": task["examples"]}
            space = prepare(
                doc, task["target"], examples, initial_ms=(time.monotonic() - t0) * 1000
            )
            result = select(doc, task["target"], examples, space, raw, "links")
        trials = result["trials"]
        pool = result["pool"]
        edit = result["expression"]
        stage = result["status"]
    else:
        menu = menus["dynamic" if arm == "dynamic" else "axiom"]
        prep = menu["seconds"]
        search["solver_calls"] = menu.get("solver", 0)
        pool = len(menu["options"])
        edit, selected, ties = short(task, arm, menus, raw)
        if edit is None and (menu.get("reason") == "timeout" or menu["stop"] == "timeout"):
            stage = "timeout"
    rank = time.monotonic() - t0
    feedback = None
    if edit is not None and prep + first_time + rank <= DEADLINE:
        start = time.monotonic()
        result = public_check(task, language(arm), edit)
        stage = result["stage"]
        feedback = dict(
            request=dict(type="check", lang=language(arm), text=edit),
            result={**result, "wall": time.monotonic() - start},
        )
    elapsed = first_time + time.monotonic() - t0
    limit = elapsed + prep > DEADLINE
    if limit:
        stage = "deadline"
    return dict(
        job=job,
        kind="derived",
        elapsed=elapsed,
        prepare=prep,
        deadline=limit,
        first=digest("sketch-first", first),
        feedback=feedback,
        search=search,
        rank=rank,
        pool=pool,
        trials=trials,
        ties=ties,
        final=dict(type="final", stage=stage, edit=edit, selected=selected),
    )


def load_decision(root, job, first, task, menus):
    r = get(root / "selections" / (job["id"] + ".json"), "selection")
    if (
        r["job"] != job
        or r["kind"] != "derived"
        or r["first"] != digest("sketch-first", first)
        or (r["prepare"] + r["elapsed"] > DEADLINE) != r["deadline"]
    ):
        raise ValueError("decision identity")
    if get(root / "branch-claims" / job["id"], "started")["job"] != job:
        raise ValueError("branch claim")
    events = [] if first is None else [first]
    raw = first["result"]["output"] if first else ""
    final = r["final"]
    if job["arm"] == "literal" and raw != final["edit"]:
        raise ValueError("altered first answer")
    if job["arm"] not in ("literal", "expanded") and len(raw) <= MAX_TEXT:
        expected = short(task, job["arm"], menus, raw)
        if (final["edit"], final["selected"], r["ties"]) != expected:
            raise ValueError("altered ranking")
    if r["feedback"]:
        f = r["feedback"]
        if f["request"] != {
            "type": "check",
            "lang": language(job["arm"]),
            "text": final["edit"],
        } or (not r["deadline"] and f["result"]["stage"] != final["stage"]):
            raise ValueError("different checked expression")
        events.append(f)
    elif final["stage"] == "passed" or (final["edit"] is not None and not r["deadline"]):
        raise ValueError("missing public check")
    return r, events


def review(root, *, create=False):
    live = sealed(root)
    tasks, menus = inventory()
    jobs = schedule(tasks, menus)
    direct = {r["job"]["id"]: (r, e) for r, e in live}
    derived = []
    for i, job in enumerate(branches(jobs), 1):
        first = draft(job, direct)
        k = job["task"]
        path = root / "selections" / (job["id"] + ".json")
        if create and not path.exists():
            if not claim(root / "branch-claims" / job["id"], job):
                raise ValueError("interrupted selection")
            put(path, "selection", decide(job, tasks[k], menus[k], first))
        derived.append(load_decision(root, job, first, tasks[k], menus[k]))
        if create and i % 40 == 0:
            print(i, "selected", flush=True)
    records = live + derived
    stamp = dict(
        count=len(records),
        identity=digest("sketch-roster", [digest("sketch-attempt", r) for r, _ in records]),
    )
    receipt = root / "roster.json"
    if create and not receipt.exists():
        put(receipt, "roster", stamp)
    if get(receipt, "roster") != stamp:
        raise ValueError("different decisions")
    return records


def choose(root):
    m = get(root / "manifest.json", "manifest")
    if m["kind"] != "empirical" or m["feedback"]["environment"] != grade_environment():
        raise ValueError("changed evaluator")
    with writer(root):
        print(len(review(root, create=True)), "total")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    choose(cli.parse_args().trial)
