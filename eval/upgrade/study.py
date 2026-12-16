"""Study 044 public inputs, resource caps, paired allocation and identities."""

import json
import math
import random

from axiom import VERSION
from axiom.core import digest

from .. import sampling
from ..interactive import Experiment
from ..local import MODEL_ID, MODEL_SHA, sha
from .dialogue import ARMS, DEADLINE, REQUEST_TIMEOUT, TURNS, Dialogue, cost
from .feedback import bridge, contract
from .prepare import identity
from .public import ADMITTED, HELP, PUBLIC, labels, rows

SEEDS = (440513, 440519, 440537)
COMPILER = "0.1.0.dev27"


def require_version():
    if VERSION != COMPILER:
        raise RuntimeError("run the frozen revision of dev27")


def inventory():
    tasks = rows()
    data = json.loads(HELP.read_bytes())
    if len(tasks) != 40 or len({t["app"] for t in tasks.values()}) != 20 or set(data) != set(tasks):
        raise ValueError("coverage")
    for k, t in tasks.items():
        row = data[k]
        if row["task"] != digest("upgrade-public", t) or len(t["compatibility"]) != 256:
            raise ValueError("changed compatibility data")
        for m, status in (("axiom", "proved"), ("python", "exhaustive")):
            item = row[m]
            if (
                not 0 < item["seconds"] < 60
                or not 0 <= item["examined"] <= 2 * 24576
                or min(item["solver_calls"], item["solver_ns"]) < 0
                or bool(item["slots"]) != (item["status"] == status)
                or (item["slots"] and set(item["slots"]) != set(labels(t)))
            ):
                raise ValueError("invalid assistance")
    return tasks, data


def schedule(tasks, menus):
    jobs = []
    for seed in SEEDS:
        keys = list(tasks)
        random.Random(seed).shuffle(keys)
        for i, k in enumerate(keys):
            t = tasks[k]
            pos = i % len(ARMS)
            for arm in ARMS[pos:] + ARMS[:pos]:
                first = Dialogue(t, arm, menus[k]).next()
                row = dict(
                    task=k,
                    app=t["app"],
                    family=t["family"],
                    arm=arm,
                    seed=seed,
                    task_id=digest("upgrade-public", t),
                    start=digest("upgrade-start", first),
                )
                row["id"] = digest("upgrade-job", ["044", row, MODEL_SHA])
                jobs.append(row)
    if len({r["id"] for r in jobs}) != 720:
        raise ValueError("schedule")
    return jobs


def plan():
    tasks, menus = inventory()
    jobs = schedule(tasks, menus)
    maximum = len(jobs) * TURNS
    return dict(
        study="044",
        compiler=COMPILER,
        model=MODEL_ID,
        weights=MODEL_SHA,
        order=digest("upgrade-order", jobs),
        assistance=identity(menus),
        public=sha(PUBLIC),
        menus=sha(HELP),
        admission=sha(ADMITTED),
        sources=contract(),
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
        estimate_s=math.ceil(len(jobs) * 1.8 * 8),
        basis="1.8 requests per attempt at eight seconds, before grading",
        estimated_session_mib=512,
        energy_kwh=None,
        locked=False,
    )


STUDY = Experiment(
    Dialogue, cost, inventory, schedule, plan, require_version, bridge, DEADLINE, REQUEST_TIMEOUT
)
