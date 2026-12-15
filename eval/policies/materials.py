"""Compute the study's assistance from public observations only."""

import argparse
import json
import random
import tempfile
import time
from pathlib import Path

from axiom.core import digest
from axiom.flow import parse_flow
from axiom.flow_verify import verify_flow
from axiom.policy import opportunities
from axiom.policy_examples import read_examples
from axiom.policy_menu import offer

from .meter import meter

PUBLIC = Path("research/020-public.json")
MENUS = Path("research/020-menus.json")


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def order(name, report):
    values = list(range(1, len(report["choices"]) + 1))
    random.Random(digest("policy-permutation", name)).shuffle(values)
    return values


def locate(flow, data):
    _, examples = read_examples(flow, data)
    baseline = verify_flow(flow)
    if baseline["status"] != "proved":
        raise RuntimeError("unapproved starting policy")
    return [flow.rules[i].name for i in opportunities(flow, examples)], baseline["solver_calls"]


def elapsed(start):
    return round(1000 * (time.perf_counter() - start), 3)


def prepare(task):
    flow = parse_flow(task["program"])
    data = encode(task["examples"])
    with tempfile.TemporaryDirectory() as work:
        cases = Path(work) / "cases.json"
        cases.write_bytes(data)
        start = time.perf_counter()
        with meter() as loc:
            labels, queries = locate(flow, data)
        if queries != loc["queries"]:
            raise RuntimeError("location meter")
        locate_ms = elapsed(start)
        start = time.perf_counter()
        with meter() as all_calls:
            report = offer(flow, cases)
        prep_ms = elapsed(start)
    if labels != report["search"]["locations"]:
        raise RuntimeError("label disagreement")
    return {
        "prep_ms": prep_ms,
        "locate_ms": locate_ms,
        "locate_queries": queries,
        "locate_solver_ms": loc["solver_ms"],
        "prep_queries": all_calls["queries"],
        "prep_solver_ms": all_calls["solver_ms"],
        "report": report,
    }


def semantic_id(menus):
    # Timings and solver instrumentation vary across builds and hosts.
    keys = ("compiler", "source", "examples", "scope", "choices", "contrasts", "probes")
    return digest(
        "policy-material",
        {
            name: {
                **{k: row["report"][k] for k in keys},
                "locations": row["report"]["search"]["locations"],
            }
            for name, row in menus.items()
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--public", type=Path, default=PUBLIC)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("use a fresh output")
    menus = {}
    tasks = json.loads(args.public.read_bytes())
    for i, t in enumerate(tasks, 1):
        if t["name"] in menus:
            raise ValueError("duplicate task")
        menus[t["name"]] = prepare(t)
        print(i, len(tasks), flush=True)
    with args.out.open("xb") as f:
        f.write(encode(menus) + b"\n")
    print(semantic_id(menus))


if __name__ == "__main__":
    main()
