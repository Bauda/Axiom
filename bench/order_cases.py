"""Generate and freeze projects for testing reachability of safe stage orders."""

import argparse
import csv
import itertools
import random
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

from axiom.batch import EFFECTS, resolve
from axiom.batch_runtime import execute

from .sequence_cases import U, acc, m, t, w, write

SEED = 650311
ALPHABET = tuple(range(4))
ORIGINAL = tuple(range(5))
SAMPLE = bytes((0, 1, 2, 3, 3, 2, 1, 0))
PROGRAMS = Path("research/065-programs.csv")
FAMILIES = ("bijection", "merge", "selection", "history", "fold")


def tables():
    for values in itertools.product(ALPHABET, repeat=4):
        if len(set(values)) in (2, 3):
            yield "merge", values
        elif len(set(values)) == 4 and values != ALPHABET:
            yield "bijection", values


def code(values):
    return "".join(str(v) for v in values)


def operations():
    """A closed alphabet. Labels and expressions are part of the task generator."""
    result = {}
    for _, values in tables():
        a, b, c, d = values
        result["m" + code(values)] = m(f"if eq x 0 {a} if eq x 1 {b} if eq x 2 {c} {d}")
    for value in ALPHABET:
        result[f"f{value}"] = w(f"ne x {value}")
    for n in (1, 2, 3):
        result[f"t{n}"] = t(n)
    result["unique"] = U
    result.update(
        high=acc("max x acc", 0, 3),
        low=acc("min x acc", 3, 3),
        parity=acc("bxor x acc", 0, 3),
        total=acc("mod add x acc 4", 0, 3),
    )
    return result


LIBRARY = operations()


@dataclass(frozen=True)
class Project:
    family: str
    name: str
    operators: tuple[str, ...]
    source: object

    def reorder(self, order):
        if sorted(order) != list(ORIGINAL):
            raise ValueError("not a permutation")
        base, *stages = self.source.stages
        return replace(self.source, stages=(base, *(stages[i] for i in order)))


def build(family, name, operators):
    batch = resolve(
        dict(
            batch=1,
            name=name,
            input="u8",
            output="u16le",
            limit=65536,
            ensures="@true",
            effects=list(EFFECTS),
            sample=list(SAMPLE),
            stage=[
                dict(name="alphabet", **m("mod x 4")),
                *(dict(name=label, **LIBRARY[label]) for label in operators),
            ],
        )
    )
    return Project(family, name, tuple(operators), batch)


def generate():
    pools = {
        k: ["m" + code(values) for kind, values in tables() if kind == k]
        for k in ("merge", "bijection")
    }
    rng = random.Random(SEED)
    used = set()
    for family in FAMILIES:
        draws = 0
        kept = 0
        while kept < 24:
            draws += 1
            keys = rng.sample(pools["bijection"], 5 if family == "bijection" else 2)
            if family != "bijection":
                keys += rng.sample(pools["merge"], 3 if family == "merge" else 1)
            if family == "selection":
                keys += rng.sample(["f0", "f1", "f2", "f3"], 2)
            if family == "history":
                keys.extend([rng.choice(["f0", "f1", "f2", "f3"]), "unique"])
            if family == "fold":
                keys.extend(
                    [
                        rng.choice(["high", "low", "parity", "total"]),
                        rng.choice(["t1", "t2", "t3", "unique"]),
                    ]
                )
            rng.shuffle(keys)
            if tuple(keys) in used:
                continue
            project = build(family, f"{family}_{kept:02d}", keys)
            sample = execute(project.source, SAMPLE)
            if not sample:
                continue
            used.add(tuple(keys))
            kept += 1
            yield dict(
                family=family,
                case=project.name,
                draw=draws,
                stages=" ".join(keys),
                identity=project.source.identity,
                output="x" + sample.hex(),
            )


def projects(path=PROGRAMS):
    with path.open(encoding="ascii", newline="") as stream:
        actual = list(csv.DictReader(stream))
    for row, expected in zip(actual, generate(), strict=True):
        if row != {k: str(v) for k, v in expected.items()}:
            raise ValueError("project drift")
        yield build(row["family"], row["case"], row["stages"].split())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        write(args.output, list(generate()))
    items = list(projects(args.output))
    print(len(items), dict(Counter(p.family for p in items)))


if __name__ == "__main__":
    main()
