"""Select all 059 programs in a process with no grading information."""

import argparse
import random
import time
from pathlib import Path

from axiom import VERSION
from axiom.core import digest

from ..hints.choose import identity, roster, verify_guides
from ..hints.search import LIMIT_MS, Pool, select
from ..ledger import get, put
from ..rewire.public import project
from ..rewire.study import inventory
from .search import Bound, Ordered, prepare, union

GUIDES = "0eb286259963b26a163cc4d384daac5084549b1c3045059ee18e08bcd0b659cf"
METHODS = ("full", "order", "bound", "union")
METERS = ("input", "output", "visible", "seconds")


def blocks(tasks, menus):
    jobs = roster(tasks, menus)
    rng = random.Random(590227)
    names = list(tasks)
    rng.shuffle(names)
    for k in names:
        block = [j for j in jobs if j["task"] == k and j["arm"] == "python"]
        rng.shuffle(block)
        for job in block:
            methods = list(METHODS)
            rng.shuffle(methods)
            yield job, methods


def proposals(t, job, methods, guide, cache):
    start = time.monotonic()
    doc = project(t)
    target = t["target"]
    examples = {"examples": t["examples"]}
    draft = guide["text"]
    ms = (time.monotonic() - start) * 1000
    data = {}
    rows = []

    def pool(cls):
        index = (job["task"], cls) if cls is Pool else (job["id"], cls)
        owner = cache if cls is Pool else data
        if index not in owner:
            owner[index] = prepare(cls, doc, target, examples, draft, ms)
        return owner[index]

    for method in methods:
        if method == "union":
            full, _ = pool(Pool)
            bound, counters = pool(Bound)
            material = union(full, bound)
        else:
            material, counters = pool({"full": Pool, "order": Ordered, "bound": Bound}[method])
        chosen = select(doc, target, examples, material, draft, "links")
        rows.append(
            {
                **identity(job["task"], method, job),
                **{k: guide[k] for k in METERS},
                **chosen,
                **counters,
            }
        )
    return rows


def validate(rows, tasks, menus):
    ids = (identity(j["task"], m, j) for j, methods in blocks(tasks, menus) for m in methods)
    if len(rows) != 480:
        raise ValueError("decision count")
    for row, want in zip(rows, ids, strict=True):
        ok = row["status"] == "proved"
        if (
            {k: row[k] for k in want} != want
            or row["status"] not in ("proved", "timeout", "exhausted")
            or ok != (row["expression"] is not None)
            or ok != (row["snapshot"] is not None)
            or not 0 <= row["trials"] <= min(row["pool"], 48)
            or not 0 <= row["prep_ms"] <= row["search_ms"]
            or not 0 <= row["examined"] <= 24576
            or not 0 <= row["complete"] <= row["prefixes"] <= 24576
            or (ok and (not row["trials"] or row["search_ms"] >= LIMIT_MS))
        ):
            raise ValueError("invalid selection")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guides", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.out.exists() or args.out.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error("use a new path outside the source tree")
    tasks, menus = inventory()
    guides = verify_guides(roster(tasks, menus), get(args.guides, "035-guides"))
    if digest("input-guides", guides) != GUIDES:
        raise ValueError("the 053 draft archive changed")
    rows = []
    cache = {}
    for i, (job, methods) in enumerate(blocks(tasks, menus), 1):
        block = proposals(tasks[job["task"]], job, methods, guides[job["id"]], cache)
        rows.extend(block)
        if i % 3 == 0:
            cache.clear()
            print(i, "of 120", len(rows), "decisions", flush=True)
    validate(rows, tasks, menus)
    print(
        put(
            args.out,
            "059-selections",
            dict(compiler=VERSION, guides=digest("input-guides", guides), rows=rows),
        )
    )


if __name__ == "__main__":
    main()
