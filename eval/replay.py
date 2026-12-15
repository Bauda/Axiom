"""Re-score the same infix outputs after the optional return change. Development only."""

import argparse
import json
from pathlib import Path

from .projections import score
from .tasks import tasks


def replay(path):
    known = {task[0]: task for task in tasks()}
    for line in path.read_text().splitlines():
        r = json.loads(line)
        if r["variant"] not in ("checked", "math") or r["stop"] == "length":
            continue
        task = known[r["task"]]
        prior = score(task, r["variant"], r["output"])
        if prior["outcome"] != r["outcome"]:
            raise ValueError(f"baseline changed for {task[0]}")
        now = score(task, r["variant"], r["output"], allow_return=True)
        yield [task[0], r["variant"], prior["outcome"], now["outcome"]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("attempts", type=Path)
    args = parser.parse_args()
    print("task,variant,before,after")
    for row in replay(args.attempts):
        print(",".join(row))
