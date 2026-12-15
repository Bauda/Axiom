"""Public contract-track development fixtures. The synthesis library never imports these."""

import argparse
import csv
import itertools
import random
import statistics
import tempfile
from collections import Counter
from pathlib import Path

from axiom.core import BOUNDS
from axiom.evaluate import run
from axiom.native import build
from axiom.parse import parse
from axiom.synthesis import solve

from .judge import encode
from .sandbox import execute

# ID, signature, postcondition, base body (if any), external oracle or required refusal.
EQUATIONS = [
    ("page", "n:u32 -> u32", "eq int result div add int n 63 64", None, lambda n: (n + 63) // 64),
    (
        "limited",
        "x:u8 k:u8 -> u8",
        "eq int result min 255 mul int x int k",
        None,
        lambda x, k: min(255, x * k),
    ),
    (
        "discounted",
        "n:u32 -> u32",
        "eq int result div mul int n 77 100",
        None,
        lambda n: n * 77 // 100,
    ),
    (
        "radius",
        "a:u32 b:u32 -> u32",
        "eq int result max sub int a int b sub int b int a",
        None,
        lambda a, b: abs(a - b),
    ),
    ("weekly", "n:i64 -> i64", "eq int result mod int n 7", None, lambda n: n % 7),
    ("bucket", "n:i64 -> i64", "eq int result div int n 99", None, lambda n: n // 99),
    ("earliest", "a:u32 b:u32 c:u32 -> u32", "eq result min a min b c", None, lambda *x: min(x)),
    (
        "enabled",
        "x:bool y:bool z:bool -> bool",
        "eq result and x or y z",
        None,
        lambda x, y, z: x and (y or z),
    ),
]
RELATIONS = [
    (
        "debit",
        "x:u32 y:u32 -> u32",
        "if le x y eq result 0 eq result sub x y",
        None,
        lambda x, y: max(0, x - y),
    ),
    (
        "fallback",
        "x:u32 k:u32 -> u32",
        "and or ne k 0 eq result 2 or eq k 0 eq result div x k",
        None,
        lambda x, k: x // k if k else 2,
    ),
    ("balance", "x:u8 -> u8", "eq add int result int x 255", None, lambda x: 255 - x),
    ("offset", "x:u32 -> u32", "eq sub int result 13 sub int x 13", None, lambda x: x),
    (
        "bins",
        "n:u32 -> u32",
        "and le mul int result 37 int n lt int n mul add int result 1 37",
        None,
        lambda n: n // 37,
    ),
    ("empty", "x:u8 -> u8", "lt result 1", None, lambda x: 0),
    ("parity", "a:bool b:bool -> bool", "ne result eq a b", None, lambda a, b: a != b),
    (
        "allow",
        "active:bool count:u32 -> bool",
        "and or not result active and or not result le count 23 or not and active le count 23 result",
        None,
        lambda a, n: a and n <= 23,
    ),
]
CHANGES = [
    (
        "lock",
        "locked:bool n:u32 -> u32",
        "or not locked eq result 0",
        "min n 77",
        lambda flag, n: 0 if flag else min(n, 77),
    ),
    (
        "selection",
        "paid:bool all_areas:bool count:u32 -> bool",
        "or not all_areas eq result paid",
        "and not all_areas le count 10",
        lambda p, a, n: p if a else n <= 10,
    ),
    (
        "priority",
        "staff:bool n:u8 -> u8",
        "if staff eq int result min 255 add int n 20 true",
        "div n 2",
        lambda s, n: min(n + 20, 255) if s else n // 2,
    ),
    (
        "voucher",
        "x:u32 -> u32",
        "and or lt x 50 eq result 0 or gt x 2 eq result 1",
        "mod x 19",
        lambda x: 1 if x <= 2 else (0 if x >= 50 else x % 19),
    ),
    (
        "seal",
        "state:u8 -> u8",
        "or ne state 255 eq result 255",
        "mod state 10",
        lambda x: x if x == 255 else x % 10,
    ),
    (
        "zone",
        "x:i64 -> i64",
        "or ge x 0 eq int result div int x 11",
        "max 0 x",
        lambda x: x if x >= 0 else x // 11,
    ),
    (
        "waive",
        "trial:bool days:u32 -> bool",
        "or not trial result",
        "le days 31",
        lambda t, d: t or d <= 31,
    ),
    ("unchanged", "x:u8 -> u8", "le result 100", "mod x 47", lambda x: x % 47),
]
REFUSALS = [
    ("empty_spec", "x:u32 -> u8", "true", None, "ambiguous"),
    ("weak", "x:u8 -> u8", "le result 9", "x", "ambiguous"),
    ("missing_branch", "flag:bool -> bool", "or flag result", None, "ambiguous"),
    ("conflict", "x:u32 -> u8", "and eq result 0 eq result 1", None, "impossible_at"),
    ("too_large", "x:u8 -> u8", "eq int result add int x 1", None, "impossible_at"),
    ("undefined", "x:bool -> u8", "eq div result 0 0", None, "impossible_at"),
]
GROUPS = {"equation": EQUATIONS, "relation": RELATIONS, "change": CHANGES, "refusal": REFUSALS}
STRATEGIES = ("narrow", "direct", "rules", "full", "no_base")


def definition(row):
    name, sig, post, body, _ = row
    prefix = f"def {name} {sig} effects pure "
    d = parse(prefix + "post " + post + " body ?")
    return d, parse(prefix + "body " + body) if body else None


def inputs(d):
    def edges(t):
        if t == "bool":
            return [False, True]
        lo, hi = BOUNDS[t]
        if t == "u8" and len(d.params) == 1:
            return range(256)
        return sorted(
            {
                v
                for v in (
                    lo,
                    lo + 1,
                    -99,
                    -7,
                    -1,
                    0,
                    1,
                    2,
                    3,
                    7,
                    9,
                    10,
                    11,
                    18,
                    19,
                    23,
                    24,
                    31,
                    32,
                    36,
                    37,
                    38,
                    49,
                    50,
                    51,
                    63,
                    64,
                    65,
                    99,
                    100,
                    hi // 2,
                    hi - 1,
                    hi,
                )
                if lo <= v <= hi
            }
        )

    rng = random.Random(31035)
    yield from itertools.product(*[edges(t) for t in d.types])
    for _ in range(512):
        yield tuple(
            bool(rng.getrandbits(1)) if t == "bool" else rng.randint(*BOUNDS[t]) for t in d.types
        )


def validate(d, oracle):
    """Compare every proved implementation to an independent oracle in two execution paths."""
    values = list(inputs(d))
    expected = [oracle(*xs) for xs in values]
    for x, y in zip(values, expected, strict=True):
        got = run(d, x)
        if type(got) is not type(y) or got != y:
            raise RuntimeError(("interpreter", d.name, x, y, got))
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        build(d, path)
        p = execute(path, "native", encode(values), argv=("--batch",))
        if p.status != "ok" or p.stdout.splitlines() != [str(y).lower().encode() for y in expected]:
            raise RuntimeError(("native", d.name, p.status))
    return len(values)


def measure(output):
    rows = []
    order = [
        (group, row, arm)
        for group, fixtures in GROUPS.items()
        for row in fixtures
        for arm in STRATEGIES
        if arm != "no_base" or group == "change"
    ]
    random.Random(505).shuffle(order)
    for group, row, arm in order:
        d, base = definition(row)
        answer = solve(
            d, None if arm == "no_base" else base, strategy="full" if arm == "no_base" else arm
        )
        code = answer.get("code", answer["status"])
        count = 0
        if group == "refusal":
            if code != row[-1] or "source" in answer:
                raise RuntimeError((row[0], arm, code))
        elif "source" in answer:
            if answer["status"] != "proved":
                raise RuntimeError("unapproved source")
            count = validate(parse(answer["source"]), row[-1])
        rows.append(
            dict(
                group=group,
                task=d.name,
                arm=arm,
                outcome=code,
                mode=answer.get("mode", ""),
                inputs=count,
                attempts=len(answer["tried"]),
                calls=answer["solver_calls"],
                solve_ms=answer["ms"],
                spec_tokens=len(d.post.text((*d.names, "result")).split()),
            )
        )
    with output.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(path):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    eligible = {
        (group, row[0], arm)
        for group, fixtures in GROUPS.items()
        for row in fixtures
        for arm in STRATEGIES
        if arm != "no_base" or group == "change"
    }
    if {(r["group"], r["task"], r["arm"]) for r in rows} != eligible or len(rows) != len(eligible):
        raise ValueError("incomplete or duplicated comparison")
    for arm in STRATEGIES:
        batch = [r for r in rows if r["arm"] == arm and r["group"] != "refusal"]
        times = sorted(float(r["solve_ms"]) for r in batch)
        print(
            arm,
            Counter(r["outcome"] for r in batch),
            "proved by family",
            Counter(r["group"] for r in batch if r["outcome"] == "proved"),
            "inputs",
            sum(int(r["inputs"]) for r in batch),
            "median",
            round(statistics.median(times), 2),
            "p95",
            times[int(0.95 * len(times))],
            "refusals",
            Counter(r["outcome"] for r in rows if r["arm"] == arm and r["group"] == "refusal"),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("run", "report"))
    p.add_argument("csv", type=Path)
    args = p.parse_args()
    if args.action == "run":
        measure(args.csv)
    report(args.csv)
