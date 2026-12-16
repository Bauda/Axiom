"""Inputs to the user-visible editor and the public compatibility test."""

import json
from pathlib import Path

from axiom.call_expr import read
from axiom.components import render
from axiom.modules import resolve
from axiom.parse import parse
from axiom.projection import infix

PUBLIC = Path("research/044-public.json")
ADMITTED = Path("research/044-admission.csv")
HELP = Path("research/044-automation.json")
DECISION = "client.decision"
READOUT = "history.readout"
AXIOM = "axiom"
LANGS = ("python", "rust", "axiom")


def rows(path=PUBLIC):
    data = json.loads(path.read_bytes())
    if not isinstance(data, list) or len({t["id"] for t in data}) != len(data):
        raise ValueError("task manifest")
    return {t["id"]: t for t in data}


def labels(t):
    return [s["name"] for s in t["old"]]


def component(s):
    d = parse(
        f"def {s['name']} n:u8 -> u8 effects pure pre le n {s['limit']} post le result {s['high']} body ?"
    )
    return infix(d, s["py"]).source()


def project(t, replacements=None):
    """Both the live decision and an existing archive need the same two adapters."""
    a, b = labels(t)
    bindings = {"api." + s["name"]: component(s) for s in t["api"]}
    if replacements is None:
        package = "legacy."
        bindings.update({package + s["name"]: component(s) for s in t["old"]})
    else:
        package = "bridge."
        bindings.update(replacements)

    def calls():
        return [[n, package + n, "n"] for n in (a, b)]

    bindings[DECISION] = dict(
        signature="def decision n:u8 flag:bool -> u8 effects pure",
        let=calls(),
        body=f"if flag {b} {a}",
    )
    bindings[READOUT] = dict(
        signature="def readout n:u8 -> u32 effects pure",
        let=calls(),
        body=f"add mul to_u32 {a} 256 to_u32 {b}",
    )
    return dict(format=1, entry=DECISION, bindings=bindings)


def manual(t, slots):
    original = resolve(project(t))
    others = {n for n in original.units if not n.startswith("api.")}
    adapters = {}
    for name in labels(t):
        goal = original.units["legacy." + name].signature
        term = read(slots[name], goal, original, others)
        if term.args is None:
            raise ValueError("Each adapter must call the new API.")
        adapters["bridge." + name] = render(goal, term)
    return project(t, adapters)


def unpack(replacement):
    expressions = {"n": "n"}
    for local, name, arg in replacement["let"]:
        expressions[local] = name + "(" + expressions[arg] + ")"
    return expressions[replacement["body"]]
