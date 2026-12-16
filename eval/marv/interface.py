"""The model can see one original program, public histories and a syntax card."""

import re
from dataclasses import dataclass

from axiom.flow import names, parse_flow
from axiom.guard_edits import pretty
from eval.policies.prompts import CASES, description
from eval.policies.render import program

from .policy import program as marv_program

ARMS = ("python", "rust", "marv", "infix", "prefix")
AXIOM = ("infix", "prefix")
CARDS = {
    "python": "Write a Python expression. Use ==, !=, <=, >=, and, or, not, True and False.",
    "rust": "Write a Rust expression. Use ==, !=, <=, >=, &&, ||, !, true and false.",
    "marv": (
        "Write a Marv expression. Use ==, !=, <=, >=, and, or, not, true and false. "
        "Boolean parameters have type bool. The returned array uses integer words."
    ),
    "infix": "Write an Axiom infix guard. Use ==, !=, <=, >=, and, or, not, True and False.",
    "prefix": (
        "Write an Axiom prefix guard starting with @. Use eq ne lt le gt ge, "
        "and or not, add sub, true false. Operators precede their operands. "
        "Use one leading @ and no parentheses."
    ),
}


@dataclass(frozen=True)
class Edit:
    label: str
    expression: str


def source(flow, arm):
    if arm in ("python", "rust"):
        return program(flow, rust=arm == "rust")
    if arm == "marv":
        return marv_program(flow)
    if arm not in AXIOM:
        raise ValueError("unregistered language")
    text = flow.source()
    if arm == "infix":
        rules = iter(flow.rules)

        def familiar(_):
            term = pretty(next(rules).guard, names(flow.scope))
            return f'when = "{term}"'

        text = re.sub("^when = .*$", familiar, text, flags=re.MULTILINE)
        if next(rules, None) is not None:
            raise ValueError("missing rule")
    if parse_flow(text).identity != flow.identity:
        raise ValueError("different Axiom program")
    return text


def request(task, arm):
    if task not in CASES or arm not in ARMS:
        raise ValueError("unregistered cell")
    flow = parse_flow(task.public["program"])
    label = (
        "Use the name of a rule with a when condition. Fields not assigned retain "
        "their values. new_ denotes an updated field."
        if arm in AXIOM
        else "Use the label in the comment for the condition."
    )
    instruction = (
        "Replace exactly one labeled condition. The first matching rule wins. "
        "Preserve all other behavior over every valid state and input. "
        "Do not replace the final fallback. " + label + " " + CARDS[arm] + " "
        "Return a single line of the form LABEL: CONDITION. Write the entire new Boolean "
        "condition using the available fields and integers. No statement, quotes, "
        "explanation, comment or Markdown."
    )
    lines = [
        description(task, flow),
        "Current policy",
        source(flow, arm),
        "Requested change",
        task.public["examples"]["request"],
        instruction,
    ]
    return [
        {"role": "system", "content": instruction},
        {"role": "user", "content": "\n".join(lines)},
    ]
