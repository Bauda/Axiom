"""Compare exact and independent division range proofs under the same budgets."""

import argparse
import csv
import itertools
import json
import math
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from axiom import verify as engine
from axiom.core import Fault
from axiom.evaluate import run

from .division_cases import CASES, REGRESSIONS
from .products import Matrix, compare, load, schedule, summaries

MATRIX = Matrix(CASES, ("direct", "exact", "independent"), 490503)
OLD = Matrix(REGRESSIONS, MATRIX.methods, MATRIX.seed)


def exact(goal, ranges, given):
    _, a, b, active = goal.arithmetic
    return (
        *given,
        active,
        engine.z.Not(engine.z.And(engine.inside(a, ranges[0]), engine.inside(b, ranges[1]))),
    )


def overflow(d, xs):
    try:
        run(d, xs)
    except Fault as e:
        if e.at.startswith("body") and e.code == "overflow":
            return
        raise
    raise ValueError("missed overflow")


def attempt(case, method, timeout):
    d = case.definition()
    if case.failure:
        overflow(d, case.failure)
    with ExitStack() as stack:
        if method == "direct":
            stack.enter_context(patch.object(engine, "division_proof", lambda *a: False))
        elif method == "exact":
            stack.enter_context(patch.object(engine, "operand_violation", exact))
        elif method != "independent":
            raise ValueError("method")
        proof = engine.verify(d, timeout)
    if proof["status"] == "refuted":
        if not proof.get("replayed"):
            raise ValueError("unreplayed witness")
        overflow(d, tuple(proof["witness"][n] for n in d.names))
    return dict(
        case=case.name,
        group=case.group,
        method=method,
        definition=d.identity,
        expected=case.expected,
        ms=proof["ms"],
        calls=proof["solver_calls"],
        status=proof["status"],
        reason=proof.get("code", ""),
        witness=json.dumps(proof.get("witness"), sort_keys=True, separators=(",", ":")),
        ranges=sum(g.get("method") == "operand_ranges" for g in proof["obligations"]),
    )


def validate(matrix, rows):
    for (case, method), row in zip(schedule(matrix), rows, strict=True):
        d = case.definition()
        if (
            row["case"] != case.name
            or row["group"] != case.group
            or row["method"] != method
            or row["definition"] != d.identity
            or row["expected"] != case.expected
            or not 0 < float(row["ms"]) < math.inf
            or int(row["calls"]) < 1
            or not 0 <= int(row["ranges"]) <= int(method != "direct") * 3
        ):
            raise ValueError("altered row")
        if case.failure:
            overflow(d, case.failure)
        if row["status"] == "unknown":
            if row["reason"] not in ("timeout", "solver_unknown"):
                raise ValueError("unknown reason")
        elif row["status"] != case.expected:
            raise ValueError(("wrong decision", row))
        w = json.loads(row["witness"])
        if row["status"] == "refuted":
            if row["reason"] != "overflow" or set(w) != set(d.names):
                raise ValueError("invalid witness")
            overflow(d, tuple(w[n] for n in d.names))
        elif w is not None or (row["status"] == "proved" and row["reason"]):
            raise ValueError("invalid evidence")


def report(rows):
    n = len(OLD.cases) * len(OLD.methods)
    old, new = rows[:n], rows[n:]
    validate(OLD, old)
    validate(MATRIX, new)
    return dict(
        original=summaries(OLD, old),
        fresh=summaries(MATRIX, new),
        comparisons={
            a + "/" + b: compare(MATRIX, new, a, b)
            for b, a in itertools.combinations(MATRIX.methods, 2)
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("collect", "report"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.action == "collect":
        with args.path.open("x", encoding="ascii", newline="") as stream:
            writer = None
            for matrix, timeout in [(OLD, 3000), (MATRIX, 500)]:
                for c, m in schedule(matrix):
                    row = attempt(c, m, timeout)
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                    stream.flush()
    print(json.dumps(report(load(args.path)), indent=2))


if __name__ == "__main__":
    main()
