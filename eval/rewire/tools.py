"""Public checks and isolated execution for expression editors. No oracle access."""

import ast
import re
import tempfile
import textwrap
import time
from pathlib import Path

from axiom.compose import amended
from axiom.module_native import build_module
from axiom.modules import execute, resolve
from axiom.parse import parse
from axiom.wiring import connect

from ..conventional import compile_rust, python_source, rust_source, unfence
from ..sandbox import execute as isolated
from .public import project

LANGS = ("python", "rust", "axiom")
MAX_EDIT = 2048


def expression(text):
    """Accept an optional return wrapper or language fence in every condition."""
    s = unfence(text).strip().removesuffix(";").strip()
    if s.startswith("return") and len(s) > 6 and s[6].isspace():
        s = s[6:].strip()
    if not s or len(s) > MAX_EDIT or not s.isascii():
        raise ValueError("Supply one short ASCII expression.")
    return s


def python_scope(s):
    """Allow arithmetic, boolean operations, conditionals, parameters and library calls."""
    try:
        tree = ast.parse(s, mode="eval")
    except (SyntaxError, RecursionError, ValueError) as e:
        raise ValueError("Python expression syntax: " + str(e)[:160]) from e
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            if node.keywords or not (
                isinstance(f, ast.Attribute)
                or (
                    isinstance(f, ast.Name)
                    and f.id in ("max", "min", "abs", "int", "bool", "round")
                )
            ):
                raise ValueError("Use positional api.name(...) calls or numeric builtins.")
        elif isinstance(node, ast.Attribute):
            if (
                not isinstance(node.value, ast.Name)
                or node.value.id != "api"
                or node.attr.startswith("_")
            ):
                raise ValueError("Only api.name is available.")
        elif isinstance(node, ast.Constant):
            if type(node.value) not in (int, bool, float):
                raise ValueError("Numeric and boolean constants only.")
        elif isinstance(node, ast.Name):
            if node.id.startswith("_"):
                raise ValueError("Only parameters and api names are available.")
        elif not isinstance(
            node,
            (
                ast.Expression,
                ast.UnaryOp,
                ast.BinOp,
                ast.BoolOp,
                ast.Compare,
                ast.IfExp,
                ast.operator,
                ast.unaryop,
                ast.boolop,
                ast.cmpop,
                ast.Load,
            ),
        ):
            raise ValueError("Use one side-effect-free expression.")
        if isinstance(node, (ast.Pow, ast.MatMult)):
            raise ValueError("Use bounded arithmetic.")


def rust_scope(s, task):
    """Keep the supplied expression in a single pure Rust function."""
    if not re.fullmatch(r"[a-zA-Z0-9_ \t\r\n()+*/%<>:!&|^,=.{}-]+", s) or re.search(
        r"//|/\*|\*/|(?<![=!<>])=(?!=)|\b(?!(?:if|else)\b)\w+\s*!(?!=)|\.\.|__|^\s*::", s
    ):
        raise ValueError("Use only an expression. No statements or macros.")
    bracket = []
    for c in s:
        if c in "({":
            bracket.append(c)
        if c in ")}" and (not bracket or bracket.pop() != ("{" if c == "}" else "(")):
            raise ValueError("Unbalanced delimiters.")
    if bracket:
        raise ValueError("Unbalanced delimiters.")
    permitted = {p[0] for p in task["params"]} | {
        "api",
        "if",
        "else",
        "true",
        "false",
        "as",
        "u8",
        "u16",
        "u32",
        "i32",
        "i64",
        "u64",
        "bool",
        "min",
        "max",
        "clamp",
        "saturating_add",
        "saturating_sub",
        "saturating_mul",
        "wrapping_sub",
        "wrapping_add",
        "rotate_left",
        "rotate_right",
        "div_ceil",
        "abs_diff",
        "abs",
        "from",
        "std",
        "cmp",
    }
    # Keep misspelled API functions for rustc to diagnose.
    bare = re.sub(r"\bapi\s*::\s*[a-zA-Z_]\w*", "api", s)
    names = set(re.findall(r"\b[a-zA-Z_]\w*", bare))
    if names - permitted:
        raise ValueError("Name not in local scope. Use a parameter or api::name(...).")


