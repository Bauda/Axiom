"""Grade only after all previews are sealed. Emit counts, never programs or their results."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from axiom.core import digest
from axiom.evaluate import run
from axiom.parse import parse
from eval.ledger import get
from tools.candidate_cold import CANDIDATE

from .previews import LIMIT, METHODS, display


def public(path):
    with path.open(encoding="ascii", newline="") as stream:
        return {r["id"]: r for r in csv.DictReader(stream)}


def details(item, task, counts):
    lesson = CANDIDATE.case(task["task"])
    if item["before"] != lesson.source:
        raise ValueError("changed initial program")
    old, new = parse(item["before"]), parse(item["after"])
    data = {}
    flags = Counter()
    for xs in lesson.domain():
        want = lesson.oracle(*xs)
        before, after = run(old, xs), run(new, xs)
        if type(want) is not type(before) or type(want) is not type(after):
            raise ValueError("type difference")
        label = (
            ("preserved" if before == want else "corrected")
            if after == want
            else ("regressed" if before == want else "missed")
        )
        flags[label] += 1
        data[xs] = (before, after, label)
    errors = flags["regressed"] + flags["missed"]
    if (
        task["committed"] != "True"
        or task["native"] != ("wrong" if errors else "pass")
        or len(data) != int(task["inputs"])
        or any(
            flags[k] != int(counts[k]) for k in ("regressed", "missed", "corrected", "preserved")
        )
    ):
        raise ValueError("different full grade")
    return old, data


def count(row, old, data):
    samples = row["examples"]
    if len(samples) != min(LIMIT, len(data)) or len({tuple(xs) for xs, _, _ in samples}) != len(
        samples
    ):
        raise ValueError("wrong number of observations")
    if len(display(old.names, samples).encode()) != row["size"]:
        raise ValueError("display changed")
    result = {k: row[k] for k in ("id", "method", "observed", "size", "elapsed_ns")}
    outcomes = []
    for values, a, b in samples:
        x = tuple(values)
        expected, actual, label = data[x]
        if (
            type(a) is not type(expected)
            or type(b) is not type(actual)
            or a != expected
            or b != actual
            or any((type(v) is bool) != (ty == "bool") for v, ty in zip(x, old.types, strict=True))
        ):
            raise ValueError("incorrect preview")
        outcomes.append(label)
    for budget in (3, 6):
        result["shown" + str(budget)] = len(outcomes[:budget])
        for kind in ("regressed", "missed"):
            result[kind + str(budget)] = outcomes[:budget].count(kind)
    return result


def grade(records, decisions):
    rows = decisions["rows"]
    labels = public(Path("research/054-attempts.csv"))
    counts = public(Path("research/054-commits.csv"))
    if (
        decisions["inputs"] != digest("preview-input", records)
        or {r["id"] for r in records} != set(counts)
        or len(records) != 33
        or len(rows) != 33 * len(METHODS)
        or {(r["id"], r["method"]) for r in rows} != {(k, m) for k in counts for m in METHODS}
    ):
        raise ValueError("incomplete selections")
    output = []
    for rec in records:
        key = rec["id"]
        old, data = details(rec, labels[key], counts[key])
        selected = {r["method"]: r for r in rows if r["id"] == key}
        output.extend(count(selected[method], old, data) for method in METHODS)
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("selected", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    rows = grade(get(args.source, "previews"), get(args.selected, "preview-choices"))
    with args.out.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows))
