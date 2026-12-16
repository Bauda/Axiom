"""Protocol 064. Check bounded and inductive stream comparisons on both suites."""

import argparse
import json
import random
import statistics
from pathlib import Path

from axiom.batch_relation import EXTENSIONS, MAX_WORDS
from eval.analysis import percentile

from . import sequence_small as small
from . import sequence_study as first
from .sequence_cases import cases, write
from .sequence_more import challenges, triple

GATE = Path("research/064-admission.csv")
ARMS = ("together", *EXTENSIONS)
SEED = 641199


def entries():
    previous = first.programs()
    for case in cases():
        yield case, previous[case.name]
    for (limit, case), r in zip(challenges(), first.read(GATE), strict=True):
        three = triple(limit, case)
        if (case.name, case.family, str(limit)) != (r["case"], r["family"], r["limit"]) or [
            p.identity for p in three
        ] != [r[k] for k in ("old", "equal", "fault")]:
            raise ValueError("unapproved program")
        yield case, three


def programs():
    result = {case.name: trio for case, trio in entries()}
    if len(result) != 48:
        raise ValueError("unexpected challenge size")
    return result


def schedule():
    pairs = [(name, kind) for name in programs() for kind in ("equal", "fault")]
    random.Random(SEED).shuffle(pairs)
    for i, (name, kind) in enumerate(pairs):
        offset = i % len(ARMS)
        for method in ARMS[offset:] + ARMS[:offset]:
            yield name, kind, method


def check(rows):
    index = programs()
    first.audit(rows, index, schedule())
    for r in rows:
        limit = index[r["case"]][0].limit
        bounded = r["method"] in EXTENSIONS and limit <= MAX_WORDS
        if r["status"] == "proved":
            if bounded:
                if (
                    r["basis"] != "all bounded prefix lengths"
                    or int(r["through"]) != limit
                    or int(r["rounds"]) != 0
                ):
                    raise ValueError("incomplete length coverage")
            elif (
                r["basis"] != "initial state and synchronized step"
                or int(r["rounds"]) < 1
                or r["through"]
            ):
                raise ValueError("missing induction")
        elif r["basis"] or r["through"]:
            raise ValueError("unexpected proof")
        if (
            int(r["retries"]) not in (0, 1)
            or (int(r["retries"]) and (bounded or r["method"] != "word"))
            or bool(int(r["retries"])) != bool(int(r["prior_rounds"]))
        ):
            raise ValueError("unexpected retry")


def summarize(rows):
    check(rows)
    previous = first.programs()
    results = {}
    for method in ARMS:
        part = [r for r in rows if r["method"] == method]
        result = {}
        for name, subset in (
            ("original", [r for r in part if r["case"] in previous]),
            ("added", [r for r in part if r["case"] not in previous]),
            ("all", part),
        ):
            ms = [int(r["elapsed_ns"]) / 1e6 for r in subset]
            result[name] = dict(
                proved=sum(r["status"] == "proved" for r in subset),
                refuted=sum(r["status"] == "refuted" for r in subset),
                unknown=sum(r["status"] == "unknown" for r in subset),
                median_ms=round(statistics.median(ms), 4),
                p95_ms=round(percentile(ms, 0.95), 4),
                max_ms=round(max(ms), 4),
                calls=sum(int(r["calls"]) for r in subset),
                retries=sum(int(r["retries"]) for r in subset),
            )
        results[method] = result
    arm = results["word"]
    gate = (
        arm["original"]["unknown"] == 0
        and arm["added"]["unknown"] <= 4
        and arm["all"]["p95_ms"] < 2000
    )
    return dict(challenge_gate=gate, methods=results)


def finite():
    result = []
    for long in (False, True):
        result.extend(small.check(long, ARMS, label=True))
    return result


def check_small(rows):
    # Every unequal input class has a concrete distinguishing tuple. Each
    # method must either replay one of its own or explicitly leave a gap.
    counts = {}
    for r in rows:
        cell = (r["method"], int(r["limit"]), int(r["equal"]), r["status"])
        method, n, equal, status = cell
        expected = {2: (256, 65793, 14), 6: (4, 5461, 17)}
        if (
            cell in counts
            or method not in ARMS
            or n not in expected
            or equal not in (0, 1)
            or status not in ("unknown", "proved" if equal else "refuted")
            or int(r["programs"]) != 24
            or int(r["pairs"]) < 1
            or tuple(int(r[k]) for k in ("alphabet", "sequences", "classes")) != expected[n]
        ):
            raise ValueError(("invalid finite cell", cell))
        counts[cell] = int(r["pairs"])
    for arm in ARMS:
        for n, same in ((2, 14), (6, 8)):
            for e in (0, 1):
                if sum(v for k, v in counts.items() if k[:3] == (arm, n, e)) != (
                    same if e else 276 - same
                ):
                    raise ValueError("missing pairs")
    return {a: sum(v for k, v in counts.items() if k[0] == a and k[3] == "unknown") for a in ARMS}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("measure", "report", "native", "small", "finite-report"))
    p.add_argument("table", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.command == "small":
        write(args.table, finite())
    if args.command in ("small", "finite-report"):
        print(check_small(first.read(args.table)))
        return
    if args.command == "measure":
        write(args.table, list(first.timed(programs(), schedule(), details=True)))
    data = first.read(args.table)
    if args.command == "native":
        if not args.out:
            p.error("native requires --out")
        check(data)
        write(args.out, list(first.native_trials(data, entries())))
    else:
        print(json.dumps(summarize(data), indent=2))


if __name__ == "__main__":
    main()
