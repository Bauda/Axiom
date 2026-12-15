"""Strict prefix decoding with typed holes, contextual literals and fixed arities."""

import re
from dataclasses import dataclass

from .core import (
    ARITY,
    BITS,
    BOUNDS,
    LOGIC,
    ORDER,
    RESERVED,
    TRUE,
    TYPES,
    Definition,
    Expr,
    Fault,
)

MAX_BYTES = 65536
MAX_NODES = 1024
MAX_DEPTH = 64
MAX_ARGS = 32


@dataclass(slots=True)
class Raw:
    token: str
    children: tuple["Raw", ...]
    index: int
    hint: str | None


def identifier(value, at):
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]{0,62}", value) or value in RESERVED:
        raise Fault("bad_name", at, name=value[:64])
    return value


def scalar(value, at):
    if value not in TYPES:
        raise Fault("bad_type", at, actual=value[:64], expected=TYPES)
    return value


class Reader:
    def __init__(self, source: str, params=()):
        if len(source) > MAX_BYTES or len(source.encode()) > MAX_BYTES:
            raise Fault("limit", resource="source")
        self.tokens = source.split()
        self.pos = self.count = 0
        self.params = dict(params)

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ""

    def take(self, expected=None):
        value = self.peek()
        if not value:
            raise Fault("truncated", token=self.pos, expected=expected or "expression")
        if expected and value != expected:
            raise Fault("syntax", token=self.pos, expected=expected, actual=value[:64])
        self.pos += 1
        return value

    def end(self):
        if self.peek():
            raise Fault("extra_input", token=self.pos, actual=self.peek()[:64])

    def raw(self, scope: str, depth=0):
        self.count += 1
        if depth > MAX_DEPTH or self.count > MAX_NODES:
            raise Fault("limit", scope, resource="expression")
        index, op = self.pos, self.take()
        children = tuple(self.raw(scope, depth + 1) for _ in range(ARITY.get(op, 0)))
        if op in self.params:
            hint = self.params[op]
        elif op in (*ORDER, *LOGIC, "eq", "ne", "not", "true", "false"):
            hint = "bool"
        elif op.startswith("to_") and op in ARITY:
            hint = op[3:]
        elif op == "int":
            if scope == "body":
                raise Fault("proof_only", scope, token=index)
            hint = "int"
        elif op in ARITY:
            operands = children[1:] if op == "if" else children
            hint = next((a.hint for a in operands if a.hint), None)
        elif op == "?":
            if scope != "body":
                raise Fault("hole_in_contract", scope, token=index)
            hint = None
        elif len(op) <= 21 and re.fullmatch(r"0|-?[1-9][0-9]*", op):
            hint = None
        else:
            raise Fault("unbound", scope, name=op[:64], token=index)
        return Raw(op, children, index, hint)

    def resolve(self, node: Raw, ty: str, at: str):
        op, args, index = node.token, node.children, node.index
        if node.hint and ty != node.hint:
            raise Fault("type", at, expected=ty, actual=node.hint, token=index)
        if op in self.params:
            return Expr("var", ty, value=tuple(self.params).index(op))
        if op in ("true", "false"):
            return Expr("lit", "bool", value=op == "true")
        if op == "?":
            return Expr("?", ty)
        if not args:
            value = int(op)
            if ty == "bool":
                raise Fault("type", at, expected=ty, actual="number", token=index)
            if ty in BOUNDS and not BOUNDS[ty][0] <= value <= BOUNDS[ty][1]:
                raise Fault("literal_range", at, type=ty, value=value)
            return Expr("lit", ty, value=value)
        if op == "if":
            need = ("bool", ty, ty)
        elif op in LOGIC or op == "not":
            need = ("bool",) * len(args)
        elif op in (*ORDER, "eq", "ne"):
            base = args[0].hint or args[1].hint or "i64"
            if base == "bool" and op in ORDER:
                raise Fault("type", at, expected="number", actual="bool", token=index)
            need = (base, base)
        elif op in BITS:
            if ty not in ("u8", "u32"):
                raise Fault("type", at, expected="unsigned", actual=ty, token=index)
            need = (ty, ty)
        elif op == "int" or op.startswith("to_"):
            base = args[0].hint or "i64"
            if base not in BOUNDS and not (base == "int" and op.startswith("to_")):
                raise Fault(
                    "type",
                    at,
                    expected="machine integer" if op == "int" else "integer",
                    actual=base,
                    token=index,
                )
            need = (base,)
        else:
            if ty == "bool":
                raise Fault("type", at, expected="number", actual="bool", token=index)
            need = (ty, ty)
        return Expr(
            op,
            ty,
            tuple(
                self.resolve(a, t, f"{at}/{i}")
                for i, (a, t) in enumerate(zip(args, need, strict=True))
            ),
        )

    def expression(self, scope, ty):
        return self.resolve(self.raw(scope), ty, scope)


def parse_expr(source, params, ty):
    reader = Reader(source, params)
    expr = reader.expression("body", ty)
    reader.end()
    return expr


def parse(source: str) -> Definition:
    r = Reader(source)
    r.take("def")
    name = identifier(r.take(), "def")
    while r.peek() != "->":
        entry = r.take()
        key, sep, value = entry.partition(":")
        if not sep:
            raise Fault("syntax", "def", expected="name:type")
        identifier(key, "def")
        if key in r.params:
            raise Fault("duplicate", "def", name=key)
        if len(r.params) >= MAX_ARGS:
            raise Fault("limit", "def", resource="parameters")
        r.params[key] = scalar(value, "def")
    r.take("->")
    ty = scalar(r.take(), "def")
    r.take("effects")
    if (effects := r.take()) != "pure":
        raise Fault("effect", "effects", allowed=["pure"], actual=effects[:64])
    pre, post = TRUE, TRUE
    if r.peek() == "pre":
        r.take()
        pre = r.expression("pre", "bool")
    if r.peek() == "post":
        r.take()
        r.params["result"] = ty
        post = r.expression("post", "bool")
        del r.params["result"]
    r.take("body")
    body = r.expression("body", ty)
    r.end()
    return Definition(name, tuple(r.params.items()), ty, pre, post, body)
