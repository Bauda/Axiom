"""Compare guard grammars on all 020 and 031 tasks, including missing menus."""

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from eval.analysis import percentile
from eval.comparison import paired
from eval.policies.materials import encode

from .repair_study import suggest

SETS = ("020", "031")
METHODS = ("ground", "words", "relations")
SEED = 390607


def tasks():
    for s in SETS:
        for t in json.loads(Path(f"research/{s}-public.json").read_bytes()):
            yield s, t


def write(path, rows):
    with path.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read(path):
    with Path(path).open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def generate():
    data = list(tasks())
    rows = []
    for i, (s, t) in enumerate(data):
        shift = i % len(METHODS)
        for method in METHODS[shift:] + METHODS[:shift]:
            rows.append(dict(study=s, **suggest(t, method)))
        print(i + 1, len(data), flush=True)
    if any(f"eval.{name}.admission" in sys.modules for name in ("policies", "review")):
        raise ValueError("use a new process for generation")
    body = dict(version=VERSION, tasks=digest("relative-039", data), rows=rows)
    return dict(body=body, key=digest("relative-039-menu", body))


def references():
    ranks = {}
    for r in read("research/029-search.csv"):
        if r["method"] == "ground":
            ranks["020", r["task"]] = int(r["options"]), int(r["first"])
    for r in read("research/031-capacity.csv"):
        ranks["031", r["task"]] = len(r["answers"]), r["answers"].find("1") + 1
    return ranks


def grade(proposals):
    from axiom.flow_cli import edit
    from axiom.guard_search import fits
    from axiom.policy_examples import read_examples
    from eval.policies import study as policy
    from eval.policies.engine import tested
    from eval.review import study as review

    body = proposals["body"]
    key = proposals["key"]
    rows = body["rows"]
    lookup = {(r["study"], r["task"], r["method"]): r for r in rows}
    expected = {(s, t["name"], m) for s, t in tasks() for m in METHODS}
    if (
        key != digest("relative-039-menu", body)
        or body["version"] != VERSION
        or body["tasks"] != digest("relative-039", list(tasks()))
        or set(lookup) != expected
        or len(lookup) != len(rows)
    ):
        raise ValueError("different proposal set")
    for s, study in zip(SETS, (policy, review), strict=True):
        approvals = {r["task"]: r for r in read(study.ADMISSION)}
        for j, t in enumerate(study.CASES, 1):
            flow, raw, target, old = study.prepare_grade(t, approvals[t.name])
            _, h = read_examples(flow, encode(t.public["examples"]))
            cache = {}
            for method in METHODS:
                row = lookup[s, t.name, method]
                ids = []
                answers = []
                first = None
                new = 0
                for c in row["choices"]:
                    candidate = edit(flow, c["rule"], "when", c["when"])
                    if candidate.identity != c["id"] or c["id"] in ids or not fits(candidate, h):
                        raise ValueError("unapproved change")
                    ids.append(candidate.identity)
                    if candidate.identity not in cache:
                        g = tested(candidate, "axiom", raw, target, previous=old)
                        if (
                            g["outcome"] not in ("pass", "wrong")
                            or int(g["cases"]) != int(approvals[t.name]["inputs"])
                            or "regressions" not in g
                        ):
                            raise ValueError((s, t.name, method, "invalid executable"))
                        cache[candidate.identity] = g
                        new += 1
                    outcome = cache[candidate.identity]
                    answers.append("1" if outcome["outcome"] == "pass" else "0")
                    if first is None:
                        first = outcome
                yield dict(
                    seal=key,
                    study=s,
                    app=t.public["app"],
                    task=t.name,
                    method=method,
                    answers="".join(answers),
                    verified=new,
                    native_cases=new * int(approvals[t.name]["inputs"]),
                    regressed=first["regressions"] if first else "",
                    missed=first["missed"] if first else "",
                    order=digest("relative-039-order", ids),
                    **{
                        k: row[k]
                        for k in ("ms", "solver_ms", "queries", "stop", "count", "truncated")
                    },
                )
            print(s, j, len(study.CASES), flush=True)


