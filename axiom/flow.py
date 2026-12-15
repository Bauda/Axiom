"""Bounded row machines. TOML and familiar expressions resolve to positional typed nodes."""

import json
import keyword
import tomllib
from dataclasses import dataclass

from .core import TRUE, Definition, Expr, Fault, digest
from .parse import identifier, parse_expr
from .projection import fold, project, read_infix

MAX_FRAME = 4096
MAX_SOURCE = 131072
MAX_WORDS = 1 << 20
MAX_NODES = 8192
MAX_RULES = 32
STDIO = ("read.stdin", "write.stdout")
JOURNAL = ("read.journal", "append.journal")
METADATA = (("nbytes", "u32"), ("nchars", "u32"), ("hash32", "u32"))
RESERVED = {n for n, _ in METADATA}
Fields = tuple[tuple[str, str], ...]


def names(params):
    return tuple(n for n, _ in params)


def words(params):
    return " ".join(f"{n}:{t}" for n, t in params)


def obj(value, required, optional=(), at="flow"):
    if (
        not isinstance(value, dict)
        or not set(required) <= value.keys()
        or value.keys() - (set(required) | set(optional))
    ):
        raise Fault("flow_format", at, required=sorted(required), optional=sorted(optional))


def array(value, lo, hi, at):
    if not isinstance(value, list) or not lo <= len(value) <= hi:
        raise Fault("flow_format", at, expected=f"list length {lo}..{hi}")
    return value


def number(value, lo, hi, at):
    if type(value) is not int or not lo <= value <= hi:
        raise Fault("flow_format", at, expected=f"integer {lo}..{hi}")
    return value


def name(v, at):
    if (
        not isinstance(v, str)
        or keyword.iskeyword(v)
        or v.startswith(("out_", "new_"))
        or v in RESERVED
    ):
        raise Fault("bad_name", at)
    return identifier(v, at)


def fields(s, at, limit):
    if not isinstance(s, str) or not 1 <= len(s.split()) <= limit:
        raise Fault("flow_format", at, expected=f"1..{limit} name:type pairs")
    params = {}
    for entry in s.split():
        n, _, t = entry.partition(":")
        name(n, at)
        if n in params:
            raise Fault("duplicate", at, name=n)
        if t not in ("u32", "bool", "u8"):
            raise Fault("bad_type", at, expected=["u32", "u8", "bool"], actual=t[:64])
        params[n] = t
    return tuple(params.items())


def distinct(params, at):
    if len(set(names(params))) != len(params):
        raise Fault("duplicate", at)
    return params


def expression(text, params, ty, at):
    if not isinstance(text, str) or not text.strip():
        raise Fault("flow_format", at, expected="a checked expression")
    d = Definition("term", params, ty, TRUE, TRUE, TRUE)
    try:
        form = text[1:] if text.startswith("@") else project(d, read_infix(text), "checked")
        body = parse_expr(form, params, ty)
        if any(e.op == "?" for _, e in body.walk()):
            raise Fault("hole", "body", expected=ty)
        return body
    except Fault as e:
        raise Fault(e.code, at + ("/" + e.at if e.at else ""), **e.info) from e


def predicate(value, params, at):
    if not isinstance(value, list):
        return expression(value, params, "bool", at)
    terms = [
        expression(v, params, "bool", f"{at}/{i}").text(names(params))
        for i, v in enumerate(array(value, 1, 16, at))
    ]
    # Reparse the whole conjunction to enforce the normal core depth and node limits.
    return expression("@" + fold("and", terms), params, "bool", at)


@dataclass(frozen=True)
class Table:
    name: str
    rows: int
    key: Expr
    fields: Fields
    invariant: Expr

    def contract(self):
        return [self.name, self.rows, self.key.key(), self.fields, self.invariant.key()]


@dataclass(frozen=True)
class Rule:
    name: str
    guard: Expr
    writes: tuple[tuple[int, Expr], ...]
    emits: tuple[Expr, ...]

    def key(self):
        return [
            self.guard.key(),
            [[i, e.key()] for i, e in self.writes],
            [e.key() for e in self.emits],
        ]


