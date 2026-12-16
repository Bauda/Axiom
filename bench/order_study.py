"""Audit every order and every precedence request from the frozen 065 corpus."""

import argparse
import csv
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

from axiom.batch_runtime import execute

from .order_cases import FAMILIES, ORIGINAL, code, projects
from .order_oracle import compile_graph, component, distance, separate, stable
from .sequence_cases import write

ORDERS = tuple(itertools.permutations(ORIGINAL))
EDGES = tuple(itertools.combinations(ORIGINAL, 2))
METHODS = ("stable", "swap", "move", "block", "whole")


def analyze(project):
    source = project.source
    baseline = compile_graph(project.operators)
    for order in ORDERS:
        graph = compile_graph(tuple(project.operators[i] for i in order))
        candidate = project.reorder(order)
        h = hashlib.sha256()
        for data, expected in graph.tests():
            actual = execute(candidate, data)
            if actual != expected:
                raise ValueError(("step", project.name, order, data, actual, expected))
            for part in (data, actual):
                h.update(len(part).to_bytes(4, "big") + part)
        visits, example = separate(baseline, graph, source.limit)
        if example is not None and (
            len(example) > source.limit or execute(source, example) == execute(candidate, example)
        ):
            raise ValueError(("witness", project.name, order))
        yield dict(
            case=project.name,
            order="s" + code(order),
            states=len(graph.paths),
            visits=visits,
            checks=len(graph.edges),
            difference="x" + example.hex() if example is not None else "",
            digest=h.hexdigest(),
        )


def ordered(orders):
    return sorted(orders, key=lambda row: (distance(row), row))


def targets(allowed):
    result = {method: component(ORIGINAL, allowed, method) for method in ("swap", "move", "block")}
    if not result["swap"] <= result["move"] <= result["block"] <= allowed:
        raise ValueError("invalid inclusion")
    result["whole"] = allowed
    return {key: ordered(values) for key, values in result.items()}


def answers(project, allowed):
    arms = targets(allowed)
    for i, j in EDGES:
        one = stable(ORIGINAL, i, j)
        if one.index(j) >= one.index(i):
            raise ValueError("stable violates request")
        choices = {"stable": [one] if one in allowed else [], **arms}
        row = dict(
            family=project.family,
            case=project.name,
            first=project.operators[j],
            second=project.operators[i],
            equivalent=len(allowed),
        )
        for method, possible in choices.items():
            choice = next((x for x in possible if x.index(j) < x.index(i)), None)
            row[method] = "s" + code(choice) if choice else ""
            row[method + "_distance"] = distance(choice) if choice else ""
        yield row


def verified(items, results, *, repeat):
    lengths = Counter()
    checks = visits = 0
    chosen = []
    it = iter(results)
    for project in items:
        allowed = set()
        actual = analyze(project) if repeat else (None for _ in ORDERS)
        for order, expected in zip(ORDERS, actual, strict=True):
            r = next(it, None)
            if (
                r is None
                or r["case"] != project.name
                or r["order"] != "s" + code(order)
                or int(r["states"]) < 1
                or int(r["checks"]) != int(r["states"]) * 4
                or int(r["visits"]) < 1
                or len(r["digest"]) != 64
            ):
                raise ValueError("malformed evidence")
            if repeat and r != {k: str(v) for k, v in expected.items()}:
                raise ValueError(("recomputation drift", r["case"], order))
            checks += int(r["checks"])
            visits += int(r["visits"])
            if r["difference"]:
                data = bytes.fromhex(r["difference"][1:])
                if (
                    r["difference"] != "x" + data.hex()
                    or not data
                    or len(data) > project.source.limit
                    or max(data) > 3
                    or execute(project.source, data) == execute(project.reorder(order), data)
                ):
                    raise ValueError("bad witness")
                lengths[len(data)] += 1
            else:
                allowed.add(order)
        chosen.extend(answers(project, allowed))
    if next(it, None) is not None:
        raise ValueError("trailing order")
    return chosen, dict(checks=checks, visits=visits, differences=dict(sorted(lengths.items())))


def report(rows):
    results = {}
    for family in (*FAMILIES, "all"):
        batch = [r for r in rows if family == "all" or r["family"] == family]
        counts = {k: sum(bool(r[k]) for r in batch) for k in METHODS}
        sources = sorted({r["case"] for r in batch if r["whole"] and not r["swap"]})
        results[family] = dict(
            total=len(batch),
            counts=counts,
            feasible=counts["whole"],
            gains=counts["whole"] - counts["swap"],
            sources_gaining=len(sources),
            extra_moves=counts["whole"] - counts["move"],
            extra_blocks=counts["whole"] - counts["block"],
            equivalent_orders=sum(int(r["equivalent"]) for r in batch) // len(EDGES),
        )
    passed = results["all"]["gains"] >= 60 and any(results[f]["gains"] for f in ("history", "fold"))
    return dict(passed=passed, results=results)


def read(path):
    with path.open(encoding="ascii", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "check", "report"))
    parser.add_argument("orders", type=Path)
    parser.add_argument("answers", type=Path)
    args = parser.parse_args()
    items = list(projects())
    if args.command == "run":
        write(args.orders, [row for p in items for row in analyze(p)])
    chosen, work = verified(items, read(args.orders), repeat=args.command == "check")
    if args.command == "run":
        write(args.answers, chosen)
    if read(args.answers) != [{k: str(v) for k, v in r.items()} for r in chosen]:
        raise ValueError("control mismatch")
    print(json.dumps(dict(**work, **report(chosen)), indent=2))


if __name__ == "__main__":
    main()
