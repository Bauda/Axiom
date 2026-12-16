"""A small input language for explicit, typed calls inside a closed module."""

import re

from .components import Term
from .core import Fault
from .modules import MAX_CALLS

MAX_TEXT = 4096
TOKENS = re.compile(r"[A-Za-z_][A-Za-z_0-9.]*|[(),]|[^ \t\r\n]")


def display(t):
    if t.args is None:
        return t.name
    return t.name + "(" + ", ".join(display(c) for c in t.args) + ")"


def read(text, goal, module, excluded):
    if type(text) is not str or len(text) > MAX_TEXT:
        raise Fault("limit", resource="call expression")
    tokens = TOKENS.findall(text)
    pos = calls = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else ""

    def take(expected):
        nonlocal pos
        if peek() != expected:
            raise Fault("syntax", "call", token=pos, expected=expected, actual=peek()[:64])
        pos += 1

    def visit(ty):
        nonlocal pos, calls
        name = peek()
        if not name:
            raise Fault("truncated", "call", token=pos, expected=ty)
        pos += 1
        if peek() != "(":
            if name not in goal.names:
                raise Fault("unbound", "call", name=name[:64], token=pos - 1)
            index = goal.names.index(name)
            if goal.types[index] != ty:
                raise Fault("type", name, expected=ty, actual=goal.types[index])
            return Term(name, None, ty, (), (index,), False)
        if name in excluded:
            raise Fault("cycle", name)
        if name not in module.units:
            raise Fault("unknown_binding", name[:255])
        calls += 1
        if calls > MAX_CALLS:
            raise Fault("limit", resource="call occurrences")
        signature = module.units[name].signature
        if signature.ret != ty:
            raise Fault("type", name, expected=ty, actual=signature.ret)
        take("(")
        kids = []
        for n, arg in enumerate(signature.types):
            if n:
                take(",")
            kids.append(visit(arg))
        take(")")
        return Term(name, tuple(kids), ty, (), (name, *(k.key for k in kids)), False)

    answer = visit(goal.ret)
    if pos != len(tokens):
        raise Fault("extra_input", "call", token=pos, actual=peek()[:64])
    return answer
