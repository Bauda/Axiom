"""Private selection in a process with no task formulas. Preserve every chosen row."""

import argparse
import random
import time
from pathlib import Path

from axiom.core import digest
from axiom.parse import parse
from axiom.verify import verify
from eval.ledger import get, put

from .previews import METHODS, display, preview


def choose(records):
    if len(records) != 33 or len({r["id"] for r in records}) != 33:
        raise ValueError("incomplete inputs")
    programs = {}
    for rec in records:
        if set(rec) != {"id", "before", "after"}:
            raise ValueError("extraneous inputs")
        pair = parse(rec["before"]), parse(rec["after"])
        if any(verify(d)["status"] != "proved" for d in pair):
            raise ValueError("unverified commit")
        programs[rec["id"]] = pair
    rng = random.Random(571021)
    jobs = [(key, method) for key in programs for method in METHODS]
    rng.shuffle(jobs)
    rows = []
    for key, method in jobs:
        old, new = programs[key]
        start = time.perf_counter_ns()
        proposal = preview(old, new, method)
        rendered = display(new.names, proposal["examples"])
        elapsed = time.perf_counter_ns() - start
        rows.append(
            dict(id=key, method=method, elapsed_ns=elapsed, size=len(rendered.encode()), **proposal)
        )
    return dict(inputs=digest("preview-input", records), rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("selected", type=Path)
    args = cli.parse_args()
    if args.selected.resolve().is_relative_to(Path.cwd().resolve()):
        cli.error("private evidence must stay outside the source tree")
    if args.selected.exists():
        cli.error("supply a new path")
    data = choose(get(args.source, "previews"))
    print(len(data["rows"]), put(args.selected, "preview-choices", data))
