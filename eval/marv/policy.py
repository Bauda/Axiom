"""One labeled Boolean edit in a closed pure Marv function."""

import hashlib
import re
import tempfile
import time
from pathlib import Path

from axiom.flow import names

from ..policies.engine import mismatches
from ..sandbox import execute
from .build import compile_marv

SYMBOLS = {
    "and": "and",
    "or": "or",
    "eq": "==",
    "ne": "!=",
    "ge": ">=",
    "gt": ">",
    "lt": "<",
    "le": "<=",
    "add": "+",
    "mul": "*",
    "sub": "-",
    "mod": "%",
    "div": "/",
}


def expression(e, labels):
    if e.op in ("lit", "var"):
        return e.text(labels)
    if e.op == "not":
        return "(not " + expression(e.args[0], labels) + ")"
    if e.op in ("min", "max", "if"):
        # Marv 0.10.1 has statement-position if. This arithmetic lowering is
        # only for total, nonnegative scalar leaves in the fixed applications.
        # Both values are defined, one product is zero and the other fits i64.
        if e.ty != "u32" or any(a.op not in ("var", "lit") for a in e.args):
            raise ValueError("non-leaf select")
        lhs, rhs = (expression(t, labels) for t in e.args[-2:])
        if e.op == "if":
            condition = expression(e.args[0], labels)
        else:
            op = "<" if e.op == "min" else ">"
            condition = f"({lhs} {op} {rhs})"
        bit = f"({condition} as i64)"
        return f"(({bit} * {lhs}) + ((1 - {bit}) * {rhs}))"
    if e.op not in SYMBOLS:
        raise ValueError("outside supported Marv policy operations")
    a, b = (expression(t, labels) for t in e.args)
    return f"({a} {SYMBOLS[e.op]} {b})"


def slot(value, labels):
    if not isinstance(value, str) or not 1 <= len(value) <= 2048:
        return False
    if not re.fullmatch(r"[a-zA-Z0-9_ \t()=<>!+*/%\-]+", value) or any(
        t in value for t in ("//", "/*", "*/")
    ):
        return False
    level = 0
    for ch in value:
        if ch == "(":
            level += 1
        if ch == ")":
            level -= 1
        if not 0 <= level <= 64:
            return False
    allowed = set(labels) | {"true", "false", "and", "or", "not", "as", "bool", "i64"}
    return level == 0 and set(re.findall(r"[a-zA-Z_]\w*", value)) <= allowed


def program(flow, override=None):
    if (
        len(flow.tables) != 1
        or flow.tables[0].rows != 1
        or flow.text
        or flow.lets
        or len(flow.rules) < 2
        or not flow.cells
        or len(flow.outputs) != 2
        or flow.outputs[0][1] != "u32"
        or flow.outputs[1] != flow.cells[0]
        or any(ty not in ("u32", "bool") for _, ty in flow.scope)
    ):
        raise ValueError("outside Marv control")
    labels = names(flow.scope)
    if override is not None and (
        override[0] not in {r.name for r in flow.rules[:-1]} or not slot(override[1], labels)
    ):
        raise ValueError("invalid edit")
    decl = ", ".join(f"{n}: {'i64' if t == 'u32' else 'bool'}" for n, t in flow.scope)
    lines = ["mod policy", "", f"pure fn step({decl}) -> [{len(flow.cells) + 2}]i64 {{"]
    for i, r in enumerate(flow.rules):
        updates = dict(r.writes)
        row = []
        for j, (n, ty) in enumerate(flow.cells):
            val = expression(updates[j], labels) if j in updates else n
            row.append(f"({val} as i64)" if ty == "bool" else val)
        if not (
            r.emits[0].op == "lit" and r.emits[1].op == "var" and r.emits[1].value == len(labels)
        ):
            raise ValueError("unexpected output")
        answer = "[" + ", ".join([str(r.emits[0].value), row[0], *row]) + "]"
        if i == len(flow.rules) - 1:
            lines += ["    } else {", f"        {answer}"]
        else:
            guard = (
                override[1] if override and override[0] == r.name else expression(r.guard, labels)
            )
            block = "if" if i == 0 else "} else if"
            lines += [f"    {block} ({guard}) {{ // {r.name}", f"        {answer}"]
    return "\n".join([*lines, "    }", "}", ""])


def tested(flow, data, expected, override=None, *, previous=None):
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        text = program(flow, override)
        error = compile_marv(text, path, len(flow.scope), len(flow.cells) + 2)
        if error:
            return {
                "outcome": "compile_error",
                "build_s": time.monotonic() - start,
                "diagnostic": error[:480],
            }
        build = time.monotonic() - start
        result = execute(path, "native", data, wall=4)
        outcome = result.status
        details = {}
        if outcome == "ok":
            outcome = "pass" if result.stdout == expected else "wrong"
            if previous is not None:
                details = mismatches(previous, expected, result.stdout)
        return dict(
            details,
            outcome=outcome,
            build_s=build,
            run_s=result.elapsed,
            input_bytes=len(data),
            output_bytes=len(result.stdout),
            candidate_id=hashlib.sha256(path.read_bytes()).hexdigest(),
            observed=hashlib.sha256(result.stdout).hexdigest(),
            cases=data.count(b"\n"),
        )
