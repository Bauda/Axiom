"""Non-eligible diagnostics for an interrupted decoding study. Never a trial report."""

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from axiom.core import digest
from eval import decoding
from eval.comparison import ms, observation, paired, summary
from eval.ledger import get
from eval.trial import ADMISSION, DEADLINE, attempt, manifest, verdict

KIND = "incomplete-diagnostic"
MISSING = ("interrupted", "infrastructure")


def extract(root):
    # Run inside the exact frozen source tree. No candidate execution or retries.
    m = manifest(root, decoding)
    env = get(root / "judge.json", "judge")
    rows = []
    for job in m["order"]:
        a = attempt(root, job)
        reply = a.get("reply", {})
        usage = reply.get("usage", {})
        for view in decoding.VIEWS[job["arm"]]:
            g = verdict(root, job, view, a)
            if g["judge_id"] != digest("judge", env):
                raise ValueError("foreign judge")
            detail = g.get("detail", {})
            cause = detail.get("detail", {}).get("code", "")
            if g["outcome"] == "syntax":
                cause = detail.get("expected", detail.get("construct", "syntax"))
            if g["outcome"] in MISSING:
                cause = g["reason"]
            rows.append(
                dict(
                    kind=KIND,
                    study=decoding.STUDY,
                    id=job["id"],
                    task=job["task"],
                    family=job["family"],
                    generation=job["arm"],
                    view=view,
                    outcome=g["outcome"],
                    cause=cause,
                    stop=reply.get("stop", ""),
                    reasoning=reply.get("reasoning_present", ""),
                    grammar_bytes=reply.get("grammar_bytes", ""),
                    grammar_ms=reply.get("grammar_ms", ""),
                    inputs=g.get("cases", ""),
                    input=usage.get("prompt_tokens", ""),
                    output=usage.get("completion_tokens", ""),
                    cached=usage.get("prompt_tokens_details", {}).get("cached_tokens", ""),
                    request_ms=ms(a["elapsed"]),
                    grade_ms=ms(g["grade_s"]),
                    build_ms=ms(g.get("build_s")),
                    run_ms=ms(g.get("run_s")),
                )
            )
    return rows


def diagnose(rows):
    with ADMISSION.open() as f:
        cases = {r["task"]: int(r["inputs"]) for r in csv.DictReader(f)}
    seen = {}
    groups = defaultdict(list)
    runs = {}
    missing = []
    for r in rows:
        k = (r["view"], r["task"])
        if r["kind"] != KIND or r["study"] != decoding.STUDY or k in seen or r["task"] not in cases:
            raise ValueError("wrong record")
        if r["view"] not in decoding.VIEWS[r["generation"]]:
            raise ValueError("wrong view")
        shared = tuple(
            r[i]
            for i in (
                "task",
                "family",
                "generation",
                "request_ms",
                "input",
                "output",
                "cached",
                "stop",
            )
        )
        if runs.setdefault(r["id"], shared) != shared:
            raise ValueError("generation mismatch")
        if r["outcome"] in MISSING:
            missing.append([*k, r["cause"]])
        else:
            elapsed = [float(r[field]) for field in ("request_ms", "grade_ms")]
            if not all(math.isfinite(x) and x >= 0 for x in elapsed):
                raise ValueError("missing elapsed")
            n, m, c = map(int, (r["input"], r["output"], r["cached"]))
            if not (n > 0 and 0 <= m <= decoding.limit(r["generation"]) and 0 <= c <= n):
                raise ValueError("missing counts")
            if r["outcome"] == "pass" and (
                r["stop"] == "length"
                or int(r["inputs"]) != cases[k[1]]
                or sum(elapsed) > 1000 * DEADLINE + 0.001
            ):
                raise ValueError("invalid pass")
        groups[r["view"]].append(r)
        seen[k] = r
    if not missing:
        raise ValueError("use the registered report for a complete trial")
    if set(seen) != {
        (v, t) for views in decoding.VIEWS.values() for v in views for t in cases
    } or len(runs) != len(cases) * len(decoding.VIEWS):
        raise ValueError("absent records")
    complete_views = {
        key: summary(group)
        for key, group in groups.items()
        if not any(r["outcome"] in MISSING for r in group)
    }
    contrasts = {}
    for a, b in decoding.PAIRS:
        if a not in complete_views or b not in complete_views:
            continue
        pools = defaultdict(list)
        for t in groups[a]:
            pools[t["family"]].append((observation(t), observation(seen[b, t["task"]])))
        contrasts[a + "/" + b] = paired(pools)
    return dict(
        eligible=False,
        kind=KIND,
        requests=len(runs),
        missing=missing,
        incomplete_views={
            v: dict(Counter(r["outcome"] for r in g))
            for v, g in groups.items()
            if v not in complete_views
        },
        complete_views=complete_views,
        diagnostic_contrasts=contrasts,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--extract", type=Path)
    args = parser.parse_args()
    if args.extract:
        rows = extract(args.extract)
        diagnose(rows)
        with args.csv.open("x", encoding="ascii", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    with args.csv.open(encoding="ascii", newline="") as f:
        report = diagnose(list(csv.DictReader(f)))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
