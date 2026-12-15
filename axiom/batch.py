"""Finite integer sequences with explicit binary formats and bounded working storage."""

import json
from dataclasses import dataclass

from .core import Expr, Fault, digest
from .flow import (
    MAX_NODES,
    MAX_SOURCE,
    STDIO,
    array,
    expression,
    name,
    names,
    number,
    obj,
    read_toml,
)

LIMIT = 1 << 20
EFFECTS = (*STDIO, "alloc.temp")
ELEMENT = (("x", "u32"),)
STATE = (("acc", "u32"),)
FORMATS = {"u8": 1, "u16le": 2, "u16be": 2, "u32le": 4, "u32be": 4}
LOCAL = ("map", "where", "take", "unique", "scan", "reduce")
GLOBAL = ("sort", "group")
OPCODES = (*LOCAL, *GLOBAL)


def maximum(fmt):
    return (1 << (8 * FORMATS[fmt])) - 1


def params(op):
    return ELEMENT + STATE if op in ("scan", "reduce") else ELEMENT


def formula(op, text, at):
    return expression(text, params(op), "bool" if op == "where" else "u32", at)


def source(e, scope):
    return "@" + e.text(names(scope))


@dataclass(frozen=True)
class Stage:
    name: str
    op: str
    value: Expr | int | bool | str
    argument: int | None = None
    invariant: Expr | None = None

    def key(self):
        value = self.value.key() if isinstance(self.value, Expr) else self.value
        return [self.op, value, self.argument, self.invariant.key() if self.invariant else None]

    def fields(self):
        value = source(self.value, params(self.op)) if isinstance(self.value, Expr) else self.value
        properties = {"name": self.name, self.op: value}
        if self.op == "group":
            properties["groups"] = self.argument
        if self.invariant:
            properties["initial"] = self.argument
            properties["invariant"] = source(self.invariant, STATE)
        return properties


@dataclass(frozen=True)
class Batch:
    name: str
    input: str
    output: str
    limit: int
    ensures: Expr
    stages: tuple[Stage, ...]
    sample: tuple[int, ...]

    @property
    def interface(self):
        return digest(
            "batch-interface-v1",
            [EFFECTS, self.input, self.output, self.limit, self.ensures.key()],
        )

    @property
    def identity(self):
        return digest("batch-v1", [self.interface, [s.key() for s in self.stages]])

    @property
    def planes(self):
        return 2 if any(s.op in GLOBAL for s in self.stages) else 0

    @property
    def reduced(self):
        return bool(self.stages) and self.stages[-1].op == "reduce"

    def summary(self):
        return {
            "id": self.identity,
            "interface": self.interface,
            "effects": EFFECTS,
            "limits": {
                "records": self.limit,
                "input_bytes": self.limit * FORMATS[self.input],
                "output_bytes": (1 if self.reduced else self.limit) * FORMATS[self.output],
                "scratch_words": self.planes * self.limit,
                "groups": max((s.argument for s in self.stages if s.op == "group"), default=0),
            },
            "stages": [s.fields() for s in self.stages],
        }

    def source(self):
        properties = {
            "batch": 1,
            "name": self.name,
            "input": self.input,
            "output": self.output,
            "effects": EFFECTS,
            "limit": self.limit,
            "sample": self.sample,
            "ensures": source(self.ensures, ELEMENT),
        }

        def fields(values):
            return [f"{k} = {json.dumps(v)}" for k, v in values.items()]

        lines = fields(properties)
        for stage in self.stages:
            lines.extend(["", "[[stage]]", *fields(stage.fields())])
        return "\n".join(lines) + "\n"


def stage(raw, index, length):
    at = f"stage/{index}"
    obj(raw, ("name",), (*OPCODES, "initial", "invariant", "groups"), at)
    label = name(raw["name"], at)
    used = [op for op in OPCODES if op in raw]
    if len(used) != 1:
        raise Fault("batch_format", at, expected="one operation", choices=OPCODES)
    op = used[0]
    value = raw[op]
    if op in ("scan", "reduce"):
        obj(raw, ("name", op, "initial", "invariant"), at=at)
        if op == "reduce" and index + 1 != length:
            raise Fault("batch_format", at, expected="reduce as final stage")
        return Stage(
            label,
            op,
            formula(op, value, at),
            number(raw["initial"], 0, 2**32 - 1, at + "/initial"),
            expression(raw["invariant"], STATE, "bool", at + "/invariant"),
        )
    if op == "group":
        obj(raw, ("name", op, "groups"), at=at)
        return Stage(label, op, formula(op, value, at), number(raw["groups"], 1, 65536, at))
    obj(raw, ("name", op), at=at)
    if op in ("map", "where"):
        value = formula(op, value, at)
    elif op == "take":
        value = number(value, 1, LIMIT, at)
    elif op == "unique" and value is not True:
        raise Fault("batch_format", at, expected="unique = true")
    elif op == "sort" and value not in ("asc", "desc"):
        raise Fault("batch_format", at, expected="asc or desc")
    return Stage(label, op, value)


def resolve(doc):
    obj(
        doc,
        ("batch", "name", "input", "output", "effects", "limit", "ensures", "sample"),
        ("stage",),
        "batch",
    )
    number(doc["batch"], 1, 1, "batch")
    title = name(doc["name"], "batch")
    for field in ("input", "output"):
        if not isinstance(doc[field], str) or doc[field] not in FORMATS:
            raise Fault("batch_format", field, expected=tuple(FORMATS))
    effects = array(doc["effects"], 0, 4, "effects")
    if not all(isinstance(e, str) for e in effects) or sorted(effects) != sorted(EFFECTS):
        raise Fault("effect", "batch", expected=EFFECTS)
    limit = number(doc["limit"], 1, LIMIT, "limit")
    sample = tuple(
        number(x, 0, maximum(doc["input"]), "sample")
        for x in array(doc["sample"], 1, min(64, limit), "sample")
    )
    ensures = expression(doc["ensures"], ELEMENT, "bool", "ensures")
    stages = array(doc.get("stage", []), 0, 32, "stage")
    parts = tuple(stage(s, i, len(stages)) for i, s in enumerate(stages))
    if len({s.name for s in parts}) < len(parts):
        raise Fault("duplicate", "stage")
    batch = Batch(title, doc["input"], doc["output"], limit, ensures, parts, sample)
    exprs = [ensures, *(e for s in parts for e in (s.value, s.invariant) if isinstance(e, Expr))]
    if (
        sum(1 for e in exprs for _ in e.walk()) > MAX_NODES
        or len(batch.source().encode()) > MAX_SOURCE
    ):
        raise Fault("limit", "batch", resource="nodes or canonical bytes")
    return batch


def parse_batch(text):
    try:
        return resolve(read_toml(text))
    except Fault as e:
        if e.code == "flow_format" or e.at == "flow":
            code = "batch_format" if e.code == "flow_format" else e.code
            raise Fault(code, "batch" if e.at == "flow" else e.at, **e.info) from e
        raise
