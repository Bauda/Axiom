"""Generate example-guided menus with no access to the oracle during search."""

import argparse
import json
import random
import time
from dataclasses import replace
from pathlib import Path

from axiom.core import digest
from axiom.wiring import suggest

METHODS = ("labels", "seeds", "mixed")
SIZES = (1, 2, 4)
MODES = ("plain", "crowded")


def public():
    from .assembly_cases import CASES, TARGET
    from .assembly_partial import PARTIAL

    tasks = []
    for i, case in enumerate(CASES + PARTIAL):
        chosen = random.Random(340417 + i).sample(case.table(), 4)
        weak = replace(case, post="true", oracle=None)
        for mode in MODES:
            tasks.append(
                dict(
                    case=case.name,
                    mode=mode,
                    target=TARGET,
                    module=weak.draft(mode),
                    examples=[[list(xs), y] for xs, y in chosen],
                )
            )
    return tasks


def jobs(tasks):
    queue = [(t, n, m) for t in tasks for n in SIZES for m in METHODS]
    random.Random(340421).shuffle(queue)
    return queue


def attempt(t, n, method):
    examples = {"examples": t["examples"][:n]}
    start = time.monotonic()
    answer = suggest(t["module"], t["target"], examples, method=method)
    elapsed = round(1000 * (time.monotonic() - start), 3)
    if answer["status"] not in ("unknown", "suggested"):
        raise RuntimeError(answer)
    return dict(
        case=t["case"],
        mode=t["mode"],
        method=method,
        labels=n,
        task=digest("examples-task", [t["module"], examples, t["target"]]),
        status=answer["status"],
        reason=answer.get("code", ""),
        stop=answer.get("stop", ""),
        options=answer.get("options", []),
        decision=answer.get("decision"),
        probes=answer.get("probes"),
        queries=answer["solver_calls"],
        examined=answer["search"].get("examined", 0),
        ms=elapsed,
    )


def collect(tasks):
    rows = []
    for i, job in enumerate(jobs(tasks), 1):
        rows.append(attempt(*job))
        if i % 20 == 0:
            print(i, flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "collect"))
    parser.add_argument("data", type=Path)
    parser.add_argument("menus", type=Path, nargs="?")
    args = parser.parse_args()
    generate = args.action == "collect"
    if generate != bool(args.menus):
        parser.error("prepare TASKS or collect TASKS MENUS")
    out = args.menus if generate else args.data
    if out.exists():
        raise ValueError("use a new path")
    data = collect(json.loads(args.data.read_bytes())) if generate else public()
    with out.open("x", encoding="ascii", newline="\n") as f:
        json.dump(data, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
