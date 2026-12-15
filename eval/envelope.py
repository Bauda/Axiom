"""Normalize function wrappers without looking at any tests, scores or expected answers."""

import ast
import re
import textwrap

from .conventional import unfence


def python_body(d, answer):
    s = textwrap.dedent(unfence(answer))
    try:
        tree = ast.parse(s)
    except (SyntaxError, ValueError, RecursionError):
        return s
    if len(tree.body) == 1:
        node = tree.body[0]
        if isinstance(node, ast.FunctionDef):
            a = node.args
            if (
                node.name == d.name
                and tuple(t.arg for t in a.args) == d.names
                and not (
                    node.decorator_list
                    or a.vararg
                    or a.kwarg
                    or a.posonlyargs
                    or a.kwonlyargs
                    or a.defaults
                    or getattr(node, "type_params", None)
                )
            ):
                return "\n".join(ast.unparse(stmt) for stmt in node.body)
        if isinstance(node, ast.Expr):
            return "return " + ast.unparse(node.value)
    return s


def rust_body(d, answer):
    s = unfence(answer)
    signature = r"\s*,\s*".join(rf"{name}\s*:\s*{ty}" for name, ty in d.params)
    pattern = rf"(?:pub\s+)?fn\s+{d.name}\s*\(\s*{signature}\s*,?\s*\)\s*->\s*{d.ret}\s*\{{(.*)\}}"
    m = re.fullmatch(pattern, s, re.DOTALL)
    return m[1].strip() if m else s
