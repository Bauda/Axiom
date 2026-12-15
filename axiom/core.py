"""Closed scalar core. Source names are kept out of the semantic encoding."""

import hashlib
import json
from dataclasses import dataclass, replace

BOUNDS = {
    "u8": (0, 255),
    "u32": (0, 2**32 - 1),
    "i64": (-(2**63), 2**63 - 1),
}
TYPES = (*BOUNDS, "bool")
ARITH = ("add", "sub", "mul", "div", "mod", "min", "max")
BITS = ("band", "bor", "bxor", "shl", "shr")
ORDER = ("lt", "le", "gt", "ge")
LOGIC = ("and", "or")
ARITY = {
    **dict.fromkeys((*ARITH, *BITS, *ORDER, *LOGIC, "eq", "ne"), 2),
    "if": 3,
    "not": 1,
    "int": 1,
    **{f"to_{t}": 1 for t in BOUNDS},
}
RESERVED = {
    *ARITY,
    *TYPES,
    "def",
    "effects",
    "pure",
    "pre",
    "post",
    "body",
    "true",
    "false",
    "result",
}


class Fault(Exception):
    """Stable transport-neutral failure. Never interpret a diagnostic as evidence."""

    def __init__(self, code: str, at: str = "", **info):
        self.code, self.at, self.info = code, at, info
        super().__init__(code, at, info)

    def json(self):
        return {"code": self.code, **({"at": self.at} if self.at else {}), **self.info}


def digest(tag: str, value) -> str:
    payload = json.dumps(value, separators=(",", ":"), sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(f"axiom/1/{tag}\0{payload}".encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Expr:
    op: str
    ty: str
    args: tuple["Expr", ...] = ()
    value: int | bool | None = None

    def key(self):
        return [self.op, self.ty, self.value, [a.key() for a in self.args]]

    def text(self, names: tuple[str, ...]) -> str:
        if self.op == "var":
            return names[self.value]
        if self.op == "lit":
            return str(self.value).lower()
        return " ".join([self.op, *(a.text(names) for a in self.args)])

    def walk(self, path="body"):
        yield path, self
        for i, a in enumerate(self.args):
            yield from a.walk(f"{path}/{i}")


TRUE = Expr("lit", "bool", value=True)


@dataclass(frozen=True, slots=True)
class Definition:
    name: str
    params: tuple[tuple[str, str], ...]
    ret: str
    pre: Expr
    post: Expr
    body: Expr

    @property
    def names(self):
        return tuple(name for name, _ in self.params)

    @property
    def types(self):
        return tuple(ty for _, ty in self.params)

    @property
    def holes(self):
        return [{"at": p, "type": a.ty} for p, a in self.body.walk() if a.op == "?"]

    @property
    def interface(self) -> str:
        return digest("interface", [self.types, self.ret, [], self.pre.key(), self.post.key()])

    @property
    def identity(self) -> str:
        return digest("definition", [self.interface, self.body.key()])

    def source(self) -> str:
        formals = "".join(f" {n}:{t}" for n, t in self.params)
        return (
            f"def {self.name}{formals} -> {self.ret}\neffects pure\n"
            f"pre {self.pre.text(self.names)}\npost {self.post.text((*self.names, 'result'))}\n"
            f"body {self.body.text(self.names)}\n"
        )

    def put(self, expression: str):
        from .parse import parse_expr

        return replace(self, body=parse_expr(expression, self.params, self.ret))
