"""Seal all 038 predictions using old responses, public programs and examples only."""

import argparse
import ast
import re
import sys
import time
from pathlib import Path

from axiom import VERSION
from axiom.core import Fault, digest
from axiom.flow import parse_flow
from axiom.flow_cli import edit
from axiom.flow_verify import verify_flow
from axiom.policy import consistent
from axiom.policy_examples import read_examples, suggestions

from ..change_judge import clean
from ..distance_replay import TRIALS, policy
from ..ledger import get, put
from ..local import MODEL_SHA
from ..policies.materials import encode
from ..policies.meter import meter
from ..trial import attempt, schedule
from .predict import evidence, points, predictions, select

KIND = "development-038"
ARMS = {s: "located" if s is policy else "python" for s in TRIALS}


def ms(start):
    return round(1000 * (time.monotonic() - start), 3)


def familiar(flow, answer):
    reply = answer["reply"]
    if reply["stop"] == "length" or "rejection" in reply:
        return None
    match = re.fullmatch(r"([a-z][a-z0-9_]*)[ \t]*:[ \t]*(.+)", clean(reply["output"]))
    if not match or match[1] not in {r.name for r in flow.rules[:-1]}:
        return None
    body = match[2].strip()
    if not body or len(body.encode()) > 4096:
        return None
    try:
        # Keep the original expression-only submission format. The actual
        # translation is a non-executing reader of typed Axiom expressions.
        ast.parse(body, mode="eval")
    except (ValueError, SyntaxError, RecursionError):
        return None
    try:
        return edit(flow, match[1], "when", body)
    except Fault as e:
        if e.code == "inconsistent":
            raise
        return None


def gate(flow, histories):
    if flow is None:
        return "missing"
    if not consistent(flow, histories):
        return "examples"
    proof = verify_flow(flow)
    if proof["status"] in ("unknown", "inconsistent", "unsupported"):
        raise ValueError(("indeterminate proof", proof.get("code")))
    return proof["status"]


def choices(flow, menu):
    for item in menu:
        out = edit(flow, item["rule"], "when", item["when"])
        if out.identity != item["id"]:
            raise ValueError("unmatched choice")
        yield out


def prepare(task):
    start = time.monotonic()
    flow = parse_flow(task.public["program"])
    data = encode(task.public["examples"])
    request, histories = read_examples(flow, data)
    common = ms(start)
    start = time.monotonic()
    with meter() as metrics:
        result = suggestions(flow, data)
    if result["search"]["stopped"] in ("timeout", "solver_unknown"):
        raise ValueError("incomplete search")
    menu = [{k: c[k] for k in ("id", "rule", "when")} for c in result["choices"]]
    options = list(choices(flow, menu))
    search = ms(start)
    start = time.monotonic()
    scenarios = points(flow, histories, request)
    old = list(predictions(flow, scenarios))
    tables = [list(predictions(o, scenarios)) for o in options]
    probes = ms(start)
    summary = dict(
        menu=menu,
        search_ms=search,
        probe_ms=probes,
        common_ms=common,
        points=len(scenarios),
        **metrics,
    )
    return flow, histories, scenarios, old, tables, summary


def decide(inputs, answer):
    flow, histories, scenarios, old, tables, _ = inputs
    start = time.monotonic()
    draft = familiar(flow, answer)
    parse = ms(start)
    start = time.monotonic()
    with meter() as metrics:
        status = gate(draft, histories)
    check = ms(start)
    start = time.monotonic()
    if draft is None:
        predicted = [None] * len(scenarios)
    else:
        predicted = list(predictions(draft, scenarios, tolerate=True))
    terms, wins, losses = evidence(old, tables, predicted)
    actions = select(terms, wins, losses, status == "proved")
    decision = ms(start)
    return dict(
        id=answer["job"]["id"],
        answer=digest("attempt", answer),
        gate=status,
        draft=draft.identity if draft is not None else "",
        defined=sum(x is not None for x in predicted),
        terms=terms,
        wins=wins,
        losses=losses,
        actions=actions,
        read_ms=parse,
        check_ms=check,
        vote_ms=decision,
        gate_queries=metrics["queries"],
        gate_solver_ms=metrics["solver_ms"],
    )


def collect(study, root):
    m = get(root / "manifest.json", "manifest")
    if (
        m["kind"] != "empirical"
        or m["weights"] != MODEL_SHA
        or m["order"] != schedule(study)
        or m["study"] != study.STUDY
        or digest("study-sources", m["sources"]) != TRIALS[study]
    ):
        raise ValueError("unknown source trial")
    lookup = {(row["task"], row["seed"]): row for row in m["order"] if row["arm"] == ARMS[study]}
    entries = {}
    for i, t in enumerate(study.CASES, 1):
        inputs = prepare(t)
        votes = []
        for seed in study.SEEDS:
            answer = attempt(root, lookup.pop((t.name, seed)))
            if answer["stage"] != "generated":
                raise ValueError("missing response")
            votes.append(decide(inputs, answer))
        entries[t.name] = {**inputs[-1], "votes": votes}
        print(study.STUDY, i, len(study.CASES), flush=True)
    if lookup:
        raise ValueError("foreign entries")
    return entries


def independent():
    for corpus in ("policies", "review"):
        for part in ("grading", "admission", "oracles", "apps", "catalog"):
            if f"eval.{corpus}.{part}" in sys.modules:
                raise RuntimeError("run selection in a fresh process without grading modules")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("roots", nargs=2, type=Path, metavar="TRIAL")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("use a new path")
    independent()
    data = {s.STUDY: collect(s, p) for s, p in zip(TRIALS, args.roots, strict=True)}
    independent()
    print(put(args.out, KIND, dict(compiler=VERSION, plans=data)))


if __name__ == "__main__":
    main()
