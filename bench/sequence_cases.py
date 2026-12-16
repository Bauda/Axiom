"""Independent examples and references for study 063. No comparison implementation here."""

import argparse
import csv
import itertools
import operator
import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from axiom.batch import EFFECTS, resolve
from axiom.batch_runtime import encode, execute
from axiom.batch_verify import verify_batch
from axiom.core import digest


def m(expr):
    return {"map": "@" + expr}


def w(expr):
    return {"where": "@" + expr}


def t(n):
    return {"take": n}


def acc(expr, start=0, bound=None, *, reduce=False):
    return {
        "reduce" if reduce else "scan": "@" + expr,
        "initial": start,
        "invariant": "@true" if bound is None else f"@le acc {bound}",
    }


def end(*args):
    return acc(*args, reduce=True)


U = {"unique": True}
SWAP = "if eq {a} 0 1 if eq {a} 1 0 {a}"
X = "bxor x acc"
PEAK = "max x acc"


def swap(n):
    return 1 - n if n in (0, 1) else n


def swap_text(value):
    return SWAP.format(a=value)


def build(stages, sample=(2, 3, 7, 0, 254, 1)):
    return resolve(
        dict(
            batch=1,
            name="check",
            input="u8",
            output="u32le",
            limit=1 << 20,
            ensures="@true",
            effects=list(EFFECTS),
            sample=list(sample),
            stage=[dict(name=f"step{i}", **s) for i, s in enumerate(stages)],
        )
    )


def runs(xs):
    return [k for k, _ in itertools.groupby(xs)]


def fold(xs, op=operator.xor, initial=0):
    return list(itertools.accumulate(xs, op, initial=initial))[1:]


@dataclass(frozen=True)
class Case:
    family: str
    name: str
    old: list
    equal: list
    fault: list
    trigger: tuple
    reference: Callable

    def programs(self):
        return tuple(build(p) for p in (self.old, self.equal, self.fault))


