"""Fresh boundary cases for the bounded and inductive comparison extension."""

import argparse
import csv
import itertools
from dataclasses import replace
from pathlib import Path

from axiom.batch_runtime import encode, execute
from axiom.batch_verify import verify_batch

from .sequence_cases import Case, U, acc, build, end, fold, m, runs, t, w, write


def challenges():
    for k in (1, 2, 3, 4):
        # The same syntactic edit is legal under one contract and wrong one record later.
        yield (
            k,
            Case(
                "cap",
                f"header_{k}",
                [t(k)],
                [t(k + 1)],
                [t(k - 1)] if k > 1 else [w("ne x 77")],
                (77,) * k,
                list,
            ),
        )
        yield (
            k + 1,
            Case(
                "cap",
                f"over_{k}",
                [t(k)],
                [t(k + 1), t(k)],
                [],
                (88,) * (k + 1),
                lambda xs, k=k: list(xs[:k]),
            ),
        )
    for k in (3, 17, 99, 196):
        yield (
            1000,
            Case(
                "adjacent",
                f"distinct_peak_{k}",
                [acc("max x acc", k), U],
                [U, acc("max x acc", k), U],
                [U, acc("max x acc", k)],
                (k, k - 1),
                lambda xs, k=k: runs(fold(xs, max, k)),
            ),
        )
        yield (
            1000,
            Case(
                "adjacent",
                f"peak_{k}",
                [end("max x acc", k)],
                [U, end("max x acc", k)],
                [U, end("x", k)],
                (k, k - 1),
                lambda xs, k=k: [max([k, *xs])],
            ),
        )
    for n in (2, 4, 8, 16):
        bias = n * 2
        first = m(f"mod x {n}")
        step = "bxor x acc"
        last = m(f"bxor x {bias}")
        yield (
            65536,
            Case(
                "word",
                f"nibble_{n}",
                [first, acc(step)],
                [first, acc(step, bias), last],
                [first, acc(step, bias + 1), last],
                (n,),
                lambda xs, n=n: fold([x % n for x in xs]),
            ),
        )
        yield (
            65536,
            Case(
                "word",
                f"mask_{n}",
                [first, acc(step), U],
                [first, acc(step, bias), last, U],
                [first, acc(step, bias), last],
                (2, 0),
                lambda xs, n=n: runs(fold([x % n for x in xs])),
            ),
        )


def triple(limit, c):
    sample = (1, 2)[:limit]
    return tuple(replace(build(items, sample), limit=limit) for items in (c.old, c.equal, c.fault))


def validate():
    for limit, case in challenges():
        a, b, c = triple(limit, case)
        if any(verify_batch(p)["status"] != "proved" for p in (a, b, c)):
            raise ValueError((case.name, "unsafe fixture"))
        if len(case.trigger) > limit:
            raise ValueError("outside declared bound")
        tests = 0
        for n in range(min(limit, 4) + 1):
            for xs in itertools.product((0, 1, 3, 200, 255), repeat=n):
                expected = encode(a.output, case.reference(xs))
                if any(execute(p, bytes(xs)) != expected for p in (a, b)):
                    raise ValueError((case.name, "incorrect reference"))
                tests += 1
        data = bytes(case.trigger)
        expected = encode(a.output, case.reference(case.trigger))
        if (
            execute(a, data) != expected
            or execute(b, data) != expected
            or execute(c, data) == expected
        ):
            raise ValueError((case.name, "incorrect trigger"))
        yield dict(
            case=case.name,
            family=case.family,
            limit=limit,
            old=a.identity,
            equal=b.identity,
            fault=c.identity,
            trigger=len(data),
            checks=tests + 1,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("table", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    rows = list(validate())
    if args.check:
        with args.table.open("r", encoding="ascii", newline="") as src:
            if list(csv.DictReader(src)) != [{k: str(v) for k, v in r.items()} for r in rows]:
                raise ValueError("different admissions")
    else:
        write(args.table, rows)
    print("admitted", len(rows), sum(r["checks"] for r in rows))
