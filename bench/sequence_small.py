"""Independent finite-domain consistency check for the paired prefix proof."""

import argparse
import itertools
from collections import Counter
from dataclasses import replace
from pathlib import Path

from axiom.batch_relation import compare_batches, replay
from axiom.batch_runtime import execute

from .sequence_cases import U, acc, build, end, m, t, w, write


def collection(long):
    specs = [
        [],
        [t(1)],
        [t(2)],
        [t(3)],
        [U],
        [U, U],
        [w("gt x 0")],
        [U, w("gt x 0")],
        [w("gt x 0"), U],
        [acc("x")],
        [acc("max acc x")],
        [acc("max acc x"), U],
        [U, acc("max acc x"), U],
        [m("add x 10"), U],
        [U, m("add x 10")],
        [m("mod x 2"), U],
        [U, m("mod x 2")],
        [acc("bxor x acc")],
        [acc("bxor x acc", 16), m("bxor x 16")],
        [end("x")],
        [end("max acc x")],
        [U, end("max acc x")],
        [acc("max x acc"), end("x")],
        [end("max acc x", 1)],
    ]
    first = [m("mod x 4")] if long else []
    return [replace(build([*first, *rows], (1, 2)), limit=6 if long else 2) for rows in specs]


def truth(programs, alphabet, n):
    # Split partitions on actual bytes. Never use a digest as an equality oracle.
    partition = [0] * len(programs)
    words = 0
    for length in range(n + 1):
        for xs in itertools.product(range(alphabet), repeat=length):
            data = bytes(xs)
            labels = {}
            for i, program in enumerate(programs):
                key = partition[i], execute(program, data)
                partition[i] = labels.setdefault(key, len(labels))
            words += 1
    return partition, words


def check(long, methods=("together",), *, label=False):
    items = collection(long)
    n = items[0].limit
    # In the longer suite every first map computes x % 4 for each input.
    # Every mapped tuple is reached by its own byte representation.
    alphabet = 4 if long else 256
    classes, words = truth(items, alphabet, n)
    print("reference partition", alphabet, n, words, len(set(classes)), flush=True)
    for method in methods:
        yield from trial(items, alphabet, n, classes, words, method, label)


def trial(items, alphabet, n, classes, words, method, label):
    counts = Counter()
    for i, j in itertools.combinations(range(len(items)), 2):
        a, b = items[i], items[j]
        actual = classes[i] == classes[j]
        verdict = compare_batches(a, b, method=method)
        status = verdict["status"]
        if status == "refuted":
            witness = verdict["witness"]
            values = witness["records"]
            if len(values) > n or witness != replay(a, b, values):
                raise ValueError((i, j, "bad witness"))
        if (
            status not in ("proved", "refuted", "unknown")
            or (actual and status == "refuted")
            or (not actual and status == "proved")
        ):
            raise ValueError((i, j, actual, status))
        counts[actual, status] += 1
    for (same, status), count in sorted(counts.items()):
        yield dict(
            **({"method": method} if label else {}),
            alphabet=alphabet,
            limit=n,
            programs=len(items),
            sequences=words,
            classes=len(set(classes)),
            equal=int(same),
            status=status,
            pairs=count,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    result = [*check(False), *check(True)]
    write(args.output, result)
    print(result)