def services():
    from .policy_lab import CASES, check

    for j, c in enumerate(CASES):
        for m in ("ground", "relations")[:: 1 if j % 2 == 0 else -1]:
            print("service", c.name, m, flush=True)
            result = check(c, full=True, ablate=True, plain=False, variant=m, comparison_ms=60000)
            ids = result.pop("ids")
            correct = result.pop("correct")
            if len(correct) > 1 or result["stopped"] in ("timeout", "solver_unknown"):
                raise ValueError("ineligible service run")
            yield dict(
                **result,
                position=correct[0] if correct else 0,
                order=hashlib.sha256("".join(ids).encode()).hexdigest(),
            )
        print(j + 1, len(CASES), flush=True)


def service_report(rows):
    baseline = {
        r["name"]: r for r in read("research/029-services.csv") if r["neighborhood"] == "paths"
    }
    methods = ("ground", "relations")
    pending = {(name, method) for name in baseline for method in methods}
    for r in rows:
        key = name, method = r["name"], r["neighborhood"]
        if key not in pending:
            raise ValueError("unrecognized or duplicate service")
        pending.remove(key)
        ref = baseline[name]
        if (
            r["app"] != ref["app"]
            or r["match"] != "transition"
            or r["stopped"] not in ("menu", "attempts", "exhausted")
            or not 0 <= int(r["position"]) <= int(r["size"]) <= 6
            or not int(r["size"]) <= int(r["checked"]) <= 24
            or not 0 <= int(r["pairs_left"]) <= math.comb(int(r["size"]), 2)
            or not 0 < float(r["screen_ms"]) < math.inf
            or not 0 < float(r["full_ms"]) < math.inf
            or len(bytes.fromhex(r["order"])) != 32
            or min(int(r[k]) for k in ("base_queries", "extra_queries", "full_queries")) < 0
        ):
            raise ValueError("invalid service measurement")
        if method == "ground" and any(r[k] != ref[k] for k in ("size", "position", "order")):
            raise ValueError("service baseline changed")
    if pending or len(baseline) != 10:
        raise ValueError("missing service")

    def summarize_service(method):
        selected = [r for r in rows if r["neighborhood"] == method]
        return dict(
            first=sum(int(r["position"]) == 1 for r in selected),
            coverage=sum(int(r["position"]) > 0 for r in selected),
            screen_seconds=round(sum(float(r["screen_ms"]) for r in selected) / 1000, 3),
            full_seconds=round(sum(float(r["full_ms"]) for r in selected) / 1000, 3),
            **{
                k: sum(int(r[k]) for r in selected)
                for k in ("size", "checked", "base_queries", "extra_queries", "full_queries")
            },
        )

    return {method: summarize_service(method) for method in methods}


def replay(rows, data):
    """Check all choices in display order, allowing fresh clocks and proof keys."""
    validate(rows)
    body = data["body"]
    if data["key"] != digest("relative-039-menu", body) or body["tasks"] != digest(
        "relative-039", list(tasks())
    ):
        raise ValueError("different source")
    expected = {(r["study"], r["task"], r["method"]): r for r in rows}
    keys = []
    for r in body["rows"]:
        key = (r["study"], r["task"], r["method"])
        old = expected.pop(key, None)
        ids = [option["id"] for option in r["choices"]]
        identity = digest("relative-039-order", ids)
        if old is None or old["order"] != identity or len(old["answers"]) != len(ids):
            raise ValueError(("changed menu", key))
        keys.append((key, identity))
    if expected:
        raise ValueError("missing menus")
    return dict(menus=len(keys), identity=digest("relative-039-all", sorted(keys)))


def metric(r, name):
    return int(r["answers"].startswith("1") if name == "first" else "1" in r["answers"])


