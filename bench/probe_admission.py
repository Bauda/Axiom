"""Cross-language admission for 055 before testing a migration strategy."""

import argparse
import csv
import json
from pathlib import Path

from axiom.core import digest
from axiom.modular import Engine
from axiom.module_relation import Relation
from axiom.modules import execute, resolve

from .assembly import check_native
from .default_cases import API, LAYOUTS, NEW, OLD
from .probe_cases import CASES, GROUPS

ADMISSION = "787cc0e14275f2e1898a0ed089957d3b5454f9074e0e904b27d236041f317346"


def wrong(c, layout):
    doc = c.reference(layout)
    fake = "option" if layout == "named" else "apply"
    doc["bindings"][c.destination]["let"][0][1] = API + "." + fake
    return doc


def admitted(c, layout, *, run):
    doc = c.document(layout)
    original = resolve(doc)
    right = c.reference(layout)
    proposed = resolve(right)
    faulty = wrong(c, layout)
    mutation = resolve(faulty)
    if run:
        for graph in (original, proposed, mutation):
            receipt = Engine().verify(graph)
            if receipt["status"] != "proved":
                raise ValueError((c.name, layout, "proof", receipt.get("code")))
        relation = Relation(original, proposed, 12000, "callers")
        for name in proposed.order:
            before = c.old_name if name == c.destination else name
            if relation.run(before, name)["status"] != "proved":
                raise ValueError((c.name, layout, "relation", name))
    counts = {}
    for prefix, source in ((OLD, doc), (NEW, right)):
        tables = c.tables(prefix)
        entries = {}
        for name, table in tables.items():
            value = digest("component-table", table)
            if run and check_native(resolve({**source, "entry": name}), table) != value:
                raise ValueError((c.name, layout, name))
            entries[name] = value
        counts[prefix] = digest("055-output", entries)
    rows = tables[c.destination]
    if len({xs for xs, y in rows}) != len(rows) or len({y for xs, y in rows}) < 2:
        raise ValueError((c.name, "insufficient oracle"))
    # Check every legal example against the other library call. Rebuild that
    # mutant too, so a failed parse can never count as a killed mutation.
    negative = [(xs, execute(mutation, xs, c.destination)) for xs, _ in rows]
    different = sum(y != z for (_, y), (_, z) in zip(rows, negative, strict=True))
    if not different:
        raise ValueError((c.name, "unchanged mutation"))
    bad = digest("component-table", negative)
    if run and check_native(resolve({**faulty, "entry": c.destination}), negative) != bad:
        raise ValueError((c.name, "bad execution"))
    return dict(
        case=c.name,
        layout=layout,
        inputs=len(rows),
        before=original.snapshot,
        after=proposed.snapshot,
        mutation=mutation.snapshot,
        different=different,
        mutant_table=bad,
        **counts,
    )


def review(path, *, run):
    if len(set(c.name for c in CASES)) != 30 or any(len(group) != 10 for group in GROUPS.values()):
        raise ValueError("case inventory")
    records = []
    for c in CASES:
        for layout in LAYOUTS:
            records.append(admitted(c, layout, run=run))
        if run:
            print(len(records), c.name, flush=True)
    if (
        digest(
            "055-admission", [[r["case"], r["layout"], r["before"], r["after"]] for r in records]
        )
        != ADMISSION
    ):
        raise ValueError("changed projects")
    if run:
        with path.open("x", encoding="ascii", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    with path.open(encoding="ascii", newline="") as stream:
        read = list(csv.DictReader(stream))
    if read != [{k: str(v) for k, v in row.items()} for row in records]:
        raise ValueError("changed evidence")
    n = sum(row["inputs"] for row in records)
    print(
        json.dumps(
            dict(
                layouts=len(records),
                checks=6 * n,
                mutant_checks=n,
                mutant_differences=sum(r["different"] for r in records),
                admission=ADMISSION,
            ),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    review(args.path, run=args.collect)