@dataclass(frozen=True)
class Flow:
    name: str
    schema: int
    effects: tuple[str, ...]
    inputs: Fields
    text: int
    outputs: Fields
    requires: Expr
    tables: tuple[Table, ...]
    lets: tuple[tuple[str, Expr], ...]
    ensures: Expr
    rules: tuple[Rule, ...]
    sample: tuple

    @property
    def event(self):
        return self.inputs + (METADATA if self.text else ())

    @property
    def cells(self):
        return tuple(v for table in self.tables for v in table.fields)

    @property
    def scope(self):
        return self.event + self.cells + tuple((n, e.ty) for n, e in self.lets)

    @property
    def committed(self):
        return self.scope + tuple(("new_" + n, t) for n, t in self.cells)

    @property
    def final(self):
        return self.committed + tuple(("out_" + n, t) for n, t in self.outputs)

    @property
    def words(self):
        return sum(t.rows * len(t.fields) for t in self.tables)

    @property
    def interface(self):
        return digest(
            "flow-interface-v1",
            [
                self.schema,
                self.effects,
                self.inputs,
                self.text,
                self.outputs,
                self.requires.key(),
                [t.contract() for t in self.tables],
                [(e.ty, e.key()) for n, e in self.lets],
                self.ensures.key(),
                [[i for i, _ in r.writes] for r in self.rules],
            ],
        )

    @property
    def identity(self):
        return digest("flow-v1", [self.interface, [r.key() for r in self.rules]])

    def summary(self):
        return {
            "name": self.name,
            "id": self.identity,
            "interface": self.interface,
            "schema": self.schema,
            "inputs": self.inputs,
            "text_limit": self.text,
            "outputs": self.outputs,
            "effects": self.effects,
            "step_external_effects": [],
            "state_bytes": 4 * self.words,
            "native_step_heap_bytes": 0,
            "tables": [{"name": t.name, "rows": t.rows, "fields": t.fields} for t in self.tables],
            "frames": {r.name: [self.cells[i][0] for i, _ in r.writes] for r in self.rules},
        }

    def source(self):
        """One reparsable rendering, independent of comments and TOML layout."""

        def quote(value):
            return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")

        def term(e, params):
            return quote("@" + e.text(names(params)))

        lines = [
            "flow = 1",
            f"name = {quote(self.name)}",
            f"schema = {self.schema}",
            f"effects = {quote(self.effects)}",
            f"input = {quote(words(self.inputs))}",
            f"text = {self.text}",
            f"output = {quote(words(self.outputs))}",
            f"sample = {quote(self.sample)}",
            f"requires = {term(self.requires, self.event)}",
        ]
        lets = [f"{n}:{e.ty} = @" + e.text(names(self.scope)) for n, e in self.lets]
        lines.extend([f"let = {quote(lets)}", f"ensures = {term(self.ensures, self.final)}"])
        for t in self.tables:
            lines.extend(
                [
                    "",
                    "[[table]]",
                    f"name = {quote(t.name)}",
                    f"rows = {t.rows}",
                    f"key = {term(t.key, self.event)}",
                    f"fields = {quote(words(t.fields))}",
                    f"invariant = {term(t.invariant, t.fields)}",
                ]
            )
        for r in self.rules:
            lines.extend(
                ["", "[[rule]]", f"name = {quote(r.name)}", f"when = {term(r.guard, self.scope)}"]
            )
            for i, e in r.writes:
                lines.append(f"set.{self.cells[i][0]} = {term(e, self.scope)}")
            lines.append("emit = [" + ", ".join(term(e, self.committed) for e in r.emits) + "]")
        return "\n".join(lines) + "\n"


def read_toml(source):
    try:
        if len(source) > MAX_SOURCE or len(source.encode()) > MAX_SOURCE:
            raise Fault("limit", "flow", resource="source")
        return tomllib.loads(source)
    except (ValueError, RecursionError, OverflowError) as e:
        raise Fault("flow_format", "flow", expected="UTF-8 TOML") from e


def parse_flow(source):
    return resolve(read_toml(source))


