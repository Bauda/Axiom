"""Private receipt audit, public aggregates and paired development comparisons."""

import json
import statistics
from collections import Counter, defaultdict

from axiom.core import digest

from ..analysis import percentile
from ..comparison import paired
from ..ledger import writer
from ..upgrade.dialogue import DEADLINE, TURNS
from ..upgrade.study import inventory
from .account import Blocked
from .capture import read_grade, restore, sealed
from .conversation import KIND
from .providers import Meter, dollars


def row(record, paid, checks, result, menu):
    job = record["job"]
    meters = [Meter(**r["meter"]) for r in paid]
    elapsed = record["prepare"] + record["elapsed"] + result["seconds"]
    if (
        record["kind"] != KIND
        or record["calls"] != len(paid)
        or not 1 <= len(paid) <= TURNS
        or (
            result["stage"] == "pass"
            and (
                result["inputs"] != 512
                or elapsed > DEADLINE
                or record["final"]["stage"] != "passed"
            )
        )
    ):
        raise Blocked("invalid grade or incomplete evidence")
    prep = menu["axiom"] if job["arm"] == "compact" else {}
    tools = [*checks, prep, result]
    return dict(
        kind=KIND,
        **{
            k: job[k]
            for k in ("id", "task", "app", "family", "arm", "seed", "start", "paired_local")
        },
        candidate=digest("upgrade-submission", record["final"]["edit"]),
        outcome=result["stage"],
        inputs=result["inputs"],
        regressed=result.get("regressed", 0),
        missed=result.get("missed", 0),
        public_pass=int(record["final"]["stage"] == "passed"),
        calls=len(paid),
        checks=len(checks),
        failures=Counter(c["stage"] for c in checks if c["stage"] != "passed"),
        provider=Counter(r["status"] for r in paid),
        estimated_nanousd=sum(r["estimated_nanousd"] for r in paid),
        input=sum(m.inputs for m in meters),
        output=sum(m.generated for m in meters),
        read=sum(m.read for m in meters),
        ordinary=sum(m.ordinary for m in meters),
        short_write=sum(m.short_write for m in meters),
        long_write=sum(m.long_write for m in meters),
        reasoning=sum(m.reasoning for m in meters)
        if all(m.reasoning is not None for m in meters)
        else None,
        seconds=elapsed,
        prepare_s=record["prepare"],
        grade_s=result["seconds"],
        request_s=sum(r["elapsed_ms"] for r in paid) / 1000,
        tool_s=sum(c["wall"] for c in checks),
        solver_queries=sum(t.get("solver_calls", 0) for t in tools),
        solver_s=sum(t.get("solver_ns", 0) for t in tools) / 1e9,
    )


def summarize(rows):
    passed = [r for r in rows if r["outcome"] == "pass"]
    n = len(passed)
    times = [r["seconds"] for r in rows]
    total = sum(r["estimated_nanousd"] for r in rows)
    fields = (
        "inputs",
        "missed",
        "regressed",
        "public_pass",
        "calls",
        "checks",
        "input",
        "output",
        "read",
        "ordinary",
        "short_write",
        "long_write",
        "solver_queries",
        "solver_s",
        "prepare_s",
        "tool_s",
        "request_s",
        "grade_s",
        "seconds",
    )
    return dict(
        attempts=len(rows),
        passed=n,
        **{k: sum(r[k] for r in rows) for k in fields},
        reasoning=sum(r["reasoning"] for r in rows)
        if all(r["reasoning"] is not None for r in rows)
        else None,
        outcomes=Counter(r["outcome"] for r in rows),
        failed_checks=sum((r["failures"] for r in rows), Counter()),
        provider=sum((r["provider"] for r in rows), Counter()),
        solved_on_turn=[sum(r["calls"] <= i for r in passed) for i in range(1, TURNS + 1)],
        accepted_by_time={
            s: sum(r["seconds"] <= s for r in passed) for s in (2, 5, 10, 20, 45, 90)
        },
        by_family={
            f: sum(r["family"] == f for r in passed) for f in sorted({r["family"] for r in rows})
        },
        by_repeat={
            s: sum(r["seed"] == s for r in passed) for s in sorted({r["seed"] for r in rows})
        },
        estimated_usd=dollars(total),
        estimated_usd_per_pass=total / (10**9 * n) if n else None,
        seconds_per_pass=sum(times) / n if n else None,
        tokens_per_pass=sum(r["input"] + r["output"] for r in rows) / n if n else None,
        median_seconds=statistics.median(times),
        p95_seconds=percentile(times, 0.95),
        median_success=statistics.median(r["seconds"] for r in passed) if n else None,
        deadline_charged_mean=(sum(r["seconds"] for r in passed) + (len(rows) - n) * DEADLINE)
        / len(rows),
    )


def compare(hosted, local):
    from ..upgrade.report import seconds

    def index(rows, arm):
        selected = [r for r in rows if r["arm"] == arm]
        keyed = {(r["app"], r["task"], r["seed"]): r for r in selected}
        if len(keyed) != 120 or len(selected) != 120:
            raise Blocked("duplicate or incomplete local pairing")
        return keyed

    left, right = index(local, "compact"), index(hosted, "python")
    observed = index(local, "python")
    if set(left) != set(right) or set(observed) != set(right):
        raise Blocked("different tasks or repeats")

    def obs(row, t):
        return int(row["outcome"] == "pass"), row["input"] + row["output"], t

    def means(series):
        return tuple(statistics.mean(v) for v in zip(*series, strict=True))

    groups = defaultdict(list)
    families = {}
    for key, r in right.items():
        local_row = left[key]
        if (
            r["paired_local"] != observed[key]["id"]
            or r["start"] != observed[key]["start"]
            or local_row["family"] != r["family"]
            or r["kind"] != KIND
            or local_row["kind"] != "empirical"
        ):
            raise Blocked("changed pair")
        families[key[0]] = r["family"]
        groups[key[0]].append((obs(local_row, seconds(local_row)), obs(r, r["seconds"])))
    if len(groups) != 20 or any(len(values) != 6 for values in groups.values()):
        raise Blocked("different project weights")
    strata = defaultdict(list)
    pairs = []
    for app in sorted(groups):
        pair = tuple(means(series) for series in zip(*groups[app], strict=True))
        strata[families[app]].append(pair)
        pairs.append(pair)
    return dict(
        direction="local compact minus hosted python",
        all_projects=paired({"all": pairs}, seed=450543),
        stratified=paired(strata, seed=450543),
        all_in_cost_ratio=None,
        caution="Development only. Tokenizers differ. No locked or economic result.",
    )


def report(root, local=None, output=None):
    plan, m = restore(root)
    with writer(root):
        done, balance = sealed(root, plan)
        _, menus = inventory()
        rows = [
            row(r, paid, checks, read_grade(root, r), menus[r["job"]["task"]])
            for r, paid, checks in done
        ]
    if sum(r["estimated_nanousd"] for r in rows) != balance["estimated_nanousd"]:
        raise Blocked("payment total")
    result = dict(
        kind=KIND,
        locked=False,
        model=plan.model,
        identity=m["campaign"],
        balance=balance,
        arms={k: summarize([r for r in rows if r["arm"] == k]) for k in plan.spec["arms"]},
        labor=None,
        invoice=None,
        local_total_usd=None,
    )
    if local is not None:
        from ..upgrade.report import load

        result["comparison"] = compare(rows, load(local))
    if output is not None:
        with output.open("x", encoding="ascii", newline="\n") as stream:
            json.dump(rows, stream, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return result
