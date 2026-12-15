"""Checked, finite function edits. This module only inspects syntax trees."""

import ast
import copy
import textwrap
from dataclasses import replace

from .core import Expr, Fault
from .parse import MAX_BYTES, MAX_DEPTH, MAX_NODES, Reader, parse
from .projection import BIN, BIT, project
from .synthesis import solve
from .verify import verify


def annotation(node, ty):
    if node is not None and not (
        isinstance(node, ast.Name) and node.id == ("bool" if ty == "bool" else "int")
    ):
        raise Fault("type", "signature", expected="bool" if ty == "bool" else "int")


def statements(d, text):
    if len(text) > 8192 or not text.isascii():
        raise Fault("limit", resource="function")
    try:
        tree = ast.parse(textwrap.dedent(text).strip())
    except (ValueError, SyntaxError, RecursionError) as e:
        raise Fault("syntax", "body", expected="a function or its body") from e
    if sum(1 for _ in ast.walk(tree)) > 512:
        raise Fault("limit", resource="syntax nodes")
    if len(tree.body) == 1:
        f = tree.body[0]
        if isinstance(f, ast.Expr):
            return [ast.Return(value=f.value)]
        if isinstance(f, ast.FunctionDef):
            a = f.args
            if (
                f.name != d.name
                or tuple(arg.arg for arg in a.args) != d.names
                or f.decorator_list
                or a.vararg
                or a.kwarg
                or a.posonlyargs
                or a.kwonlyargs
                or a.defaults
                or getattr(f, "type_params", None)
            ):
                raise Fault("signature", "function", expected=[d.name, *d.names])
            for arg, t in zip(a.args, d.types, strict=True):
                annotation(arg.annotation, t)
            annotation(f.returns, d.ret)
            return f.body
    return tree.body


def assignments(stmt):
    if (
        isinstance(stmt, ast.AugAssign)
        and type(stmt.op) in (*BIN, *BIT)
        and isinstance(stmt.target, ast.Name)
    ):
        name = stmt.target.id
        return [
            (name, ast.BinOp(left=ast.Name(id=name, ctx=ast.Load()), op=stmt.op, right=stmt.value))
        ]
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        target = stmt.targets[0]
        if isinstance(target, ast.Name):
            return [(target.id, stmt.value)]
        if (
            isinstance(target, ast.Tuple)
            and isinstance(stmt.value, ast.Tuple)
            and 2 <= len(target.elts) <= 16
            and len(target.elts) == len(stmt.value.elts)
            and all(isinstance(item, ast.Name) for item in target.elts)
            and len({item.id for item in target.elts}) == len(target.elts)
        ):
            return [(k.id, v) for k, v in zip(target.elts, stmt.value.elts, strict=True)]
    raise Fault("syntax", "body", construct=type(stmt).__name__)


def validate(stmts):
    ends = False
    for s in stmts:
        if ends:
            raise Fault("syntax", "body", reason="unreachable statement")
        if isinstance(s, ast.If):
            yes, no = validate(s.body), validate(s.orelse)
            ends = yes and no
        elif isinstance(s, ast.Return) and s.value is not None:
            ends = True
        else:
            assignments(s)
    return ends


class Substitute(ast.NodeTransformer):
    """Expand immutable values. Cap every use before recursively processing the result."""

    def __init__(self, env):
        self.env = env

    def visit_Name(self, node):
        return self.env.get(node.id, node)

    def apply(self, n):
        value = self.visit(copy.deepcopy(n))
        pending = [(value, 0)]
        seen = 0
        while pending:
            node, depth = pending.pop()
            seen += 1
            if seen > MAX_NODES or depth > MAX_DEPTH:
                raise Fault("limit", resource="expanded function")
            pending.extend((child, depth + 1) for child in ast.iter_child_nodes(node))
        return value


def join(*words):
    if sum(map(len, words)) + len(words) - 1 > MAX_BYTES:
        raise Fault("limit", resource="expanded contract")
    return " ".join(words)


def captured(d):
    """Preserve the width of context-dependent unsigned literals inside a post."""
    if d.ret not in ("u8", "u32") or Reader(d.body.text(d.names), d.params).raw("body").hint:
        return d.body

    def anchor(e):
        if e.op == "lit":
            # A source u8 or u32 literal is always representable in i64.
            # An explicit, value-preserving cast supplies a type hint when this
            # subtree is later printed without its original return annotation.
            return Expr("to_" + e.ty, e.ty, (replace(e, ty="i64"),))
        i = 1 if e.op == "if" else 0
        parts = list(e.args)
        parts[i] = anchor(parts[i])
        return replace(e, args=tuple(parts))

    return anchor(d.body)


def prior_call(node):
    return (
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "prior"
    )


