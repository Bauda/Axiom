"""Check the frozen design, export only public fields and compare paired tasks."""

import csv
import math
import random
import statistics
from collections import Counter, defaultdict

from axiom.core import digest

from . import change_protocol as changes
from .analysis import percentile
from .ledger import get
from .trial import DEADLINE, admission, attempt, manifest, schedule, verdict


def ms(x):
    return round(x * 1000, 3) if x is not None else ""


def export_csv(root, path, study=changes):
    m = manifest(root, study)
    env = get(root / "judge.json", "judge")
    rows = []
    for job in m["order"]:
        a = attempt(root, job)
        reply = a.get("reply", {})
        usage = reply.get("usage", {})
        for view in study.VIEWS[job["arm"]]:
            g = verdict(root, job, view, a)
            if g["judge_id"] != digest("judge", env):
                raise ValueError("judge mismatch")
            proof = g.get("report", {})
            intent = proof.get("intent", {})
            rows.append(
                dict(
                    kind="empirical",
                    study=study.STUDY,
                    task=job["task"],
                    family=job["family"],
                    generation=job["arm"],
                    view=view,
                    id=job["id"],
                    **({"seed": job["seed"]} if hasattr(study, "SEEDS") else {}),
                    outcome=g["outcome"],
                    cause=g.get("detail", {}).get("detail", {}).get("code", ""),
                    stop=reply.get("stop", ""),
                    reasoning=reply.get("reasoning_present", False),
                    grammar_bytes=reply.get("grammar_bytes", 0),
                    grammar_ms=reply.get("grammar_ms", 0),
                    inputs=g.get("cases", ""),
                    input=usage.get("prompt_tokens", ""),
                    output=usage.get("completion_tokens", ""),
                    cached=usage.get("prompt_tokens_details", {}).get("cached_tokens", ""),
                    request_ms=ms(a["elapsed"]),
                    grade_ms=ms(g["grade_s"]),
                    build_ms=ms(g.get("build_s")),
                    run_ms=ms(g.get("run_s")),
                    bytes_in=g.get("input_bytes", ""),
                    bytes_out=g.get("output_bytes", ""),
                    synthesis_ms=intent.get("ms", ""),
                    solver_calls=g.get("queries", intent.get("solver_calls", "")),
                    **(study.telemetry(a, g) if hasattr(study, "telemetry") else {}),
                )
            )
    validate(rows, study)
    with path.open("x", newline="", encoding="ascii") as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def validate(rows, study=changes):
    jobs = {(j["id"], v): j for j in schedule(study) for v in study.VIEWS[j["arm"]]}
    with admission(study).open() as f:
        counts = {r["task"]: int(r["inputs"]) for r in csv.DictReader(f)}
    seen = {}
    for r in rows:
        if r.get("kind") != "empirical" or r.get("study") != study.STUDY:
            raise ValueError("ineligible record")
        job = jobs.pop((r["id"], r["view"]), None)
        if (
            not job
            or job["task"] != r["task"]
            or job["arm"] != r["generation"]
            or job["family"] != r["family"]
            or (hasattr(study, "SEEDS") and str(job["seed"]) != str(r.get("seed")))
        ):
            raise ValueError("duplicate or misassigned record")
        if not r["outcome"] or r["outcome"] in ("infrastructure", "interrupted"):
            raise ValueError("incomplete trial, no eligible summary")
        timing = tuple(float(r[k]) for k in ("request_ms", "grade_ms"))
        if hasattr(study, "validate_row"):
            study.validate_row(r, job)
            timing += (float(r["prep_ms"]),)
        if any(not math.isfinite(x) or x < 0 for x in timing):
            raise ValueError("invalid elapsed time")
        if r["outcome"] == "pass" and (
            int(r["inputs"]) != counts[r["task"]]
            or sum(timing) > 1000 * DEADLINE + 0.001
            or r["stop"] == "length"
        ):
            raise ValueError("invalid acceptance")
        counts_token = tuple(int(r[k]) for k in ("input", "output", "cached"))
        n, m, c = counts_token
        if n < 1 or not 0 <= m <= study.limit(job["arm"]) or not 0 <= c <= n:
            raise ValueError("invalid token accounting")
        shared = (timing[0], counts_token, r["stop"])
        if seen.setdefault(job["id"], shared) != shared:
            raise ValueError("split views cannot change generation cost")
    if jobs:
        raise ValueError("incomplete comparison")


