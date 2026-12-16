"""Audit 060 timing rows and apply the prospective decoder selection rule."""

import argparse
import csv
import json
import random
from pathlib import Path

from .decimal import EXPERIMENTS
from .decimal_run import ROUNDS, STUDY
from .report import compare_arms, summarize, table

TARGET = "alerts-local-4096-frame"


def decision(pairs):
    checks = {}
    for arm in EXPERIMENTS:
        against = pairs[arm + "/axiom"]
        matched = pairs[arm + "/matched"]
        tests = {
            "alerts": against["frame"]["alerts"][0] <= 0.95 and against["frame"]["alerts"][2] < 1.0,
            "target": matched["frame"][TARGET][0] <= 1.10,
            "no_slow_frame": all(
                v[0] <= 1.10 for name, v in against["frame"].items() if name.endswith("-frame")
            ),
        }
        for stage in STUDY.stages:
            tests[stage] = against[stage]["geomean"][0] <= (1.05 if stage == "rss" else 1.03)
            tests["matched_" + stage] = matched[stage]["geomean"][0] <= (
                1.15 if stage == "rss" else 1.10
            )
        checks[arm] = tests
    eligible = [arm for arm in EXPERIMENTS if all(checks[arm].values())]
    top = pairs["single/inline"]["frame"]["alerts"]
    if len(eligible) == 2 and top[0] <= 0.97 and top[2] < 1:
        eligible.reverse()
    return dict(checks=checks, candidate=eligible[0] if eligible else None)


def preconditions(info):
    if (
        info["samples"] != ROUNDS
        or set(info["builds"]) != set(STUDY.programs)
        or set(info["preflight"]) != set(STUDY.programs)
        or [v["layout"] for v in info["decimals"]] != list(range(4))
        or [sum(v["counts"].values()) for v in info["decimals"]] != [11072] * 3 + [12668]
    ):
        raise ValueError("incomplete preflight")
    for app, b in info["builds"].items():
        if (
            b["state"] != "owned"
            or b["matched_decoder"] != "by_scalar"
            or set(b["arms"]) != set(STUDY.arms)
            or info["preflight"][app]["records_per_arm"] != 3072
            or info["preflight"][app]["boundary_per_arm"] <= 0
        ):
            raise ValueError("incorrect configuration")
        if "ax_decimal" in b["arms"]["inline"]["symbols"]:
            raise ValueError("inlining failed")


def report(folder, *, replicates=5000):
    info = json.loads((folder / "builds.json").read_bytes())
    preconditions(info)
    with (folder / "samples.csv").open("r", encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f))
    values = table(info, rows, layout=STUDY)
    result = summarize(info, rows, replicates=replicates, layout=STUDY)
    current = result.pop("paired")
    pairs = {"axiom/" + k: v for k, v in current.items()}
    rng = random.Random(STUDY.seed)
    draws = [rng.choices(range(ROUNDS), k=ROUNDS) for _ in range(replicates)]
    for arm in EXPERIMENTS:
        for other in ("axiom", "matched", "idiomatic", *(("inline",) if arm == "single" else ())):
            pairs[arm + "/" + other] = compare_arms(values, STUDY, ROUNDS, draws, arm, other)
    return dict(**result, pairs=pairs, **decision(pairs))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    print(json.dumps(report(cli.parse_args().folder), indent=2, sort_keys=True, allow_nan=False))
