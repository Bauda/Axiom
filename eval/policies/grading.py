"""Independent post-capture grader. Never import this module during generation."""

import ast
import re
import tempfile
from pathlib import Path

from axiom.core import Fault
from axiom.flow import names, parse_flow
from axiom.flow_cli import edit
from axiom.policy_menu import pick

from ..change_judge import clean
from ..sandbox import Unavailable
from .engine import tested
from .materials import encode, order
from .meter import meter
from .prompts import ASSISTANCE, controls

BUILTINS = {"abs", "bool", "int", "min", "max", "all", "any", "sum"}
NODES = (
    ast.Expression,
    ast.Load,
    ast.Compare,
    ast.BoolOp,
    ast.UnaryOp,
    ast.BinOp,
    ast.Call,
    ast.Name,
    ast.Constant,
    ast.IfExp,
    ast.Tuple,
    ast.List,
    ast.Set,
    ast.cmpop,
    ast.unaryop,
    ast.boolop,
    ast.operator,
)
INFRA = {
    "inconsistent",
    "replay_mismatch",
    "linker_missing",
    "link_error",
    "backend_missing",
    "object_format",
    "solver_missing",
    "solver_error",
}


def prepare(task, approved):
    from .admission import corpus, material, sha
    from .apps import APPS

    app = next(a for a in APPS if a.name == task.public["app"])
    version = int(task.name.rsplit("_", 1)[1])
    if not 1 <= version <= 4 or encode(material(app, version)) != encode(task.public):
        raise ValueError("foreign task")
    flow = parse_flow(task.public["program"])
    raw, target, previous, changed = corpus(app, version)
    if approved != {
        "task": task.name,
        "family": task.family,
        "prior": flow.identity,
        "inputs": str(raw.count(b"\n")),
        "change": str(changed),
        "preserve": str(raw.count(b"\n") - changed),
        "events": sha(raw),
        "oracle": sha(target),
        "original": sha(previous),
    }:
        raise ValueError("reference mismatch")
    return flow, raw, target, previous


def python_expression(source, available):
    if "#" in source or "\\" in source:
        return False
    try:
        tree = ast.parse(source, mode="eval")
    except (ValueError, SyntaxError, RecursionError):
        return False
    for node in ast.walk(tree):
        if not isinstance(node, NODES):
            return False
        if isinstance(node, ast.Constant) and type(node.value) not in (int, bool):
            return False
        if isinstance(node, ast.Name) and node.id not in available | BUILTINS:
            return False
        if isinstance(node, ast.Call) and (
            not isinstance(node.func, ast.Name) or node.func.id not in BUILTINS
        ):
            return False
    return True


def rust_expression(source, available):
    if not re.fullmatch(r"[a-zA-Z0-9_ \t(){}=><!+*/%&|^~:,.\-]+", source):
        return False
    if any(tok in source for tok in ("/*", "//", "*/")):
        return False
    words = set(re.findall(r"[a-zA-Z_]\w*", source))
    allowed = available | {
        "true",
        "false",
        "if",
        "else",
        "as",
        "bool",
        "u8",
        "u16",
        "u32",
        "u64",
        "i32",
        "i64",
        "std",
        "cmp",
        "min",
        "max",
        "from",
        "abs_diff",
        "saturating_add",
        "saturating_sub",
        "wrapping_add",
        "wrapping_sub",
        "is_multiple_of",
        "contains",
        "clamp",
    }
    return words <= allowed


def condition(flow, answer, language):
    m = re.fullmatch(r"([a-z][a-z0-9_]*)[ \t]*:[ \t]*(.+)", answer)
    if not m or m[1] not in {r.name for r in flow.rules[:-1]}:
        return None
    source = m[2].strip()
    check = rust_expression if language == "rust" else python_expression
    if not source or len(source.encode()) > 4096 or not check(source, set(names(flow.scope))):
        return None
    return m[1], source


def selected(task, flow, report, index):
    with tempfile.TemporaryDirectory() as work:
        cases = Path(work) / "cases.json"
        menu = Path(work) / "menu.json"
        out = Path(work) / "new.axf"
        cases.write_bytes(encode(task.public["examples"]))
        menu.write_bytes(encode(report))
        saved = pick(flow, cases, menu, str(index), out)
        candidate = parse_flow(out.read_text(encoding="utf-8"))
        if candidate.identity != saved["after"]:
            raise RuntimeError("persistence mismatch")
        return candidate


def evaluate(task, arm, language, answer, data):
    flow, raw, target, previous = data
    report = ASSISTANCE[task.name]["report"]
    _, choose = controls(task, arm)
    candidate = flow
    override = None
    if choose:
        permutation = order(task.name, report)
        if not re.fullmatch(r"[1-6]", answer) or int(answer) > len(permutation):
            return {"outcome": "format"}
        index = permutation[int(answer) - 1]
        choice = report["choices"][index - 1]
        if language == "axiom":
            candidate = selected(task, flow, report, index)
        elif language == "python":
            override = choice["rule"], choice["display"]
        else:
            raise ValueError("unsupported menu")
    else:
        override = condition(flow, answer, language)
        if override is None:
            return {"outcome": "format"}
        if language == "axiom":
            candidate = edit(flow, override[0], "when", override[1])
            override = None
    return tested(candidate, language, raw, target, override, previous=previous)


def grade(task, view, answer, data):
    if answer["stage"] != "generated":
        return {"outcome": "infrastructure"}
    from .study import VIEWS

    arm = answer["job"]["arm"]
    if view not in VIEWS[arm] or answer["job"]["task"] != task.name:
        raise ValueError("wrong grade")
    reply = answer["reply"]
    if reply["stop"] == "length":
        return {"outcome": "truncated"}
    if "rejection" in reply:
        return {"outcome": reply["rejection"]}
    body = clean(reply["output"])
    if not body:
        return {"outcome": "empty"}
    language = view.partition("-")[0]
    with meter() as info:
        try:
            result = evaluate(task, arm, language, body, data)
        except Fault as e:
            cause = e.info.get("detail", {}).get("code")
            if e.code in INFRA or cause in INFRA:
                raise Unavailable(e.code) from e
            result = {"outcome": e.code, "detail": e.json()}
    return {**result, **info}