def source(task, lang, s):
    d = parse("def select " + task["contract"] + " body ?")
    if lang == "python":
        python_scope(s)
        functions = "\n".join("    " + f["py"] for f in task["api"])
        program = python_source(d, "return (\n" + textwrap.indent(s, "    ") + "\n)")
        return "class api:\n" + functions + "\n\n" + program.replace("4294967295", "255")
    if lang == "rust":
        rust_scope(s, task)
        functions = "\n".join(f["rs"] for f in task["api"])
        return rust_source(d, s) + "\nmod api {\n" + functions + "\n}\n"
    raise ValueError("unknown editor")


def wire(xs):
    return (" ".join(str(x).lower() for x in xs) + "\n").encode()


def parse_output(task, raw, count):
    lines = raw.splitlines()
    if len(lines) != count:
        raise ValueError("line count")
    if task["result"] == "bool":
        if any(s not in (b"true", b"false") for s in lines):
            raise ValueError("boolean output")
        return [s == b"true" for s in lines]
    if any(not re.fullmatch(rb"(0|[1-9][0-9]{0,2})", s) or int(s) > 255 for s in lines):
        raise ValueError("byte output")
    return [int(s) for s in lines]


def message(text):
    return " ".join(text.split())[:420]


def outcome(task, lang, text, inputs, work, feedback):
    try:
        s = expression(text)
        program = source(task, lang, s) if lang != "axiom" else None
    except ValueError as exc:
        return {"stage": "format", "detail": message(str(exc))}
    target = work / "candidate"
    argv = ()
    if lang == "axiom":
        doc = project(task)
        result = connect(doc, task["target"], s)
        if result["status"] != "proved":
            if (
                result["status"] in ("unsupported", "inconsistent")
                or result.get("code") == "solver_error"
            ):
                raise RuntimeError("unavailable proof engine or inconsistent witness")
            detail = result.get("detail", result)
            fields = (
                "code",
                "at",
                "expected",
                "actual",
                "name",
                "witness",
                "binding",
                "obligation",
            )
            return dict(
                stage="verify",
                detail=message(str({k: detail[k] for k in fields if k in detail})),
                solver_calls=result.get("solver_calls", 0),
            )
        m = resolve(amended(doc, task["target"], result["replacement"]))
        if feedback:
            return dict(
                stage="executed",
                outputs=[execute(m, x) for x in inputs],
                solver_calls=result["solver_calls"],
            )
        build_module(m, target)
        argv = ("--batch",)
    elif lang == "rust":
        error = compile_rust(program, target)
        if error:
            return dict(stage="compile", detail=message(error))
    elif lang == "python":
        target.write_text(program, encoding="utf-8")
    else:
        raise ValueError("editor")
    run = isolated(
        target,
        "python" if lang == "python" else "native",
        b"".join(wire(xs) for xs in inputs),
        argv=argv,
    )
    if run.status != "ok":
        return dict(
            stage="runtime",
            detail=run.status + " " + message(run.stderr.decode(errors="replace")[-420:]),
        )
    try:
        values = parse_output(task, run.stdout, len(inputs))
    except ValueError as e:
        return dict(stage="runtime", detail=str(e))
    return dict(stage="executed", outputs=values)


def evaluate(task, lang, text, inputs, *, feedback=False):
    if lang not in LANGS:
        raise ValueError("unknown language")
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as work:
        result = outcome(task, lang, text, inputs, Path(work), feedback)
    return {**result, "seconds": time.monotonic() - start}


def check(task, lang, text):
    """Return no result of a case outside the public task."""
    inputs = [tuple(xs) for xs, _ in task["examples"]]
    result = evaluate(task, lang, text, inputs, feedback=True)
    if result["stage"] == "executed":
        values = result.pop("outputs")
        errors = []
        for (xs, want), got in zip(task["examples"], values, strict=True):
            if want != got or type(want) is not type(got):
                errors.append(f"{xs} expected {want!r}, got {got!r}")
        result.update(stage="example" if errors else "passed", detail=message(". ".join(errors)))
    return result