def validate(rows):
    if not rows or len({r["seal"] for r in rows}) != 1 or len(bytes.fromhex(rows[0]["seal"])) != 32:
        raise ValueError("missing seal")
    baseline = references()
    checks = {
        (s, r["task"]): int(r["inputs"]) for s in SETS for r in read(f"research/{s}-admission.csv")
    }
    expected = {(s, t["name"], m): t["app"] for s, t in tasks() for m in METHODS}
    for r in rows:
        s, t, m = r["study"], r["task"], r["method"]
        n = len(r["answers"])
        ms, solver = float(r["ms"]), float(r["solver_ms"])
        if (
            expected.pop((s, t, m), None) != r["app"]
            or n > 6
            or set(r["answers"]) - set("01")
            or r["answers"].count("1") > 1
            or not 0 <= int(r["verified"]) <= n
            or int(r["native_cases"]) != int(r["verified"]) * checks[s, t]
            or len(bytes.fromhex(r["order"])) != 32
            or not math.isfinite(ms)
            or not 0 <= solver <= ms + 0.01
            or int(r["queries"]) < 1
            or not 0 <= int(r["count"]) <= 16384
            or int(r["truncated"]) not in (0, 1)
            or (n > 0 and min(int(r["regressed"]), int(r["missed"])) < 0)
            or (n == 0 and (r["regressed"] or r["missed"]))
            or r["stop"] not in ("menu", "attempts", "exhausted")
        ):
            raise ValueError("invalid results")
        if n and (int(r["regressed"]) + int(r["missed"]) == 0) != metric(r, "first"):
            raise ValueError("wrong grade counts")
        if m == "ground" and (n, r["answers"].find("1") + 1) != baseline[s, t]:
            raise ValueError(("changed baseline", s, t))
    if expected:
        raise ValueError("incomplete results")


def contrast(rows, method, baseline, name):
    lookup = {(r["study"], r["task"], r["method"]): metric(r, name) for r in rows}
    apps = defaultdict(list)
    gains = []
    losses = []
    for r in rows:
        if r["method"] != method:
            continue
        s, t = r["study"], r["task"]
        d = lookup[s, t, method] - lookup[s, t, baseline]
        apps[s, r["app"]].append(d)
        if d:
            (gains if d > 0 else losses).append(t)
    groups = defaultdict(list)
    for (s, _), items in sorted(apps.items()):
        if len(items) != 4:
            raise ValueError("app imbalance")
        groups[s].append(((statistics.mean(items), 0, 0), (0, 0, 0)))
    return dict(points=paired(groups, seed=SEED)["points"], gains=gains, losses=losses)


def summarize(rows):
    times = [float(r["ms"]) for r in rows]
    return dict(
        first=sum(metric(r, "first") for r in rows),
        coverage=sum(metric(r, "coverage") for r in rows),
        menus=sum(bool(r["answers"]) for r in rows),
        options=sum(len(r["answers"]) for r in rows),
        seconds=round(sum(times) / 1000, 3),
        median=round(statistics.median(times), 2),
        p95=round(percentile(times, 0.95), 2),
        solver_s=round(sum(float(r["solver_ms"]) for r in rows) / 1000, 3),
        stops=Counter(r["stop"] for r in rows),
        **{
            k: sum(int(r[k] or 0) for r in rows)
            for k in ("regressed", "missed", "count", "truncated", "queries")
        },
    )


def report(rows):
    validate(rows)
    out = {}
    for s in (*SETS, "both"):
        part = [r for r in rows if s == "both" or r["study"] == s]
        out[s] = {
            "methods": {m: summarize([r for r in part if r["method"] == m]) for m in METHODS},
            "contrasts": {
                f"{a}/{b}/{k}": contrast(part, a, b, k)
                for a, b in (("words", "ground"), ("relations", "ground"), ("relations", "words"))
                for k in ("first", "coverage")
            },
            "verified": sum(int(r["verified"]) for r in part),
            "cases": sum(int(r["native_cases"]) for r in part),
        }
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "op", choices=("propose", "grade", "services", "report", "check-services", "replay")
    )
    parser.add_argument("file", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--menus", type=Path)
    args = parser.parse_args()
    if args.op == "report":
        print(json.dumps(report(read(args.file)), indent=2))
    elif args.op == "check-services":
        print(json.dumps(service_report(read(args.file)), indent=2))
    elif args.op == "replay":
        if not args.menus:
            parser.error("provide a proposal file with --menus")
        print(json.dumps(replay(read(args.file), json.loads(args.menus.read_bytes())), indent=2))
    elif args.op == "propose":
        if args.file.exists():
            parser.error("use an unused destination")
        data = generate()
        with args.file.open("xb") as f:
            f.write(encode(data) + b"\n")
        print(data["key"])
    elif args.op == "grade":
        if not args.out or args.out.exists():
            parser.error("use --out with an unused path")
        write(args.out, list(grade(json.loads(args.file.read_bytes()))))
    else:
        if args.file.exists():
            parser.error("use an unused path")
        write(args.file, list(services()))
