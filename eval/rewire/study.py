"""Deterministic prospective schedule and the public evidence boundary."""

import json
import math
import random
from pathlib import Path

from axiom import VERSION
from axiom.core import digest

from .. import sampling
from ..local import MODEL_ID, MODEL_SHA, sha
from .dialogue import ARMS, DEADLINE, REQUEST_TIMEOUT, TURNS, Dialogue
from .feedback import contract
from .materials import identity
from .public import MENUS, PUBLIC, rows

STUDY = "035"
SEEDS = (350519, 350527, 350537)
ADMITTED = Path("research/035-admission.csv")


def inventory():
    tasks = rows()
    menus = json.loads(MENUS.read_bytes())
    if (
        set(menus) != set(tasks)
        or len(tasks) != 40
        or len({t["app"] for t in tasks.values()}) != 10
    ):
        raise ValueError("coverage")
    for k, t in tasks.items():
        menu = menus[k]
        if (
            menu["task"] != digest("rewire-public", t)
            or not 0 < menu["seconds"] < 60
            or [o["choice"] for o in menu["options"]] != list(range(1, 1 + len(menu["options"])))
            or len(menu["options"]) > 6
            or bool(menu["decision"]) != bool(menu["options"])
        ):
            raise ValueError("changed assistance")
    return tasks, menus


def schedule(tasks, menus):
    result = []
    for seed in SEEDS:
        keys = list(tasks)
        random.Random(seed).shuffle(keys)
        for i, k in enumerate(keys):
            t = tasks[k]
            j = i % len(ARMS)
            for arm in ARMS[j:] + ARMS[:j]:
                start = Dialogue(t, arm, menus[k]).next()
                row = dict(
                    task=k,
                    app=t["app"],
                    family=t["family"],
                    arm=arm,
                    seed=seed,
                    task_id=digest("rewire-public", t),
                    start=digest("rewire-start", start),
                )
                row["id"] = digest("rewire-job", [STUDY, row, MODEL_SHA])
                result.append(row)
    if len({r["id"] for r in result}) != len(result):
        raise ValueError("duplicate attempt")
    return result


def plan():
    tasks, menus = inventory()
    jobs = schedule(tasks, menus)
    maximum = len(jobs) * TURNS
    return dict(
        study=STUDY,
        compiler="0.1.0.dev21",
        model=MODEL_ID,
        weights=MODEL_SHA,
        order=digest("rewire-order", jobs),
        assistance=identity(menus),
        public=sha(PUBLIC),
        menus=sha(MENUS),
        admission=sha(ADMITTED),
        sources=contract(PUBLIC),
        seeds=list(SEEDS),
        arms=list(ARMS),
        attempts=len(jobs),
        max_requests=maximum,
        turns=TURNS,
        deadline_s=DEADLINE,
        request_s=REQUEST_TIMEOUT,
        max_output_per_request=sampling.VISIBLE_BUDGET + sampling.THINK_LIMIT,
        max_output=maximum * (sampling.THINK_LIMIT + sampling.VISIBLE_BUDGET),
        config=sampling.config(),
        sampling=sampling.SAMPLERS,
        paid_cap=0,
        estimate_s=math.ceil(len(jobs) * 1.6 * 8),
        basis="1.6 requests per attempt at eight seconds, excluding grading",
        estimated_session_mib=512,
        energy_kwh=None,
        locked=False,
    )


def require_version():
    if VERSION != "0.1.0.dev21":
        raise RuntimeError("run the frozen revision of dev21")
