"""055 grouped diagnostics and a leave-one-project-out acceptance rule."""

from collections import defaultdict

from eval.analysis import percentile

from .probe_cases import GROUPS


def conditions(rows, method, contrast):
    sides = {key: [r for r in rows if r["method"] == key] for key in (method, "fallback")}
    times = {k: [r["ms"] for r in group] for k, group in sides.items()}
    projects = sorted({r["case"] for r in rows})
    groups = defaultdict(list)
    for k, group in sides.items():
        for r in group:
            groups[k, r["case"]].append(r)

    def ratio(field, omitted=None):
        def total(k):
            return sum(
                r[field] for project in projects if project != omitted for r in groups[k, project]
            )

        return total(method) / total("fallback")

    worst = {}
    for field in ("ms", "proposals"):
        loss, removed = max((ratio(field, project), project) for project in projects)
        worst[field] = dict(omitted=removed, ratio=loss)
    p95 = percentile(times[method], 0.95) / percentile(times["fallback"], 0.95)
    gains = {
        "preserved": not contrast["lost"],
        "proposals": ratio("proposals") <= 0.70,
        "interval": contrast["proposals"][2] < 1.0,
        "proposals_without_one": worst["proposals"]["ratio"] <= 0.85,
        "time": ratio("ms") <= 1.10,
        "time_without_one": worst["ms"]["ratio"] <= 1.20,
        "p95": p95 <= 1.25,
    }
    return dict(
        proposals=ratio("proposals"),
        time=ratio("ms"),
        p95=p95,
        worst=worst,
        checks=gains,
        eligible=all(gains.values()),
    )


def preferred(gates, results):
    if not all(report["direct"]["eligible"] for report in gates):
        return "fallback"
    for method in ("early", "default"):
        if all(g[method]["eligible"] for g in gates) and all(
            summary[method][k] < summary["direct"][k]
            for k in ("seconds", "proposals")
            for summary in results
        ):
            return method
    return "direct"


def findings(runs, result, study):
    from .defaults import summary

    grouped = [
        {
            key: {
                m: summary(
                    [r for r in rows if r["case"] in {c.name for c in group} and r["method"] == m],
                    study,
                )
                for m in study.methods
            }
            for key, group in GROUPS.items()
        }
        for rows in runs
    ]
    gates = [
        {
            method: conditions(rows, method, metrics[method + "/fallback"])
            for method in study.methods
            if method != "fallback"
        }
        for rows, metrics in zip(runs, result["paired"], strict=True)
    ]
    return dict(grouped=grouped, gates=gates, recommendation=preferred(gates, result["results"]))
