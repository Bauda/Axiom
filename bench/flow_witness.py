"""Evaluate the rule feasibility shortcut against direct and bounded queries."""

import argparse
import csv
import hashlib
import itertools
import json
import math
import random
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.flow import parse_flow
from axiom.flow_cli import edit
from axiom.flow_runtime import Rejected, indices, transition
from axiom.flow_verify import verify_flow
from axiom.flow_witness import Witnesses
from axiom.verify import z
from eval.analysis import percentile

from .verify_apps import source

LIMIT = 1600
METHODS = ("direct", "bound", "lookup")
KINDS = {
    "ordinary": "",
    "high": "",
    "empty": "vacuous",
    "shift": "shift_range",
    "post": "postcondition",
}


class Direct(Witnesses):
    """The original existence check, with no tracking of mixed operands."""

    reuse = False

    def __init__(self, budget):
        super().__init__(budget)
        self.bridges = None


class Bound(Witnesses):
    """Simple restriction without eliminating integer/bit-vector conversions."""

    reuse = False

    def prepare(self, original):
        return (original, *(z.And(x >= 0, x < 4) for x in self.bridges.values()))


class Lookup(Witnesses):
    reuse = False


class DirectReuse(Direct):
    reuse = True


class BoundReuse(Bound):
    reuse = True


ARMS = {
    "direct": Direct,
    "direct+reuse": DirectReuse,
    "bound": Bound,
    "bound+reuse": BoundReuse,
    "lookup": Lookup,
    "lookup+reuse": Witnesses,
}
FOLLOWUP = ("direct", "direct+reuse", "bound+reuse", "lookup", "lookup+reuse")


def alerts():
    original = parse_flow(source("alerts"))
    yield original
    base = "(op == 2 and queued)"
    yield edit(original, "duplicate", "when", base + " and selected")
    for term in (
        "province != epoch",
        "province != mask",
        "province != phase",
        "topic != province",
    ):
        yield edit(original, "duplicate", "when", f"{base} and ({term} or selected)")
        yield edit(original, "duplicate", "when", f"{base} and (selected or {term})")
    for compound in (
        "(province != epoch or province != mask) or selected",
        "(selected or province != epoch) or province != mask",
    ):
        yield edit(original, "duplicate", "when", f"{base} and ({compound})")


def selector(seed, kind):
    if kind not in KINDS and kind != "rare":
        raise ValueError("case")
    rng = random.Random(seed)
    width = 8 if seed % 2 == 0 else 32
    # Keep one large independent field unrestricted by the experiment.
    first = rng.randrange(2**30, 2**32 - 1)
    salt = rng.randrange(1 << (width - 1))
    offset = width - 1 if kind == "high" else 0
    bit = 1 << offset
    yes = (salt & bit) ^ bit
    no = salt & bit
    bound = f"slot < {width}"
    if kind == "high":
        bound = f"slot == {width - 1}"
    if kind == "shift":
        bound = f"slot <= {width}"
    condition = "enabled and not enabled" if kind == "empty" else "enabled"
    post = "out_code == 0" if kind == "post" else "out_code <= 1"
    if kind == "rare":
        post = (
            f"slot != {width - 1} or packed != {1 << (width - 1)} "
            f"or serial != {first + 1} or out_code == 0"
        )
    flow = parse_flow(f"""flow = 1
name = "selector"
schema = 1
effects = ["read.stdin", "write.stdout"]
input = "slot:u{width} packed:u{width} serial:u32"
output = "code:u8"
sample = [{offset}, {no}, {first}]
requires = "({bound}) and serial >= {first}"
let = ["enabled:bool = (((packed ^ {salt}) >> slot) & 1) == 1"]
ensures = "{post}"

[[rule]]
name = "selected"
when = "{condition}"
emit = ["1"]

[[rule]]
name = "remaining"
when = "True"
emit = ["0"]
""")
    # Independent concrete controls at the boundary, also checking admission.
    controls = [
        ((offset, no, first), 0),
        (
            (offset, yes, first + 1),
            (0 if kind == "empty" else ("postcondition" if kind == "post" else 1)),
        ),
    ]
    if kind == "shift":
        controls.append(((width, 1, first), "shift_range"))
    elif kind == "rare":
        controls.append(((width - 1, 1 << (width - 1), first + 1), "postcondition"))
    for event, expected in controls:
        indices(flow, event)
        try:
            actual = transition(flow, event, ())[1][0]
        except Fault as e:
            actual = e.code
        except Rejected as e:
            if e.status != 17:
                raise
            actual = "postcondition"
        if actual != expected:
            raise ValueError((seed, kind, "wrong reference"))
    return flow


def corpus(reuse=False):
    apps = list(alerts())
    if len({f.identity for f in apps}) != 12:
        raise ValueError("distinct edits required")
    choices = {"ground": [0, 1, 3, 5, 7, 9], "relations": [0, 2, 4, 6, 8, 10]}
    with Path("research/039-services.csv").open(newline="", encoding="ascii") as f:
        for r in csv.DictReader(f):
            if r["name"] == "duplicate":
                ids = "".join(apps[i + 1].identity for i in choices[r["neighborhood"]])
                if hashlib.sha256(ids.encode()).hexdigest() != r["order"]:
                    raise ValueError("different alert proposals")
    for i, app in enumerate(apps):
        for repeat in range(5 if reuse else 6):
            yield ("alert", i, repeat, app, "")
    if reuse:
        for i in range(5):
            yield ("regression", 400717, i, selector(400717, "post"), "postcondition")
    kinds = {**KINDS, "rare": "postcondition"} if reuse else KINDS
    start = 410301 if reuse else 400710
    for seed in range(start, start + 12):
        for kind, error in kinds.items():
            yield (kind, seed, 0, selector(seed, kind), error)