def observation(row):
    return (
        int(row["outcome"] == "pass"),
        int(row["input"]) + int(row["output"]),
        (float(row["request_ms"]) + float(row["grade_ms"]) + float(row.get("prep_ms", 0))) / 1000,
    )


def ratio(total_a, total_b):
    if not total_a[0] or not total_b[0]:
        return [None, None]
    return [
        total_a[i] * total_b[0] / (total_a[0] * total_b[i]) if total_b[i] else None for i in (1, 2)
    ]


def interval(estimate, samples):
    if estimate is None or None in samples:
        return [estimate, None, None]
    return [round(x, 5) for x in (estimate, percentile(samples, 0.025), percentile(samples, 0.975))]


def paired(groups, repeats=10000, seed=31037):
    """Fixed stratum weights. Keep all views of each sampled task together."""
    rng = random.Random(seed)
    pools = list(groups.values())
    original = [pair for group in pools for pair in group]

    def metrics(pairs):
        first, second = zip(*pairs, strict=True)
        a = [sum(v) for v in zip(*first, strict=True)]
        b = [sum(v) for v in zip(*second, strict=True)]
        return [100 * (a[0] - b[0]) / len(pairs), *ratio(a, b)]

    estimates = metrics(original)
    samples = [
        metrics([v for g in pools for v in rng.choices(g, k=len(g))]) for _ in range(repeats)
    ]
    return {
        "a_only": sum(x[0] > y[0] for x, y in original),
        "b_only": sum(x[0] < y[0] for x, y in original),
        **{
            name: interval(estimates[i], [r[i] for r in samples])
            for i, name in enumerate(("points", "tokens_per_pass_ratio", "seconds_per_pass_ratio"))
        },
    }


def summary(rows):
    obs = list(map(observation, rows))
    passed = sum(a for a, _, _ in obs)
    success = [s for a, _, s in obs if a]
    seconds = [s for _, _, s in obs]
    return dict(
        passed=passed,
        by_family=dict(Counter(r["family"] for r in rows if r["outcome"] == "pass")),
        outcomes=dict(Counter(r["outcome"] for r in rows)),
        **{k: sum(int(r[k]) for r in rows) for k in ("input", "output", "cached")},
        **{
            k.replace("_ms", "_s"): round(sum(float(r[k]) for r in rows) / 1000, 4)
            for k in ("request_ms", "grade_ms", "prep_ms", "solver_ms")
            if k in rows[0]
        },
        tokens_per_pass=sum(t for _, t, _ in obs) / passed if passed else None,
        seconds_per_pass=sum(seconds) / passed if passed else None,
        median_s=statistics.median(seconds),
        p95_s=percentile(seconds, 0.95),
        median_pass_s=statistics.median(success) if success else None,
        until_acceptance_mean_s=(sum(success) + DEADLINE * (len(obs) - passed)) / len(obs),
    )


def task_means(rows):
    by_task = defaultdict(list)
    for r in rows:
        by_task[r["task"], r["view"]].append(observation(r))
    return {
        k: tuple(statistics.mean(v) for v in zip(*values, strict=True))
        for k, values in by_task.items()
    }


def compare(path, study=changes):
    with path.open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    validate(rows, study)
    means = task_means(rows)
    by_method = {
        v: summary([r for r in rows if r["view"] == v])
        for arms in study.VIEWS.values()
        for v in arms
    }
    results = {}
    for a, b in study.PAIRS:
        groups = defaultdict(list)
        for task, family in dict.fromkeys((r["task"], r["family"]) for r in rows if r["view"] == a):
            groups[family].append((means[task, a], means[task, b]))
        results[a + "/" + b] = paired(groups)
    return {
        "study": study.STUDY,
        "requests": len(set(r["id"] for r in rows)),
        "methods": by_method,
        "paired": results,
        **(study.breakdown(rows, means) if hasattr(study, "breakdown") else {}),
        "monetary_cost": None,
    }