def prior_equation(d, view, call):
    """Expand simultaneous keyword updates into guarded uses of the pinned function."""
    if call.args or "prior" in d.names:
        raise Fault("prior_call", "return", expected="keyword arguments only, no shadowing")
    if not call.keywords:
        return "true"
    actual = list(d.names)
    guards = []
    seen = set()
    for keyword in call.keywords:
        name = keyword.arg
        if name not in d.names or name in seen:
            raise Fault("prior_call", "return", expected=list(d.names), field=name)
        seen.add(name)
        i = d.names.index(name)
        ty = d.types[i]
        value = project(view, keyword.value, "logic")
        actual[i] = join("and true" if ty == "bool" else "to_" + ty, value)
        # Each supplied value must fit, including arguments unused by the callee.
        guards.append(join("eq", actual[i], actual[i]))

    def expand(node):
        if node.op == "var":
            return actual[node.value]
        if node.op == "lit":
            return node.text(())
        return join(node.op, *(expand(child) for child in node.args))

    guards.append(expand(d.pre))
    value = expand(captured(d))
    equation = join("eq result" if d.ret == "bool" else "eq int result int", value)
    for check in reversed(guards):
        equation = join("and", check, equation)
    return equation


def contract(d, text, *, delta=False):
    """Translate total or fall-through edits to a fixed relational goal over the original inputs."""
    if delta and ("previous" in d.names or d.holes):
        raise Fault("usage", expected="a complete base without a previous parameter")
    params = (*d.params, ("previous", d.ret)) if delta else d.params
    view = replace(d, params=params)
    body = statements(view, text)
    if not body:
        raise Fault("syntax", "body", expected="an edit")
    total = validate(body)
    if not total and not delta:
        raise Fault("missing_return", "body")
    budget = 192
    lhs = "result" if d.ret == "bool" else "int result"

    def returns(expr):
        if delta:
            if isinstance(expr, ast.Name) and expr.id == "previous":
                return "true"
            if prior_call(expr):
                return prior_equation(d, view, expr)
            if isinstance(expr, ast.IfExp) and any(prior_call(n) for n in ast.walk(expr)):
                return join(
                    "if",
                    project(view, expr.test, "logic", predicate=True),
                    returns(expr.body),
                    returns(expr.orelse),
                )
        if any(prior_call(n) for n in ast.walk(expr)):
            raise Fault("prior_call", "return")
        return join("eq", lhs, project(view, expr, "logic"))

    def go(todo, env):
        nonlocal budget
        budget -= 1
        if budget < 0:
            raise Fault("limit", resource="control flow")
        if not todo:
            return "true"
        stmt, *rest = todo
        sub = Substitute(env)
        if isinstance(stmt, ast.Return):
            return returns(sub.apply(stmt.value))
        if isinstance(stmt, ast.If):
            cond = project(view, sub.apply(stmt.test), "logic", predicate=True)
            yes = go(stmt.body + rest, env)
            no = go(stmt.orelse + rest, env)
            return join("if", cond, yes, no)
        updates = {}
        guards = []
        for name, value in assignments(stmt):
            if isinstance(stmt, ast.AugAssign) and name not in env and name not in view.names:
                raise Fault("unbound", "local", name=name[:64])
            if delta and name == "prior":
                raise Fault("prior_call", "local")
            if name in ("min", "max", "abs", "previous") or len(name) > 63:
                raise Fault("bad_name", "local", name=name[:64])
            # All right sides see the same old bindings, even for swaps.
            expr = sub.apply(value)
            updates[name] = expr
            guards.append(project(view, expr, "logic"))
        more = go(rest, {**env, **updates})
        for term in reversed(guards):
            # Force every reached assignment to be defined, even if its value is unused.
            more = join("and eq", term, term, more)
        return more

    try:
        relation = go(body, {})
    except RecursionError as e:
        raise Fault("limit", resource="control flow") from e
    reader = Reader(relation, (*params, ("result", d.ret)))
    post = reader.expression("post", "bool")
    reader.end()
    count = 0
    base = captured(d) if delta else None

    def bind(e, depth=0):
        nonlocal count
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            raise Fault("limit", resource="expanded contract")
        if delta and e.op == "var":
            if e.value == len(d.params):
                return bind_base(base, depth)
            if e.value == len(params):
                return replace(e, value=len(d.params))
        return replace(e, args=tuple(bind(a, depth + 1) for a in e.args))

    def bind_base(e, depth):
        nonlocal count
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            raise Fault("limit", resource="embedded base")
        for a in e.args:
            bind_base(a, depth + 1)
        return e

    goal = replace(d, post=bind(post), body=Expr("?", d.ret))
    if parse(goal.source()) != goal:
        raise Fault("projection_roundtrip", "post")
    return goal


def revise(d, text, *, delta=False, timeout_ms=3000):
    goal = contract(d, text, delta=delta)
    proposal = solve(goal, d if delta else None, timeout_ms=timeout_ms)
    if proposal["status"] != "proved":
        raise Fault("intent_unproved", detail=proposal)
    solution = parse(proposal["source"])
    if solution.interface != goal.interface:
        raise Fault("inconsistent", reason="synthesis changed intent")
    # Only replace the authorized body. The temporary relation never becomes the interface.
    result = replace(d, body=solution.body)
    proof = verify(result, timeout_ms)
    if proof["status"] != "proved":
        raise Fault("contract_unproved", detail=proof)
    return result, {"intent": proposal, "contract": proof}
