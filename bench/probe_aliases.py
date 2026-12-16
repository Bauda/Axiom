"""An interval with holes. Test neighboring literal settings without fitting anything."""

import argparse
import csv
import itertools
from dataclasses import replace
from pathlib import Path

from axiom.core import digest
from axiom.modular import Engine
from axiom.module_relation import Relation
from axiom.modules import execute, resolve

from .assembly import check_native
from .default_cases import ENTRY, LAYOUTS, OTHER
from .probe_cases import CASES

CASE = next(c for c in CASES if c.name == "pairs")
BOUNDS = tuple(itertools.product(range(110, 114), range(117, 121)))


def interval(layout, left, right, *, native=False):
    """Check all valid slots independently, then compare the compiler's relational proof."""
    c = CASE
    before = resolve(c.document(layout))
    proposed = replace(c, expected=f"slot {left} extra {right}").reference(layout)
    # Match the shipped rendering too. The snapshot includes exact source text.
    body = proposed["bindings"][c.destination]
    body["signature"] = before.units[c.old_name].signature.source().rsplit("body ", 1)[0].strip()
    body["let"][0][0] = body["body"] = "adapted"
    after = resolve(proposed)
    if any(Engine().verify(graph)["status"] != "proved" for graph in (before, after)):
        raise ValueError("unverified module")
    inputs = list(itertools.product(range(0, 256, 2), (False, True)))
    expected = [flag and n // 8 == 14 for n, flag in inputs]
    observed = [flag and left <= n <= right for n, flag in inputs]
    errors = sum(x != y for x, y in zip(expected, observed, strict=True))
    ok = not errors
    if ok != (110 < left <= 112 and 118 <= right < 120):
        raise ValueError("mathematical criterion disagrees")
    relation = Relation(before, after, 12000, "callers")
    tests = {c.destination: observed, OTHER: observed, ENTRY: [not v for v in observed]}
    for name in after.order:
        previous = c.old_name if name == c.destination else name
        result = relation.run(previous, name)
        if ok or name not in tests:
            if result["status"] != "proved":
                raise ValueError("lost valid adapter or changed library")
        elif result.get("code") != "behavior_change" or not result.get("replayed"):
            raise ValueError("failed to reject a changed result")
    hashes = {}
    for name, answers in tests.items():
        table = list(zip(inputs, answers, strict=True))
        for xs, y in table:
            if execute(after, xs, name) is not y:
                raise ValueError("interpreter disagreement")
        stamp = digest("component-table", table)
        if native and check_native(resolve({**proposed, "entry": name}), table) != stamp:
            raise ValueError("native disagreement")
        hashes[name] = stamp
    return dict(
        layout=layout,
        left=left,
        right=right,
        proved=int(ok),
        mistakes=errors,
        inputs=len(inputs) * len(tests),
        snapshot=after.snapshot,
        outputs=digest("even-domain", hashes),
    )


def read(path):
    with path.open(encoding="ascii", newline="") as stream:
        return list(csv.DictReader(stream))


def recheck(path, *, collect):
    cases = [interval(layout, a, b, native=collect) for layout in LAYOUTS for a, b in BOUNDS]
    if collect:
        with path.open("x", encoding="ascii", newline="") as stream:
            out = csv.DictWriter(stream, fieldnames=cases[0], lineterminator="\n")
            out.writeheader()
            out.writerows(cases)
    if read(path) != [{k: str(v) for k, v in c.items()} for c in cases]:
        raise ValueError("changed table")
    good = [c for c in cases if c["proved"]]
    if (
        len(good) != 8
        or len({c["outputs"] for c in good}) != 1
        or len({c["snapshot"] for c in cases}) != len(cases)
    ):
        raise ValueError("interval census")
    print(
        len(good),
        "equivalent",
        len(cases) - len(good),
        "refuted",
        sum(r["inputs"] for r in cases),
        "outputs",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--collect", action="store_true")
    args = cli.parse_args()
    recheck(args.path, collect=args.collect)
