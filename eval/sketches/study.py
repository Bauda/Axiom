"""One corpus, a fixed draw order and predeclared uses of the same first reply."""

import json
import random

from axiom import VERSION
from axiom.core import digest

from .. import sampling
from ..local import MODEL_ID, MODEL_SHA, sha
from ..rewire.dialogue import DEADLINE, REQUEST_TIMEOUT, TURNS, Dialogue
from ..rewire.public import rows
from .feedback import contract
from .paths import ADMITTED, MENUS, PUBLIC
from .prepare import identity

COMPILER = "0.1.0.dev33"
ARMS = ("python", "rust", "calls", "menu")
SEEDS = (560903, 560909, 560917)
SOURCE = dict(
    guided="python",
    dynamic="python",
    expanded="python",
    from_calls="calls",
    literal="python",
    first=None,
)
ASSISTANCE = "c87e94cab7eeca055a01d697b7d6012bad7891484efb850e7ddaba0abb6478bf"


FROZEN = {
    PUBLIC: "e77a3ff9aa46721a947699694c93827ecf20b707cab52a9aac099754053fcd56",
    MENUS: "bb4b07df0cb2706ef8989f4e06f432dbb03e70bcca18d392d0d1fc22c5e53381",
    ADMITTED: "4f37ecc2c9e32698c3c5c94aba7700ce9895c6b85fc1fd07650ab7ccdc3311fb",
}


def inventory():
    if any(sha(p) != stamp for p, stamp in FROZEN.items()):
        raise ValueError("changed public records")
    tasks = rows(PUBLIC)
    menus = json.loads(MENUS.read_bytes())
    if set(menus) != set(tasks) or len(tasks) != 40 or identity(menus) != ASSISTANCE:
        raise ValueError("changed inventory")
    for key, pair in menus.items():
        a = pair["axiom"]
        if a["task"] != digest("rewire-public", tasks[key]) or bool(a["decision"]) != bool(
            a["options"]
        ):
            raise ValueError("task or decision changed")
        for m in pair.values():
            if (
                not 0 < m["seconds"] < 6
                or len(m["options"]) > 6
                or [o["choice"] for o in m["options"]] != list(range(1, 1 + len(m["options"])))
            ):
                raise ValueError("menu bounds")
    return tasks, menus


def editor(task, arm, menu):
    return Dialogue(task, arm, menu["axiom"])


def schedule(tasks, menus):
    jobs = []
    for seed in SEEDS:
        keys = list(tasks)
        random.Random(seed).shuffle(keys)
        for i, k in enumerate(keys):
            t = tasks[k]
            j = i % len(ARMS)
            for arm in ARMS[j:] + ARMS[:j]:
                start = editor(t, arm, menus[k]).next()
                row = dict(
                    task=k,
                    app=t["app"],
                    family=t["family"],
                    arm=arm,
                    seed=seed,
                    task_id=digest("rewire-public", t),
                    start=digest("sketch-start", start),
                )
                row["id"] = digest("sketch-job", [row, MODEL_SHA])
                jobs.append(row)
    if len({r["id"] for r in jobs}) != len(jobs):
        raise ValueError("duplicate attempt")
    return jobs


def branches(jobs):
    decisions = []
    for j in jobs:
        for arm, source in SOURCE.items():
            first = arm == "first"
            if first and (j["arm"] != "python" or j["seed"] != SEEDS[0]):
                continue
            if not first and source != j["arm"]:
                continue
            d = dict(
                task=j["task"],
                app=j["app"],
                family=j["family"],
                task_id=j["task_id"],
                arm=arm,
                seed=0 if first else j["seed"],
                start="" if first else j["start"],
                source="" if first else j["id"],
            )
            decisions.append({**d, "id": digest("sketch-decision", d)})
    return decisions


def plan():
    tasks, menus = inventory()
    jobs = schedule(tasks, menus)
    derived = branches(jobs)
    maximum = len(jobs) * TURNS
    return dict(
        study="056",
        compiler=COMPILER,
        model=MODEL_ID,
        weights=MODEL_SHA,
        order=digest("sketch-order", jobs),
        assistance=identity(menus),
        public=sha(PUBLIC),
        menus=sha(MENUS),
        admission=sha(ADMITTED),
        sources=contract(),
        seeds=list(SEEDS),
        arms=list(ARMS),
        attempts=len(jobs),
        decisions=len(derived),
        branches=SOURCE,
        selection=digest("sketch-order", derived),
        max_requests=maximum,
        turns=TURNS,
        deadline_s=DEADLINE,
        request_s=REQUEST_TIMEOUT,
        max_output_per_request=sampling.VISIBLE_BUDGET + sampling.THINK_LIMIT,
        max_output=maximum * (sampling.THINK_LIMIT + sampling.VISIBLE_BUDGET),
        config=sampling.config(),
        sampling=sampling.SAMPLERS,
        paid_cap=0,
        estimate_s=len(jobs) * 19,
        basis="19 seconds per conversation from 035, excluding selection and grading",
        estimated_session_mib=512,
        energy_kwh=None,
        locked=False,
    )


def require_version():
    if VERSION != COMPILER:
        raise RuntimeError("run in the frozen 056 checkout")