def cases():
    family = "point"
    yield Case(
        family,
        "shift_cut",
        [m("add x 5"), w("lt x 20")],
        [w("lt x 15"), m("add x 5")],
        [w("le x 15"), m("add x 5")],
        (15,),
        lambda xs: [x + 5 for x in xs if x < 15],
    )
    evens = w("eq mod x 2 0")
    yield Case(
        family,
        "fold_scale",
        [evens, m("div x 2"), m("add x 3")],
        [evens, m("div add x 6 2")],
        [evens, m("div add x 8 2")],
        (2,),
        lambda xs: [x // 2 + 3 for x in xs if x % 2 == 0],
    )
    yield Case(
        family,
        "window",
        [w("le x 240"), m("mul x 2"), w("gt x 10")],
        [w("and gt x 5 le x 240"), m("add x x")],
        [w("and ge x 5 le x 240"), m("add x x")],
        (5,),
        lambda xs: [2 * x for x in xs if 5 < x <= 240],
    )
    inv = m("sub 255 x")
    yield Case(
        family,
        "reverse_cut",
        [inv, w("ne x 0")],
        [w("ne x 255"), inv],
        [w("ne x 254"), inv],
        (255,),
        lambda xs: [255 - x for x in xs if x != 255],
    )

    family = "bounds"
    shift = m("add x 5")
    yield Case(
        family,
        "short_map",
        [t(2), shift],
        [shift, t(2)],
        [shift, t(3)],
        (0, 0, 0),
        lambda xs: [x + 5 for x in xs[:2]],
    )
    yield Case(
        family, "two_windows", [t(5), t(3)], [t(3)], [t(4)], (1, 2, 3, 4), lambda xs: list(xs[:3])
    )
    yield Case(
        family,
        "swapped_caps",
        [t(6), t(2)],
        [t(2), t(7)],
        [t(3), t(7)],
        (1, 1, 1),
        lambda xs: list(xs[:2]),
    )
    yield Case(
        family,
        "valid_prefix",
        [w("lt x 50"), t(2), inv],
        [inv, w("gt x 205"), t(2)],
        [inv, t(2), w("gt x 205")],
        (1, 100, 2),
        lambda xs: [255 - x for x in xs if x < 50][:2],
    )

    family = "duplicates"
    affine = m("add mul x 3 1")
    perm = m(swap_text("x"))
    mask = m("bxor x 37")
    yield Case(
        family,
        "rescale",
        [U, affine],
        [affine, U],
        [affine],
        (11, 11),
        lambda xs: [3 * x + 1 for x in runs(xs)],
    )
    yield Case(
        family,
        "transpose",
        [U, perm],
        [perm, U],
        [U, m("if eq x 1 0 x")],
        (0,),
        lambda xs: list(map(swap, runs(xs))),
    )
    yield Case(
        family,
        "scramble",
        [U, mask],
        [mask, U],
        [mask, U, w("ne x 38")],
        (3,),
        lambda xs: [x ^ 37 for x in runs(xs)],
    )
    yield Case(
        family,
        "renumber_twice",
        [U, perm, U],
        [perm, U],
        [perm],
        (1, 1),
        lambda xs: list(map(swap, runs(xs))),
    )

    family = "accumulator"
    flip = acc("bxor x acc", 29)
    unflip = m("bxor x 29")
    change = acc(swap_text("max x " + swap_text("acc")), 1)
    yield Case(
        family,
        "xor_bias",
        [acc(X)],
        [flip, unflip],
        [acc(X, 30), unflip],
        (1,),
        lambda xs: fold(xs),
    )
    yield Case(
        family,
        "high_water",
        [acc(PEAK)],
        [inv, acc("min x acc", 255, 255), inv],
        [inv, acc("min x acc", 254, 255), inv],
        (0,),
        lambda xs: fold(xs, max),
    )
    yield Case(
        family,
        "nonlinear",
        [acc(PEAK)],
        [change, perm],
        [acc(PEAK, 1), perm],
        (1,),
        lambda xs: fold(xs, max),
    )
    yield Case(
        family,
        "saturate",
        [acc("min 100 add acc x", 0, 100)],
        [acc("sub acc min acc x", 100, 100), m("sub 100 x")],
        [acc("sub acc min acc x", 99, 99), m("sub 99 x")],
        (100,),
        lambda xs: fold(xs, lambda a, x: min(100, a + x)),
    )

    family = "composition"
    yield Case(
        family,
        "hidden_zero",
        [acc(PEAK), w("ne x 0")],
        [change, w("ne x 1"), perm],
        [change, w("ne x 0"), perm],
        (1,),
        lambda xs: [x for x in fold(xs, max) if x],
    )
    yield Case(
        family,
        "masked_scan",
        [acc(X), w("ne x 0")],
        [flip, w("ne x 29"), unflip],
        [flip, w("ne x 28"), unflip],
        (0,),
        lambda xs: [x for x in fold(xs) if x],
    )
    yield Case(
        family,
        "record_highs",
        [acc(PEAK), U],
        [change, perm, U],
        [change, perm],
        (2, 1),
        lambda xs: runs(fold(xs, max)),
    )
    yield Case(
        family,
        "nested_scan",
        [acc(PEAK), acc(X)],
        [change, perm, flip, unflip],
        [change, perm, flip, unflip, U],
        (0, 0),
        lambda xs: fold(fold(xs, max)),
    )

    family = "terminal"
    yield Case(
        family,
        "max_total",
        [end(PEAK)],
        [inv, end("max acc sub 255 x")],
        [inv, end("max acc sub 255 x", 1)],
        (),
        lambda xs: [max(xs, default=0)],
    )
    yield Case(
        family,
        "skip_identity",
        [end(X)],
        [w("ne x 0"), end(X)],
        [w("gt x 1"), end(X)],
        (1,),
        lambda xs: [fold(xs)[-1] if xs else 0],
    )
    yield Case(
        family,
        "all_peaks",
        [acc(PEAK), end(PEAK)],
        [end(PEAK)],
        [end("x")],
        (2, 1),
        lambda xs: [max(xs, default=0)],
    )
    yield Case(
        family,
        "peak_checksum",
        [acc(PEAK), end(X)],
        [change, perm, end(X)],
        [change, perm, U, end(X)],
        (2, 1),
        lambda xs: [fold(fold(xs, max))[-1] if xs else 0],
    )


def probes():
    rng = random.Random(631133)
    yield ()
    for i in range(256):
        yield (i,)
    for k in (2, 3, 4):
        yield from itertools.product((0, 1, 2, 255), repeat=k)
    for k in (9, 63, 512, 1024):
        yield tuple(rng.randrange(256) for _ in range(k))


def admission(case):
    a, b, c = case.programs()
    for obj in (a, b, c):
        proof = verify_batch(obj)
        if proof["status"] != "proved":
            raise ValueError((case.name, proof.get("status"), proof.get("at"), proof.get("code")))
    if len({a.identity, b.identity, c.identity}) != 3:
        raise ValueError("duplicate programs")
    tests = 0
    for xs in itertools.chain(probes(), [case.trigger]):
        expected = encode(a.output, case.reference(xs))
        if execute(a, bytes(xs)) != expected or execute(b, bytes(xs)) != expected:
            raise ValueError((case.name, "reference mismatch"))
        tests += 1
    if execute(c, bytes(case.trigger)) == expected:
        raise ValueError((case.name, "mutant not detected"))
    return dict(
        case=case.name,
        family=case.family,
        old=a.identity,
        equal=b.identity,
        fault=c.identity,
        words=len(case.trigger),
        checks=tests,
        expected=digest("batch-063", list(expected)),
    )


def write(path, rows):
    with path.open("x", encoding="ascii", newline="") as out:
        w = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    rows = [admission(c) for c in cases()]
    if len(rows) != 24 or len({r["case"] for r in rows}) != 24:
        raise ValueError("wrong challenge size")
    if args.check:
        with args.output.open(encoding="ascii", newline="") as stream:
            saved = list(csv.DictReader(stream))
        if saved != [{k: str(v) for k, v in r.items()} for r in rows]:
            raise ValueError("admissions differ")
    else:
        write(args.output, rows)
    print("admitted", len(rows), "independent sequences", sum(r["checks"] for r in rows))


if __name__ == "__main__":
    main()
