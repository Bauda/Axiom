"""Public interface shared by the target model and its direct editing controls."""

import json
from dataclasses import dataclass

from axiom.flow import names, parse_flow

from .materials import MENUS, PUBLIC, order
from .render import program


@dataclass(frozen=True)
class Task:
    name: str
    family: str
    public: dict


CASES = tuple(Task(t["name"], t["family"], t) for t in json.loads(PUBLIC.read_bytes()))
ASSISTANCE = json.loads(MENUS.read_bytes())
OPTIONS = ("menu", "contrast", "light")
COMMON = (
    "Implement the requested policy change by replacing exactly one labeled if condition. "
    "Keep every other behavior. The first true condition wins. "
    "Consider all valid states and inputs, including cases outside the example. "
)
EDIT = (
    "Return one line in the form LABEL: CONDITION. Use a label from a comment, then a colon, "
    "then the entire new boolean expression in {language} using parameters and integers. "
    "No if statement, return, comment, explanation or Markdown."
)
CHOOSE = (
    "Choose the best numbered replacement. All listed replacements fit the example but may "
    "still be wrong elsewhere. Return only the number of the best option."
)


def controls(task, arm):
    info = ASSISTANCE[task.name]
    report = info["report"]
    if arm in OPTIONS:
        return "prep", bool(report["choices"])
    return ("locate" if arm == "located" else None), False


def description(t, flow, *, separate=False):
    spec = t.public
    event = ", ".join(names(flow.inputs))
    state = ", ".join(names(flow.cells))
    outputs = ", ".join(names(flow.outputs))
    rows = [
        spec["description"],
        "Types and inclusive maxima for nonnegative integers",
        "Inputs " + spec["inputs"],
        "State " + spec["state"],
        "State invariant " + spec["invariant"],
        f"step({event}, {state}) returns (reply {outputs}, next state {state}).",
        (
            "Independent examples. Each input -> required reply."
            if separate
            else "Example from all zeros and false values. Each input -> required reply."
        ),
    ]
    for number, history in enumerate(spec["examples"]["histories"], 1):
        if separate:
            rows.append(f"Example {number} starts with all zeros and false values.")
        rows.extend(f"  {i}. {tuple(x)} -> {tuple(y)}" for i, (x, y) in enumerate(history, 1))
    return "\n".join(rows)


def fields(mapping):
    return ", ".join(f"{k}={v}" for k, v in sorted(mapping.items()))


def options(task, report, show_probes):
    permutation = order(task.name, report)
    labels = {orig: i for i, orig in enumerate(permutation, 1)}
    lines = ["Possible replacements"]
    for i, orig in enumerate(permutation, 1):
        choice = report["choices"][orig - 1]
        lines.append(f"{i}. {choice['rule']}: {choice['display']}")
    if show_probes and report["contrasts"]:
        lines += [
            "Predictions only. No expected answer is given below. Each hypothetical changes "
            "one input in the example, replaying the same preceding inputs."
        ]
        for item in report["contrasts"]:
            groups = []
            for group in item["groups"]:
                indices = sorted(labels[k] for k in group["choices"])
                groups.append((indices, fields(group["values"])))
            results = " | ".join(
                "options " + ",".join(map(str, indices)) + " -> " + what
                for indices, what in sorted(groups)
            )
            lines.append(
                f"Step {item['step']} with {fields(item['change'])}. "
                f"Old -> {fields(item['original'])} | {results}"
            )
    return "\n".join(lines)


def request(t, arm):
    if t not in CASES or arm not in (*OPTIONS, "python", "rust", "located"):
        raise ValueError("unregistered cell")
    spec = t.public
    flow = parse_flow(spec["program"])
    rust = arm == "rust"
    kind, choose = controls(t, arm)
    report = ASSISTANCE[t.name]["report"]
    instruction = CHOOSE if choose else EDIT.format(language="Rust" if rust else "Python")
    lines = [description(t, flow), "Current policy", program(flow, rust)]
    if choose:
        lines.append(options(t, report, arm != "menu"))
    elif kind:
        lines.append(
            "Possible labels from the example: " + ", ".join(report["search"]["locations"])
        )
    lines += ["Requested change", spec["examples"]["request"], instruction]
    return [
        {"role": "system", "content": COMMON + instruction},
        {"role": "user", "content": "\n".join(lines)},
    ]