def schedule(reuse=False):
    work = list(corpus(reuse))
    if reuse:
        rng = random.Random(410317)
        rng.shuffle(work)
        n = len(FOLLOWUP)
        for j, item in enumerate(work):
            if j % n == 0:
                order = list(FOLLOWUP)
                rng.shuffle(order)
            for k in range(n):
                yield (*item, order[(k + j) % n])
        return
    random.Random(400733).shuffle(work)
    orders = list(itertools.permutations(METHODS))
    for j, item in enumerate(work):
        for mode in orders[j % len(orders)]:
            yield (*item, mode)


def capture(path, reuse=False):
    if path.exists():
        raise FileExistsError(path)
    work = list(schedule(reuse))
    with path.open("x", encoding="ascii", newline="") as out:
        for j, (kind, tag, repeat, flow, error, mode) in enumerate(work):
            arm = ARMS[mode]
            with patch("axiom.flow_verify.Witnesses", arm):
                start = time.monotonic()
                result = verify_flow(flow, LIMIT)
                elapsed = (time.monotonic() - start) * 1000
            row = dict(
                kind=kind,
                source=tag,
                repeat=repeat,
                identity=flow.identity,
                method=mode,
                expected=error,
                status=result["status"],
                code=result.get("code", ""),
                replay=int(result.get("replayed", False)),
                calls=result["solver_calls"],
                ms=round(elapsed, 3),
                **result["witness_search"],
            )
            if not reuse and row.pop("refuted"):
                raise ValueError("unexpected reuse")
            if j == 0:
                writer = csv.DictWriter(out, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            out.flush()
            if (j + 1) % 12 == 0:
                print(j + 1, len(work), flush=True)


def validate(rows, reuse=False):
    for r, case in zip(rows, schedule(reuse), strict=True):
        kind, tag, repeat, f, error, m = case
        actual = (
            r["kind"],
            int(r["source"]),
            int(r["repeat"]),
            r["identity"],
            r["expected"],
            r["method"],
        )
        if actual != (kind, tag, repeat, f.identity, error, m):
            raise ValueError("different assignment")
        counts = tuple(int(r[k]) for k in ("probes", "confirmed", "fallbacks", "calls"))
        probes, hits, misses, calls = counts
        if not (
            0 < float(r["ms"]) < math.inf
            and min(counts) >= 0
            and probes == hits + misses
            and (not m.startswith("direct") or probes == 0)
            and calls >= probes
        ):
            raise ValueError("invalid accounting")
        if reuse and (
            int(r["refuted"]) not in (0, 1)
            or (
                int(r["refuted"])
                and (
                    not m.endswith("+reuse")
                    or r["status"] != "refuted"
                    or r["code"] != "postcondition"
                    or r["replay"] != "1"
                )
            )
        ):
            raise ValueError("invalid counterexample")
        if r["status"] == "unknown" and r["code"] in ("timeout", "solver_unknown"):
            if int(r["replay"]) != 0:
                raise ValueError("unknown replay")
            continue
        if (
            r["status"] != ("refuted" if error else "proved")
            or r["code"] != error
            or int(r["replay"]) != int(bool(error) and error != "vacuous")
        ):
            raise ValueError(("incorrect decision", actual, r["status"], r["code"]))


def charged(row):
    t = float(row["ms"])
    return max(t, LIMIT) if row["status"] == "unknown" else t


def summarize(rows):
    times = [charged(r) for r in rows]
    return dict(
        n=len(rows),
        completed=sum(r["status"] != "unknown" for r in rows),
        outcomes=Counter(r["code"] or "proved" for r in rows),
        seconds=round(sum(times) / 1000, 3),
        median=round(statistics.median(times), 2),
        p95=round(percentile(times, 0.95), 2),
        **{k: sum(int(r[k]) for r in rows) for k in ("calls", "probes", "confirmed", "fallbacks")},
        **({"refuted": sum(int(r["refuted"]) for r in rows)} if "refuted" in rows[0] else {}),
    )


def compare(rows, reuse=False):
    arms = FOLLOWUP if reuse else METHODS
    cells = defaultdict(Counter)
    for r in rows:
        cells[r["identity"]][r["method"]] += charged(r)
    rng = random.Random(410323 if reuse else 400739)
    units = [cells[k] for k in sorted(cells)]

    def ratios(sample):
        times = {m: sum(x[m] for x in sample) for m in arms}
        return [times[arms[-1]] / times[m] for m in arms[:-1]]

    point = ratios(units)
    draws = [ratios(rng.choices(units, k=len(units))) for _ in range(10000)]
    return {
        f"{arms[-1]}/{m}": [
            round(x, 4) for x in (point[i], percentile(col, 0.025), percentile(col, 0.975))
        ]
        for i, (m, col) in enumerate(zip(arms[:-1], zip(*draws, strict=True), strict=True))
    }


def report(rows, reuse=False):
    validate(rows, reuse)
    arms = FOLLOWUP if reuse else METHODS
    out = {}
    groups = ("alert", "generated", "regression") if reuse else ("alert", "generated")
    for group in groups:
        part = [
            r
            for r in rows
            if (r["kind"] if r["kind"] in ("alert", "regression") else "generated") == group
        ]
        out[group] = {m: summarize([r for r in part if r["method"] == m]) for m in arms}
        out[group].update(compare(part, reuse))
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    cli.add_argument("--collect", action="store_true")
    cli.add_argument(
        "--reuse", action="store_true", help="use correction 041 including rare errors"
    )
    args = cli.parse_args()
    if args.collect:
        capture(args.file, args.reuse)
    with args.file.open(encoding="ascii", newline="") as stream:
        print(json.dumps(report(list(csv.DictReader(stream)), args.reuse), indent=2))
