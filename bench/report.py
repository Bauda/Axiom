"""Ratios are per-pair before aggregation. Bootstrap matched rounds."""

import csv
import json
import math
import random
import statistics
import sys
from pathlib import Path

from eval.analysis import percentile

from .run import ARMS, NAMES, SEED


def ratios(path, replicates=5000):
    with path.open(newline="") as stream:
        samples = list(csv.DictReader(stream))
    keys = [(name, data) for name in NAMES for data in ("edge", "random")]
    order = sorted({int(r["sample"]) for r in samples})
    table = {(r["name"], r["data"], int(r["sample"]), r["arm"]): r for r in samples}
    if (
        not order
        or len(table) != len(samples)
        or len(samples) != len(order) * len(keys) * len(ARMS)
    ):
        raise ValueError("invalid or duplicate measurements")
    for name, data in keys:
        for i in order:
            rows = [table[name, data, i, arm] for arm in ARMS]
            if len({r["checksum"] for r in rows}) != 1 or len({r["calls"] for r in rows}) != 1:
                raise ValueError("different results or input sizes")
    out = {"samples": len(order)}
    for baseline in ARMS[1:]:
        report = {}
        for metric in ("kernel_ns", "process_ns", "rss_kib"):
            rng = random.Random(SEED)
            logs = {}
            for name, data in keys:

                def obs(i, arm, n=name, d=data, m=metric):
                    return float(table[n, d, i, arm][m])

                key = f"{name}-{data}"
                logs[key] = [math.log(obs(i, "axiom") / obs(i, baseline)) for i in order]
            # Report geometric means for each workload. All resampling uses paired rounds.
            logs["geomean"] = [statistics.mean(row) for row in zip(*logs.values(), strict=True)]
            statistics_by_key = {}
            # Use the same round resamples for every workload.
            weights = [rng.choices(range(len(order)), k=len(order)) for _ in range(replicates)]
            for key, values in logs.items():
                boots = [math.exp(sum(values[i] for i in w) / len(order)) for w in weights]
                statistics_by_key[key] = [
                    round(v, 5)
                    for v in (
                        math.exp(statistics.mean(values)),
                        percentile(boots, 0.025),
                        percentile(boots, 0.975),
                        math.exp(statistics.median(values)),
                        math.exp(percentile(values, 0.95)),
                    )
                ]
            report[metric] = statistics_by_key
        out[baseline] = report
    return out


if __name__ == "__main__":
    print(json.dumps(ratios(Path(sys.argv[1])), indent=2))
