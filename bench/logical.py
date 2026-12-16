"""Cross-system native comparison for exact widened entry predicates."""

import argparse
import csv
import itertools
import random
import tempfile
from collections import Counter
from pathlib import Path

from axiom.core import Fault, digest
from axiom.demo import batch
from axiom.evaluate import run
from axiom.native import build
from axiom.parse import parse
from axiom.widen import logical_width

from .differential import MODES

SEED = 500521
HALF = 2**63
LIMBS = "add int bottom mul 18446744073709551616 add int middle mul 18446744073709551616 int top"
PAIR = "add int bottom mul 9223372036854775808 int top"
SOURCES = (
    ("int x", lambda x, y: x),
    ("sub int x int y", lambda x, y: x - y),
    ("add int x int y", lambda x, y: x + y),
    ("mul int x 131071", lambda x, y: x * 131071),
    ("min int x int y", min),
    ("max int x int y", max),
    ("mul int x int x", lambda x, y: x * x),
    ("mul mul int x int x int x", lambda x, y: x**3),
)
DIVISORS = (
    ("int y", lambda y: y),
    ("sub 1 int y", lambda y: 1 - y),
    ("mul int y int y", lambda y: y * y),
    ("mul mul int y int y int y", lambda y: y**3),
)


def split(value, wide):
    if not wide:
        a, b = divmod(value, HALF)
        assert -HALF <= a < HALF
        return b, a
    upper, b = divmod(value + HALF, 2 * HALF)
    top, m = divmod(upper + HALF, 2 * HALF)
    assert -HALF <= top < HALF
    return b - HALF, m - HALF, top


def cases():
    limits = (
        -HALF,
        -HALF + 1,
        -(2**32),
        -129,
        -7,
        -3,
        -2,
        -1,
        0,
        1,
        2,
        3,
        7,
        128,
        2**32,
        HALF - 2,
        HALF - 1,
    )
    rng = random.Random(SEED)
    values = list(itertools.product(limits, repeat=2))
    values.extend((rng.randrange(-HALF, HALF), rng.randrange(-HALF, HALF)) for _ in range(512))
    for op, i, j in itertools.product(("div", "mod"), range(len(SOURCES)), range(len(DIVISORS))):
        numerator, number = SOURCES[i]
        denominator, divisor = DIVISORS[j]
        wide = i >= 6 or j >= 2
        fields = "bottom:i64 middle:i64 top:i64" if wide else "bottom:i64 top:i64"
        equality = f"eq {op} {numerator} {denominator} {LIMBS if wide else PAIR}"
        d = parse(
            f"def f x:i64 y:i64 {fields} -> i64 effects pure "
            f"pre and ne {denominator} 0 {equality} body x"
        )
        table = []
        for x, y in values:
            a, b = number(x, y), divisor(y)
            if not b:
                table.append(((x, y, *split(0, wide)), "!3"))
                continue
            result = a // b if op == "div" else a % b
            bottom, *other = split(result, wide)
            table.append(((x, y, bottom, *other), str(x)))
            # Change a single bit of a different limb for each negative control.
            parts = [bottom, *other]
            parts[rng.randrange(len(parts))] ^= 1 << rng.randrange(63)
            table.append(((x, y, *parts), "!3"))
        yield f"{op}_{i}_{j}", d, table

    d = parse(
        "def f x:u8 y:u8 -> u8 effects pure pre and ne y 128 "
        "or eq div sub int x 128 sub int y 128 -1 lt mod sub int x 128 sub int y 128 -1 body y"
    )
    table = []
    for x, y in itertools.product(range(256), repeat=2):
        a, b = x - 128, y - 128
        ok = b and (a // b == -1 or a % b < -1)
        table.append(((x, y), str(y) if ok else "!3"))
    table.extend([(v, "!2") for v in [(-1, 5), (256, 0), (0, 256), (1, -1)]])
    yield "bytes", d, table


def validate(name, d, table):
    for xs, want in table:
        try:
            actual = str(run(d, xs))
        except Fault as e:
            actual = {"input": "!2", "precondition": "!3"}[e.code]
        if actual != want:
            raise RuntimeError(("interpreter", name, xs, want, actual))


def check(name, d, table):
    validate(name, d, table)
    xs, wanted = zip(*table, strict=True)
    with tempfile.TemporaryDirectory() as work:
        for i, (opt, policy) in enumerate(MODES):
            path = Path(work) / f"check{i}.exe"
            build(d, path, opt, policy=policy)
            for x, want, actual in zip(xs, wanted, batch(path, xs), strict=True):
                if want != actual:
                    raise RuntimeError((name, opt, policy, x, want, actual))


def row(name, d, table):
    counts = Counter(y for _, y in table)
    return dict(
        case=name,
        definition=d.identity,
        width=str(logical_width(d.pre)),
        rows=str(len(table)),
        invalid=str(counts["!2"]),
        rejected=str(counts["!3"]),
        accepted=str(len(table) - counts["!2"] - counts["!3"]),
        modes="guarded0 guarded3 simplify3",
        table=digest("050-reference", table),
    )


def collect(path):
    with path.open("x", encoding="ascii", newline="") as stream:
        writer = None
        for n, (name, d, table) in enumerate(cases(), 1):
            check(name, d, table)
            r = row(name, d, table)
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=r, lineterminator="\n")
                writer.writeheader()
            writer.writerow(r)
            stream.flush()
            if n % 8 == 0:
                print(n, flush=True)


def report(paths):
    rows = [row(*case) for case in cases()]
    for path in paths:
        with path.open(encoding="ascii", newline="") as stream:
            if list(csv.DictReader(stream)) != rows:
                raise ValueError("execution record mismatch")
    print(len(rows), Counter(r["width"] for r in rows))
    for key in ("rows", "accepted", "rejected", "invalid"):
        total = sum(int(r[key]) for r in rows)
        print(key, total, "per build,", total * len(MODES), "per host")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("op", choices=("collect", "report"))
    cli.add_argument("paths", type=Path, nargs="+")
    args = cli.parse_args()
    if args.op == "collect":
        if len(args.paths) != 1:
            cli.error("supply one output file")
        collect(args.paths[0])
    report(args.paths)
