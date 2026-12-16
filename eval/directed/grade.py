"""Independent interpreter and isolated executable checks for complete 059 selections."""

import argparse
import csv
from pathlib import Path

from axiom import VERSION

from ..hints.grade import evidence
from ..ledger import get
from ..rewire.grade import tables
from ..rewire.study import inventory
from .choose import GUIDES, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seal", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    batch = get(args.seal, "059-selections")
    if batch["compiler"] != VERSION or batch["guides"] != GUIDES:
        raise ValueError("compiler version")
    tasks, menus = inventory()
    validate(batch["rows"], tasks, menus)
    rows = list(evidence(batch["rows"], tasks, tables(tasks)))
    with args.csv.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "decisions checked")


if __name__ == "__main__":
    main()