def resolve(doc):
    obj(
        doc,
        ("flow", "name", "schema", "effects", "input", "output", "rule"),
        ("table", "requires", "ensures", "let", "text", "sample"),
    )
    number(doc["flow"], 1, 1, "flow")
    title = name(doc["name"], "flow")
    schema = number(doc["schema"], 1, 2**32 - 1, "schema")
    effects = array(doc["effects"], 0, 4, "effects")
    if not all(isinstance(v, str) for v in effects) or sorted(effects) not in [
        sorted(STDIO),
        sorted((*STDIO, *JOURNAL)),
    ]:
        raise Fault("effect", "flow", expected=[STDIO, (*STDIO, *JOURNAL)])
    effects = (*STDIO, *JOURNAL) if len(effects) > 2 else STDIO
    inputs = fields(doc["input"], "input", 16)
    out = fields(doc["output"], "output", 8)
    text = number(doc.get("text", 0), 0, MAX_FRAME, "text")
    event = inputs + (METADATA if text else ())
    default = [False if t == "bool" else 0 for n, t in inputs] + ([""] if text else [])
    sample = tuple(array(doc.get("sample", default), len(default), len(default), "sample"))
    for v, (_, ty) in zip(sample[: len(inputs)], inputs, strict=True):
        if ty == "bool":
            if type(v) is not bool:
                raise Fault("input", "sample", expected=ty)
        else:
            number(v, 0, 255 if ty == "u8" else 2**32 - 1, "sample")
    if text and (
        not isinstance(sample[-1], str)
        or len(sample[-1].encode()) > text
        or any(c in sample[-1] for c in "\t\r\n\0")
    ):
        raise Fault("input", "sample", expected="bounded text")
    requires = predicate(doc.get("requires", "True"), event, "requires")
    tables = []
    for i, raw in enumerate(array(doc.get("table", []), 0, 8, "table")):
        path = f"table/{i}"
        obj(raw, ("name", "key", "fields", "rows"), ("invariant",), path)
        alias = name(raw["name"], path)
        if any(t.name == alias for t in tables):
            raise Fault("duplicate", path, name=alias)
        table_fields = fields(raw["fields"], path, 16)
        distinct(event + tuple(p for t in tables for p in t.fields) + table_fields, path)
        rows = number(raw["rows"], 1, 65536, path)
        tables.append(
            Table(
                alias,
                rows,
                expression(raw["key"], event, "u32", path + "/key"),
                table_fields,
                predicate(raw.get("invariant", "True"), table_fields, path + "/invariant"),
            )
        )
    cells = tuple(p for t in tables for p in t.fields)
    if len(cells) > 32 or sum(t.rows * len(t.fields) for t in tables) > MAX_WORDS:
        raise Fault("limit", "flow", resource="state")
    scope = distinct(event + cells, "table")
    lets = []
    for i, s in enumerate(array(doc.get("let", []), 0, 32, "let")):
        at = f"let/{i}"
        if not isinstance(s, str):
            raise Fault("flow_format", at, expected="name:type = expression")
        lhs, _, rhs = s.partition("=")
        ((n, ty),) = fields(lhs, at, 1)
        lets.append((n, expression(rhs.strip(), scope, ty, at)))
        scope = distinct((*scope, (n, ty)), at)
    committed = scope + tuple(("new_" + n, t) for n, t in cells)
    final = committed + tuple(("out_" + n, t) for n, t in out)
    ensures = predicate(doc.get("ensures", "True"), final, "ensures")
    rules = []
    for j, raw in enumerate(array(doc["rule"], 1, MAX_RULES, "rule")):
        at = f"rule/{j}"
        obj(raw, ("name", "when", "emit"), ("set",), at)
        label = name(raw["name"], at)
        if any(r.name == label for r in rules):
            raise Fault("duplicate", at, name=label)
        guard = expression(raw["when"], scope, "bool", at + "/when")
        updates = raw.get("set", {})
        obj(updates, (), names(cells), at + "/set")
        writes = tuple(
            (i, expression(updates[n], scope, t, at + "/set/" + n))
            for i, (n, t) in enumerate(cells)
            if n in updates
        )
        emit = array(raw["emit"], len(out), len(out), at + "/emit")
        emits = tuple(
            expression(x, committed, t, at + "/emit/" + n)
            for x, (n, t) in zip(emit, out, strict=True)
        )
        rules.append(Rule(label, guard, writes, emits))
    if rules[-1].guard != TRUE:
        raise Fault("flow_format", "rule", expected="last guard True")
    flow = Flow(
        title,
        schema,
        effects,
        inputs,
        text,
        out,
        requires,
        tuple(tables),
        tuple(lets),
        ensures,
        tuple(rules),
        sample,
    )
    exprs = [
        requires,
        ensures,
        *(e for _, e in lets),
        *(e for t in tables for e in (t.key, t.invariant)),
        *(e for r in rules for e in (r.guard, *(x for _, x in r.writes), *r.emits)),
    ]
    if (
        sum(1 for e in exprs for _ in e.walk()) > MAX_NODES
        or len(flow.source().encode()) > MAX_SOURCE
    ):
        raise Fault("limit", "flow", resource="nodes or canonical bytes")
    return flow
