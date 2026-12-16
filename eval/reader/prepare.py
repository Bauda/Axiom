"""Construct 061 inputs from public material only. No grade imports in this process."""

import argparse
import json
import random
import sys
import time
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.flow import parse_flow
from axiom.flow_cli import edit
from bench.repair_study import suggest
from eval.ledger import get, put

from .impact import Universe, change, program, prompt

SETS = ("020", "031")
# All ordered candidate IDs from the original generation artifact, including short menus.
ORDER = "f76741fc9d02f301dedece2d8e425ceb11375e12bcac8e93bb8915a9483806db"
VIEWS = ("guard", "impact")
SEED = 610411


def requests():
    for s in SETS:
        for t in json.loads(Path(f"research/{s}-public.json").read_bytes()):
            yield s, t


def make(study, t):
    start = time.perf_counter_ns()
    report = suggest(t, "relations")
    choices = report.pop("choices")
    menu = time.perf_counter_ns()
    flow = parse_flow(t["program"])
    original = program(flow, t)
    edited = []
    cards = []
    suffix = t["examples"]["request"]
    if "<|" in suffix or not suffix.strip():
        raise ValueError("unexpected suffix")
    for c in choices:
        new = edit(flow, c["rule"], "when", c["when"])
        if new.identity != c["id"]:
            raise ValueError("wrong replacement")
        proposed = change(new, c["rule"])
        cards.append(dict(**c, guard=prompt(original, proposed)))
        edited.append((new, proposed))
    guards = time.perf_counter_ns()
    domain = Universe(flow, t)
    for card, (new, proposed) in zip(cards, edited, strict=True):
        info = domain.explain(new)
        card["impact"] = prompt(original, proposed, info.pop("text"))
        card["counts"] = info
    finish = time.perf_counter_ns()
    return dict(
        study=study,
        app=t["app"],
        task=t["name"],
        suffix=suffix,
        cards=cards,
        search=report,
        menu_ns=menu - start,
        guard_ns=guards - menu,
        impact_ns=finish - guards,
    )


def order(rows):
    return digest(
        "reader-061-order", [(r["study"], r["task"], [c["id"] for c in r["cards"]]) for r in rows]
    )


def invariant(body):
    rows = body["rows"]
    data = list(requests())
    if (
        body["version"] != VERSION
        or body["inputs"] != digest("reader-061-public", data)
        or len(rows) != 80
        or sum(len(r["cards"]) for r in rows) != 469
        or order(rows) != ORDER
    ):
        raise ValueError("input, compiler or ordered menu identities differ")
    for r, (s, t) in zip(rows, data, strict=True):
        if (
            (r["study"], r["app"], r["task"], r["suffix"])
            != (s, t["app"], t["name"], t["examples"]["request"])
            or any(type(r[k]) is not int or r[k] <= 0 for k in ("menu_ns", "guard_ns", "impact_ns"))
            or len({c["id"] for c in r["cards"]}) != len(r["cards"])
        ):
            raise ValueError("malformed preparation")


def prepared(path):
    body = get(path / "prepared.json", "reader-061")
    invariant(body)
    return body


def jobs(rows):
    rng = random.Random(SEED)
    todo = list(range(len(rows)))
    rng.shuffle(todo)
    for i in todo:
        plans = [(i, j, v) for j in range(len(rows[i]["cards"])) for v in VIEWS]
        rng.shuffle(plans)
        yield from plans


def material(rows):
    return digest("reader-061-material", [(r["task"], r["suffix"], r["cards"]) for r in rows])


def prepare(path):
    path.mkdir(parents=True, exist_ok=False)
    data = list(requests())
    rows = []
    for i, (study, t) in enumerate(data, 1):
        rows.append(make(study, t))
        if i % 10 == 0:
            print("prepared", i, len(data), flush=True)
    if any(f"eval.{name}.admission" in sys.modules for name in ("policies", "review")):
        raise ValueError("use a separate preparation process")
    body = dict(version=VERSION, inputs=digest("reader-061-public", data), rows=rows)
    invariant(body)
    seal = put(path / "prepared.json", "reader-061", body)
    print(
        "prepared",
        seal,
        "material",
        material(rows),
        "order",
        digest("reader-061-jobs", list(jobs(rows))),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    prepare(p.parse_args().output)
