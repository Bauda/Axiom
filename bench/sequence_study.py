"""Frozen comparison matrix, replay audit and native challenge checks for 063."""

import argparse
import csv
import hashlib
import json
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from axiom import VERSION
from axiom.batch_native import build_batch
from axiom.batch_relation import METHODS, compare_batches, replay
from axiom.batch_runtime import execute
from eval.analysis import percentile

from .sequence_cases import cases, write

GATE = Path("research/063-admission.csv")
SEED = 631199
BUDGET = 5000


def read(path):
    with path.open(encoding="ascii", newline="") as stream:
        return list(csv.DictReader(stream))


def programs():
    result = {}
    for c, r in zip(cases(), read(GATE), strict=True):
        three = c.programs()
        if c.name != r["case"] or [p.identity for p in three] != [
            r[k] for k in ("old", "equal", "fault")
        ]:
            raise ValueError("unapproved program")
        result[c.name] = three
    if len(result) != 24:
        raise ValueError("unexpected challenge size")
    return result


def schedule():
    pairs = [(name, kind) for name in programs() for kind in ("equal", "fault")]
    random.Random(SEED).shuffle(pairs)
    for i, (name, kind) in enumerate(pairs):
        offset = i % len(METHODS)
        for method in METHODS[offset:] + METHODS[:offset]:
            yield name, kind, method


def measure():
    yield from timed(programs(), schedule())


def timed(index, jobs, *, details=False):
    # Only the two programs are supplied to compare_batches.
    for i, (name, kind, method) in enumerate(jobs, 1):
        a, b, c = index[name]
        right = b if kind == "equal" else c
        start = time.perf_counter_ns()
        outcome = compare_batches(a, right, BUDGET, method=method)
        elapsed = time.perf_counter_ns() - start
        witness = outcome.get("witness")
        yield dict(
            version=VERSION,
            solver=outcome["solver"],
            case=name,
            kind=kind,
            method=method,
            key=outcome["key"],
            status=outcome["status"],
            code=outcome.get("code", ""),
            cause=outcome.get("cause", ""),
            calls=outcome["solver_calls"],
            rounds=outcome["rounds"],
            kept=len(outcome["kept"]),
            rejected=outcome["rejected"],
            probes=len(outcome["continuations"]),
            witness="x" + witness["input_hex"] if witness else "",
            elapsed_ns=elapsed,
            **(
                dict(
                    basis=outcome.get("basis", ""),
                    through=outcome.get("through", ""),
                    retries=len(outcome.get("attempts", [])),
                    prior_rounds=sum(phase["rounds"] for phase in outcome.get("attempts", [])),
                )
                if details
                else {}
            ),
        )
        if i % 32 == 0:
            print("measured", i, flush=True)


def check(rows):
    audit(rows, programs(), schedule())


def audit(rows, index, jobs):
    if len({(r["version"], r["solver"]) for r in rows}) != 1:
        raise ValueError("mixed versions")
    for pos, (job, r) in enumerate(zip(jobs, rows, strict=True)):
        if (
            job != (r["case"], r["kind"], r["method"])
            or not r["solver"]
            or r["status"] not in ("proved", "unknown", "refuted")
            or int(r["elapsed_ns"]) <= 0
            or int(r["calls"]) < 1
            or (r["status"] == "unknown") != bool(r["code"])
        ):
            raise ValueError(("invalid cell", pos))
        a, b, c = index[r["case"]]
        is_equal = r["kind"] == "equal"
        right = b if is_equal else c
        from axiom.core import digest

        key = digest(
            "batch-compare-v1",
            [
                a.identity,
                a.sample,
                right.identity,
                right.sample,
                r["method"],
                BUDGET,
                r["version"],
                r["solver"],
            ],
        )
        if key != r["key"]:
            raise ValueError("wrong identity")
        if r["status"] == "proved" and not is_equal:
            raise ValueError(("false proof", job))
        refuted = r["status"] == "refuted"
        if refuted != bool(r["witness"]) or (refuted and is_equal):
            raise ValueError(("invalid refutation", job))
        if refuted:
            values = bytes.fromhex(r["witness"][1:])
            if (
                not r["witness"].startswith("x")
                or len(values) > min(a.limit, 4)
                or replay(a, right, list(values)) is None
            ):
                raise ValueError(("not a witness", job))


def summarize(rows):
    check(rows)
    out = {}
    passes = {}
    for method in METHODS:
        done = [r for r in rows if r["method"] == method]
        ms = [int(r["elapsed_ns"]) / 1e6 for r in done]
        passes[method] = {r["case"] for r in done if r["status"] == "proved"}
        out[method] = dict(
            proved=len(passes[method]),
            refuted=sum(r["status"] == "refuted" for r in done),
            unknown=[
                r["case"] + "/" + r["kind"] + "/" + r["code"]
                for r in done
                if r["status"] == "unknown"
            ],
            calls=sum(int(r["calls"]) for r in done),
            median_ms=round(statistics.median(ms), 4),
            p95_ms=round(percentile(ms, 0.95), 4),
            max_ms=round(max(ms), 4),
        )
    gains = sorted(passes["together"] - passes["state"])
    losses = sorted(passes["state"] - passes["together"])
    current = out["together"]
    gate = len(gains) >= 4 and not losses and current["refuted"] >= 22 and current["p95_ms"] < 2000
    return dict(preliminary_gate=gate, gains=gains, losses=losses, methods=out)


def native(rows):
    check(rows)
    yield from native_trials(rows, ((case, case.programs()) for case in cases()))


def native_trials(rows, entries):
    for case, three in entries:
        limit = three[0].limit
        words = {
            b"",
            bytes(case.trigger),
            bytes((1, 2, 0, 255, 1, 1, 2, 2))[:limit],
            (bytes(range(256)) * 4)[:limit],
        }
        for row in rows:
            if row["case"] == case.name and row["witness"]:
                words.add(bytes.fromhex(row["witness"][1:]))
        groups = []
        for role, program in zip(("old", "equal", "fault"), three, strict=True):
            corpus = {data: execute(program, data) for data in sorted(words)}
            groups.append(corpus)
            for policy in ("guarded", "proved"):
                with tempfile.TemporaryDirectory() as work:
                    target = Path(work) / ("stream.exe" if sys.platform == "win32" else "stream")
                    build_batch(program, target, policy=policy)
                    signature = hashlib.sha256()
                    for data, expected in corpus.items():
                        run = subprocess.run(
                            [target, "--stdio"], input=data, capture_output=True, timeout=10
                        )
                        if run.returncode != 0 or run.stdout != expected:
                            raise ValueError(("native divergence", case.name, role, policy))
                        for part in (data, run.stdout):
                            signature.update(len(part).to_bytes(4, "big") + part)
                    yield dict(
                        case=case.name,
                        role=role,
                        policy=policy,
                        identity=program.identity,
                        sequences=len(words),
                        bytes_in=sum(map(len, words)),
                        digest=signature.hexdigest(),
                    )
        if (
            groups[0] != groups[1]
            or groups[0][bytes(case.trigger)] == groups[2][bytes(case.trigger)]
        ):
            raise ValueError("invalid native challenge")
        print("checked", case.name, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("measure", "report", "native"))
    p.add_argument("table", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.command == "measure":
        write(args.table, list(measure()))
    data = read(args.table)
    if args.command == "native":
        if not args.out:
            p.error("native requires --out")
        write(args.out, list(native(data)))
    else:
        print(json.dumps(summarize(data), indent=2))


if __name__ == "__main__":
    main()
