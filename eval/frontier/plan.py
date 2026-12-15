"""Dry-run planning only. No account access or hosted calls."""

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from axiom.core import digest

from .. import reapply
from ..comparison import validate
from .providers import DATE, MODELS, Meter, Request, dollars

SHARES = {"transforms": 15, "state": 20, "change": 25, "repair": 20, "refactor": 20}
LOCAL = ("local-rust", "local-python", "local-axiom", "local-familiar")
HOSTED = ("conventional", "axiom")
TRACKS = ("requirements", "contract")
TRIAL = Path("research/014-attempts.csv")


def size(variance, margin=0.03, lead=0.08, threshold=0.05, power=0.8):
    """Normal-approximation planning, using paired within-task mean differences."""
    if not (0 < variance <= 2 and 0 < margin < 1 and 0 < threshold < lead < 1 and 0.5 < power < 1):
        raise ValueError("invalid design")
    z = statistics.NormalDist().inv_cdf
    z95, zpower = z(0.975), z(power)

    def balanced(n):
        return max(200, 20 * math.ceil(n / 20))

    return {
        "parity_true_tie": balanced(variance * ((z95 + zpower) / margin) ** 2),
        "win_true_eight_pp": balanced(
            variance * max(((z95 + zpower) / lead) ** 2, (zpower / (lead - threshold)) ** 2)
        ),
    }


def power():
    with TRIAL.open("r", encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f))
    validate(rows, reapply)
    observations = defaultdict(dict)
    for r in rows:
        if r["view"] in ("python", "axiom-prior"):
            observations[r["task"], r["seed"]][r["view"]] = int(r["outcome"] == "pass")
    by_task = defaultdict(list)
    for (task, _), pair in observations.items():
        by_task[task].append(pair["axiom-prior"] - pair["python"])
    if len(by_task) != 40 or any(len(v) != 3 for v in by_task.values()):
        raise ValueError("incomplete trial")
    means = [statistics.mean(v) for v in by_task.values()]
    variance = statistics.variance(means)
    return {
        "kind": "local_pilot_proxy",
        "source": TRIAL.as_posix(),
        "tasks": len(means),
        "runs_per_task": 3,
        "power": 0.8,
        "paired_delta": statistics.mean(means),
        "variance": variance,
        "discordance": statistics.mean(int(v != 0) for values in by_task.values() for v in values),
        "at_observed_variance": size(variance),
        "sensitivity": {str(v): size(v) for v in (0.05, 0.10, 0.20, 0.30, 0.50, 1.0)},
        "assumption": "independent tasks, equal weighting, fixed dispersion, two-sided 95% normal approximation",
        "exclusions": [
            "frontier variance",
            "additional repository clustering",
            "cost-ratio gate",
            "replication",
        ],
    }


def plan(
    tasks=200,
    repeats=3,
    requests=6,
    inputs=4000,
    outputs=1200,
    output_limit=8192,
    deadline=600,
    retained_kib=512,
):
    values = (tasks, repeats, requests, inputs, outputs, output_limit, deadline, retained_kib)
    if any(type(n) is not int or n < 1 for n in values) or (
        tasks % 20
        or not 200 <= tasks <= 200000
        or not 3 <= repeats <= 100
        or requests > 100
        or inputs > 272000
        or not outputs <= output_limit <= 128000
        or deadline > 3600
        or retained_kib > 65536
    ):
        raise ValueError("invalid study shape")
    families = {name: tasks * share // 100 for name, share in SHARES.items()}
    cells = tasks * repeats
    calls = cells * requests
    structure = {
        "kind": "scenario_only",
        "prices_as_of": DATE,
        "tasks_per_independent_set": tasks,
        "families": families,
        "existing_code_minimum": sum(families[k] for k in ("change", "repair", "refactor")),
        "tracks": TRACKS,
        "local": LOCAL,
        "hosted": HOSTED,
        "repeats": repeats,
        "requests_per_attempt": requests,
        "attempt_deadline_s": deadline,
        "estimate_per_call": {
            "input": inputs,
            "generated_including_reasoning": outputs,
            "output_limit": output_limit,
        },
        "retained_kib_per_attempt": retained_kib,
        "models_on_disjoint_task_sets": MODELS,
        "excluded": [
            "another agent language pending common workload",
            "optional second conventional arm",
            "warm repetitions",
            "provider taxes and account-specific pricing",
            "wall energy and labor",
        ],
    }
    per_provider = {}
    for model in MODELS:
        expected = Meter(inputs, 0, 0, 0, outputs, None).cost(model) * calls
        top = Request(model, "estimate", "scenario", output_limit, deadline).reserve
        per_provider[model] = {
            "per_hosted_arm_track_usd": dollars(expected),
            "both_hosted_arms_both_tracks_usd": dollars(expected * len(HOSTED) * len(TRACKS)),
            "conservative_hold_per_call_usd": dollars(top),
            "worst_case_all_holds_one_arm_track_usd": dollars(top * calls),
        }
    all_runs = cells * (len(HOSTED) + len(LOCAL)) * len(TRACKS) * len(MODELS)
    return {
        **structure,
        "plan": digest("price-scenario-v1", structure),
        "attempts_per_arm_track": cells,
        "hosted_requests_per_arm_track": calls,
        "per_provider": per_provider,
        "total_attempts": all_runs,
        "total_request_slots": all_runs * requests,
        "estimated_input": all_runs * requests * inputs,
        "estimated_output": all_runs * requests * outputs,
        "estimated_storage_gib": round(all_runs * retained_kib / (1024**2), 3),
        "serial_deadline_hours": all_runs * deadline / 3600,
        "authorized_spend_usd": "0.00",
        "paid_calls": 0,
        "eligible_for_comparison": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("op", choices=("power", "plan"))
    parser.add_argument("--tasks", type=int, default=200)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--requests", type=int, default=6)
    parser.add_argument("--inputs", type=int, default=4000)
    parser.add_argument("--outputs", type=int, default=1200)
    parser.add_argument("--output-limit", type=int, default=8192)
    parser.add_argument("--deadline", type=int, default=600)
    parser.add_argument("--retained-kib", type=int, default=512)
    args = vars(parser.parse_args())
    data = power() if args.pop("op") == "power" else plan(**args)
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
