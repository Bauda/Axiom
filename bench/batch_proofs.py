"""Paired controls for solver work on legal and intentionally invalid pipelines."""

import argparse
import csv
import json
import random
from collections import Counter
from contextlib import ExitStack
from itertools import pairwise
from pathlib import Path
from statistics import median
from unittest.mock import patch

from axiom.batch import maximum, parse_batch
from axiom.batch_runtime import encode, execute
from axiom.batch_verify import Proof, verify_batch
from axiom.core import Fault

from .batch_fuzz import generate

ARMS = ("plain", "example", "retain", "typed")
CASES = {"legal": "proved", "output": "postcondition", "rare": "zero_divisor"}
FIELDS = ["seed", "kind", "arm", "status", "code", "stage", "calls", "ms"]


def variants(seed):
    batch = generate(seed, 4096).program
    source = batch.source()
    output = parse_batch(source.replace('ensures = "@le x ', 'ensures = "@gt x '))
    trigger = 1 + (seed * 65537) % maximum(batch.input)
    fault = f'[[stage]]\nname = "rare"\nmap = "x if x != {trigger} else 1 // (x - {trigger})"\n'
    rare = parse_batch(source.replace("[[stage]]", fault + "[[stage]]", 1))
    sample = encode(batch.input, batch.sample)
    if execute(rare, sample) != execute(batch, sample):
        raise RuntimeError("invalid rare mutation")
    for p, data, code in (
        (output, sample, "postcondition"),
        (rare, encode(batch.input, [trigger]), "zero_divisor"),
    ):
        try:
            execute(p, data)
        except Fault as e:
            if e.code != code:
                raise
        else:
            raise RuntimeError("surviving mutation")
    return {"legal": batch, "output": output, "rare": rare}


def run(batch, arm, timeout):
    with ExitStack() as stack:
        if arm == "plain":
            stack.enter_context(patch.object(Proof, "witnesses", lambda self: {}))
        if arm in ("plain", "example"):
            stack.enter_context(patch.object(Proof, "retain", lambda self, fits: None))
        if arm != "typed":
            stack.enter_context(patch.object(Proof, "word_fact", lambda self, x, value: None))
        return verify_batch(batch, timeout)


def schedule(seed, count):
    gen = random.Random(232417)
    seeds = list(range(seed, seed + count))
    gen.shuffle(seeds)
    for i in seeds:
        kinds = list(CASES)
        gen.shuffle(kinds)
        for k in kinds:
            arms = list(ARMS)
            gen.shuffle(arms)
            for a in arms:
                yield i, k, a


def collect(path, seed, count, timeout):
    last = None
    with path.open("x", encoding="ascii", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for i, k, a in schedule(seed, count):
            if last != i:
                candidates = variants(i)
                last = i
            r = run(candidates[k], a, timeout)
            stage = r["obligations"][-1]["at"] if r["obligations"] else ""
            writer.writerow(
                [i, k, a, r["status"], r.get("code", ""), stage, r["solver_calls"], r["ms"]]
            )
            f.flush()
            if r["status"] == "unknown" and r["code"] == "timeout":
                continue
            if (k == "legal" and r["status"] == "proved") or (
                k != "legal"
                and r["status"] == "refuted"
                and r.get("replayed") is True
                and r["code"] == CASES[k]
            ):
                continue
            raise RuntimeError((i, k, a, r))


def summarize(path, seed, count):
    with path.open(encoding="ascii", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        if reader.fieldnames != FIELDS:
            raise ValueError("wrong schema")
    for row, (i, k, a) in zip(rows, schedule(seed, count), strict=True):
        if (row["seed"], row["kind"], row["arm"]) != (str(i), k, a):
            raise ValueError("schedule mismatch")
        if (row["status"], row["code"]) not in [
            ("unknown", "timeout"),
            (("proved", "") if k == "legal" else ("refuted", CASES[k])),
        ]:
            raise ValueError("unexpected proof status")
        if not (0 <= float(row["ms"]) < 1e6 and 0 <= int(row["calls"]) < 1e6):
            raise ValueError("invalid measurement")

    def metrics(subset):
        ms = sorted(float(r["ms"]) for r in subset)
        ok = [r["status"] != "unknown" for r in subset]
        return {
            "resolved": sum(ok),
            "count": len(ms),
            "median_ms": round(median(ms), 3),
            "p95_ms": ms[(95 * len(ms) - 1) // 100],
            "total_s": round(sum(ms) / 1000, 3),
            "calls": sum(int(r["calls"]) for r in subset),
            "timeouts": dict(Counter(r["kind"] for r in subset if r["status"] == "unknown")),
        }

    arms = {a: [r for r in rows if r["arm"] == a] for a in ARMS}
    result = {a: metrics(subset) for a, subset in arms.items()}
    for a, b in pairwise(ARMS):
        pairs = [
            (x["status"] == "unknown", y["status"] == "unknown")
            for x, y in zip(arms[a], arms[b], strict=True)
        ]
        result[b]["gains"] = pairs.count((True, False))
        result[b]["losses"] = pairs.count((False, True))
    # Each source and its two invalid siblings are one resampling unit.
    delta = Counter()
    for before, after in zip(arms["plain"], arms["typed"], strict=True):
        delta[before["seed"]] += int(before["status"] == "unknown") - int(
            after["status"] == "unknown"
        )
    rng = random.Random(232417)
    values = list(delta.values())
    denominator = count * len(CASES)
    boot = sorted(100 * sum(rng.choices(values, k=count)) / denominator for _ in range(10000))
    result["typed_minus_plain_pp"] = [100 * sum(values) / denominator, boot[249], boot[9749]]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--seed", type=int, default=281500)
    parser.add_argument("--programs", type=int, default=125)
    parser.add_argument("--timeout", type=int, default=500)
    args = parser.parse_args()
    if not 1 <= args.programs <= 4096 or not 1 <= args.timeout <= 60000:
        parser.error("invalid size or deadline")
    if args.collect:
        collect(args.csv, args.seed, args.programs, args.timeout)
    print(json.dumps(summarize(args.csv, args.seed, args.programs), indent=2))


if __name__ == "__main__":
    main()
