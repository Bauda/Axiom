"""Public multi-slot editor. A fresh instance can replay a conversation exactly."""

import re

from ..conventional import unfence
from .prepare import AUTO
from .public import labels

ARMS = ("python", "rust", "manual", "packet", "compact", "dynamic")
DEADLINE = 90
TURNS = 4
REQUEST_TIMEOUT = 60


def language(arm):
    if arm not in ARMS:
        raise ValueError("arm")
    return "python" if arm == "dynamic" else arm if arm in ("python", "rust") else "axiom"


def cost(menu, arm):
    return menu[AUTO[arm]]["seconds"] if arm in AUTO else 0


def parse_reply(text, names):
    """Retain a subset of named edits. Never execute commentary or infer a missing adapter."""
    value = unfence(text).strip()
    if not value or len(value) > 4096 or not value.isascii():
        raise ValueError("Give one short expression per line.")
    result = {}
    for line in value.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*(?:=(?!=)|:)\s*(.+)", line)
        if match:
            name, expression = match.groups()
        elif names == ["decision"] and len(value.splitlines()) == 1:
            name, expression = "decision", line
        else:
            raise ValueError("Use NAME = EXPRESSION on each line. Include only requested names.")
        if name not in names or name in result:
            raise ValueError("Use each editable name at most once.")
        code = expression.strip().removesuffix(";").strip()
        code = re.sub(r"^return\s+", "", code)
        if not code or len(code) > 1024:
            raise ValueError("Enter a nonempty expression up to 1024 characters.")
        result[name] = code
    if not result:
        raise ValueError("No replacement received.")
    return result


def display(s, mode):
    return f"{s['name']}(n) = {s[mode]}   for n up to {s['limit']}, result up to {s['high']}"


def prompt(task, arm, auto, edits, history):
    lang = language(arm)
    mode = "rs" if lang == "rust" else "py"
    a, b = labels(task)
    lines = [
        task["description"],
        "Replace the legacy package using the approved api and change the client as requested.",
        "All numbers are bytes 0 through 255. Both Boolean values are valid.",
        "Keep both existing adapter formulas equivalent for every n.",
        *(display(s, mode) for s in task["old"]),
        f"The client decision(n, flag) already has the numbers {a} and {b} from these adapters.",
        "Old decision = " + task["initial"][mode],
        "Requested change — " + task["request"],
    ]
    for (n, flag), y in task["examples"]:
        shown = str(flag).lower() if lang == "rust" else str(flag)
        lines.append(f"decision({n}, {shown}) must return {y}.")
    if not auto or arm == "packet":
        lines.extend(["Approved library", *(display(s, mode) for s in task["api"])])
    sep = "::" if lang == "rust" else "."
    if auto:
        lines.append("The tool already migrated and checked both adapters. Edit only decision.")
        if arm == "packet":
            lines.extend(f"{k} = {edits[k]}" for k in (a, b))
    else:
        lines.extend(
            [
                "An adapter expression must call the approved library on n. Nest 1 to 32 calls. No arithmetic or constants in adapters.",
                "Use the following three lines. Replace each placeholder.",
                f"{a} = api{sep}NAME(n)",
                f"{b} = api{sep}NAME(n)",
            ]
        )
    lines.append("decision = EXPRESSION")
    lines.append(
        f"The decision expression may use only n, flag, {a}, {b} and numeric or Boolean operations. "
        f"Use {a} and {b} as values without parentheses. No direct library calls in decision."
    )
    if lang == "rust":
        lines.append(
            "Use Rust 2021 expressions with checked u8 arithmetic. Use if condition { value } else { value }."
        )
    else:
        syntax = (
            "Python"
            if lang == "python"
            else "Axiom checked infix using Python syntax and checked byte arithmetic"
        )
        lines.append(
            "Use "
            + syntax
            + ". Use // to divide and value if condition else other for a conditional."
        )
    if history:
        lines.extend(["Earlier public checks", *history])
        lines.append("Current editable expressions")
        lines.extend(
            f"{name} = {edits.get(name, '[missing]')}"
            for name in (["decision"] if auto else [a, b, "decision"])
        )
        lines.append("Repeat only lines to change or fill. Each new line replaces the old one.")
    return dict(
        type="model",
        kind="edit",
        grammar=None,
        profile="reason",
        messages=[
            dict(
                role="system",
                content="Implement the change for all legal inputs. Reply only with the requested assignment lines. No explanations or Markdown.",
            ),
            dict(role="user", content="\n".join(lines)),
        ],
    )


class Dialogue:
    def __init__(self, task, arm, menu):
        self.task, self.arm, self.lang = task, arm, language(arm)
        self.slots = menu[AUTO[arm]]["slots"].copy() if arm in AUTO else {}
        self.auto = bool(self.slots)
        self.names = ["decision"] if self.auto else [*labels(task), "decision"]
        self.history = []
        self.edits = self.turns = self.questions = 0
        self.pending = self.stage = self.final = None
        self.invalid = None

    def next(self):
        if self.stage is not None:
            return dict(type="final", stage=self.stage, edit=self.final, selected=None)
        if self.pending is not None:
            return dict(type="check", lang=self.lang, text=self.pending)
        if self.turns >= TURNS:
            raise ValueError("unfinished turn")
        return prompt(self.task, self.arm, self.auto, self.slots, self.history)

    def advance(self, request, result):
        if self.stage is not None or request != self.next():
            raise ValueError("foreign action")
        if request["type"] == "model":
            self.turns += 1
            self.invalid = None
            try:
                self.slots.update(parse_reply(result["output"], self.names))
                self.pending = self.slots.copy()
            except ValueError as exc:
                self.invalid = str(exc)
                self.pending = {}
            return
        self.edits += 1
        self.final = self.pending
        self.pending = None
        if self.invalid is not None and result["stage"] != "format":
            raise ValueError("accepted malformed edit")
        if result["stage"] == "passed" or self.turns >= TURNS:
            self.stage = result["stage"]
        else:
            detail = self.invalid if self.invalid else result["detail"]
            self.history.append(f"Attempt {self.turns} failed ({result['stage']}). {detail[:420]}")
