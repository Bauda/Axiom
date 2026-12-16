"""Describe the selected trees without publishing any model or program text."""

import argparse
import csv
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.hints import Vocabulary

from ..hints.choose import roster, verify_guides
from ..ledger import get
from ..rewire.study import inventory
from .choose import GUIDES, validate


def counts(seal, archive):
    tasks, menus = inventory()
    guides = verify_guides(roster(tasks, menus), get(archive, "035-guides"))
    batch = get(seal, "059-selections")
    if (
        batch["compiler"] != VERSION
        or batch["guides"] != GUIDES
        or digest("input-guides", guides) != GUIDES
    ):
        raise ValueError("archive")
    validate(batch["rows"], tasks, menus)
    for r in batch["rows"]:
        t = tasks[r["task"]]
        vocab = Vocabulary([x[0] for x in t["params"]], ["api." + g["name"] for g in t["api"]])
        wanted = vocab.read(guides[r["id"]]["text"])
        candidate = vocab.read(r["expression"] or "")
        yield dict(
            id=r["id"],
            method=r["method"],
            calls=sum(k in vocab.functions for k in candidate.order),
            hint=len(wanted.links),
            found=len(candidate.links),
            shared=len(wanted.links & candidate.links),
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seal", type=Path)
    cli.add_argument("archive", type=Path)
    cli.add_argument("out", type=Path)
    opts = cli.parse_args()
    rows = list(counts(opts.seal, opts.archive))
    with opts.out.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
