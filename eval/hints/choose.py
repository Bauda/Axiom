"""Rank public programs. This step consumes only direct first turns and the public task files."""

import argparse
import random
import time
from collections import Counter
from pathlib import Path

from axiom import VERSION
from axiom.core import digest

from ..ledger import get, put
from ..rewire.public import project
from ..rewire.study import inventory, schedule
from .extract import ORDER
from .search import LIMIT_MS, prepare, select, shortlist

SOURCES = ("calls", "python", "rust")
METHODS = ("small", "names", "order", "links")
STATIC = ("first", "keywords")


def roster(tasks, menus):
    jobs = schedule(tasks, menus)
    if digest("rewire-order", jobs) != ORDER:
        raise ValueError("changed original order")
    return [j for j in jobs if j["arm"] in SOURCES]


def order(tasks, jobs):
    # Share preparation within one task. Rotate policies within that block.
    seed = random.Random(530711)
    projects = list(tasks)
    seed.shuffle(projects)
    for k in projects:
        block = [(m, None) for m in STATIC]
        block.extend((m, j) for j in jobs if j["task"] == k for m in METHODS)
        seed.shuffle(block)
        yield k, block


def identity(task, method, job):
    return dict(
        task=task,
        method=method,
        source=job["arm"] if job else "automatic",
        seed=job["seed"] if job else 0,
        id=job["id"] if job else "",
    )


def verify_guides(jobs, guides):
    for j, g in zip(jobs, guides, strict=True):
        if (
            g["id"] != j["id"]
            or not isinstance(g["text"], str)
            or not 0 < g["seconds"] < 90
            or not 0 < g["input"] <= 8192
            or not 0 <= g["output"] <= 8192
            or not 0 <= g["visible"] <= 8192
        ):
            raise ValueError("invalid private input")
    return {g["id"]: g for g in guides}


def choose_one(t, menu, block, guides):
    start = time.monotonic()
    doc = project(t)
    examples = {"examples": t["examples"]}
    target = t["target"]
    initial_ms = (time.monotonic() - start) * 1000
    full = prepare(doc, target, examples, initial_ms=initial_ms)
    small = shortlist(
        menu, [name for name, _ in t["params"]], ["api." + a["name"] for a in t["api"]]
    )
    for method, job in block:
        material = small if method in ("first", "small") else full
        if job is not None:
            guide = guides[job["id"]]
            text = guide["text"]
            usage = {k: guide[k] for k in ("input", "output", "visible", "seconds")}
        else:
            text = "" if method == "first" else t["request"].lower()
            usage = dict(input=0, output=0, visible=0, seconds=0.0)
        chosen = select(doc, target, examples, material, text, method)
        yield {**identity(t["id"], method, job), **usage, **chosen}


def validate(rows, tasks, jobs):
    expected = (identity(k, m, j) for k, b in order(tasks, jobs) for m, j in b)
    for r, want in zip(rows, expected, strict=True):
        if {k: r[k] for k in want} != want:
            raise ValueError("changed order")
        success = r["status"] == "proved"
        if (
            r["status"] not in ("proved", "timeout", "exhausted")
            or success != (r["expression"] is not None)
            or success != (r["snapshot"] is not None)
            or not 0 <= r["prep_ms"] <= r["search_ms"]
            or not 0 <= r["trials"] <= min(r["pool"], 48)
            or (success and (not r["trials"] or r["search_ms"] >= LIMIT_MS))
        ):
            raise ValueError("invalid candidate")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guides", type=Path)
    parser.add_argument("seal", type=Path)
    args = parser.parse_args()
    if args.seal.exists() or args.seal.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error("use a new private path outside the source tree")
    tasks, menus = inventory()
    jobs = roster(tasks, menus)
    guides = verify_guides(jobs, get(args.guides, "035-guides"))
    rows = []
    for i, (k, block) in enumerate(order(tasks, jobs), 1):
        chosen = list(choose_one(tasks[k], menus[k], block, guides))
        rows.extend(chosen)
        print(i, "of", len(tasks), Counter(r["status"] for r in chosen), flush=True)
    validate(rows, tasks, jobs)
    batch = dict(compiler=VERSION, guides=digest("input-guides", guides), rows=rows)
    print(len(rows), put(args.seal, "053-selections", batch))


if __name__ == "__main__":
    main()
