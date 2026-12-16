"""Protocol 1. Transport-neutral, scoped, single-writer transactions over snapshots."""

import json
import secrets
import sqlite3
from dataclasses import replace

from . import VERSION
from .core import ARITH, BITS, LOGIC, ORDER, TYPES, Fault
from .evaluate import run
from .parse import parse, parse_expr
from .store import Store, binding
from .verify import verify

PROTOCOL = 1
MAX_LINE = 131072
MAX_REPLY = 262144
WRITES = frozenset(("begin", "commit", "patch", "abort", "guide"))
# Required and optional fields. Shared by validation and documentation.
OPERATIONS = {
    "hello": ((), ()),
    "guide": (("ref",), ("text", "preview")),
    "docs": ((), ("action", "query", "since", "type", "offset", "limit", "version")),
    "begin": ((), ("revision",)),
    "abort": ((), ()),
    "commit": ((), ()),
    "context": (("ref",), ()),
    "source": (("ref",), ()),
    "choices": (("ref",), ("path",)),
    "holes": (("ref",), ()),
    "search": ((), ("query", "returns", "types", "offset", "limit")),
    "patch": (("ref", "mode"), ("text", "path", "from")),
    "check": (("ref",), ()),
    "verify": (("ref",), ("full",)),
    "run": (("ref", "args"), ()),
    "compare": (("ref",), ("except",)),
}
MODES = ("prefix", "infix", "math", "function", "delta", "solve", "reuse")
KINDS = {
    "budget": int,
    "revision": int,
    "offset": int,
    "limit": int,
    "full": bool,
    "preview": bool,
    "args": list,
    "types": list,
}


def protocol():
    """Generate structural validation rules from the same command inventory."""

    def field(name):
        ty = KINDS.get(name, str)
        item = {"type": {int: "integer", str: "string", bool: "boolean", list: "array"}[ty]}
        if name == "mode":
            item["enum"] = list(MODES)
        if name == "budget":
            item.update(minimum=256, maximum=MAX_REPLY)
        if name == "returns":
            item["enum"] = list(TYPES)
        if name == "types":
            item["items"] = {"enum": list(TYPES)}
        if name == "args":
            item["items"] = {"type": ["boolean", "integer"]}
        return item

    alternatives = []
    for op, (required, optional) in OPERATIONS.items():
        fields = (*required, *optional)
        if op not in WRITES:
            fields = (*fields, "budget")
        properties = {"op": {"const": op}, **{key: field(key) for key in fields}}
        schema = {
            "type": "object",
            "properties": properties,
            "required": ["op", *required],
            "additionalProperties": False,
        }
        if op == "patch":

            def variant(modes, must, deny):
                return {
                    "properties": {"mode": {"enum": modes}, **{key: False for key in deny}},
                    "required": must,
                }

            schema["oneOf"] = [
                variant(["solve"], [], ["text", "path", "from"]),
                variant(["reuse"], ["from"], ["text", "path"]),
                variant(["prefix"], ["text"], ["from"]),
                variant(
                    [m for m in MODES if m not in ("solve", "reuse", "prefix")],
                    ["text"],
                    ["path", "from"],
                ),
            ]
        alternatives.append(schema)
    return {
        "protocol": PROTOCOL,
        "compiler": VERSION,
        "max_line": MAX_LINE,
        "max_reply": MAX_REPLY,
        "request": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "oneOf": alternatives,
        },
    }


def encoded(v):
    return json.dumps(v, separators=(",", ":"), sort_keys=True, ensure_ascii=True, allow_nan=False)


def validate(req):
    if type(req) is not dict or type(req.get("op")) is not str:
        raise Fault("request", expected="one operation")
    op = req["op"]
    if op not in OPERATIONS:
        raise Fault("operation", allowed=list(OPERATIONS))
    required, optional = OPERATIONS[op]
    missing = sorted(set(required) - req.keys())
    extra = sorted(req.keys() - set(required + optional + ("op", "budget")))
    if missing or extra:
        raise Fault("request", missing=missing, extra=[str(k)[:64] for k in extra[:6]])
    for k, v in req.items():
        if type(v) is not KINDS.get(k, str):
            raise Fault("request", k, expected=KINDS.get(k, str).__name__)
    if not 256 <= req.get("budget", 4096) <= MAX_REPLY:
        raise Fault("limit", resource="budget", minimum=256, maximum=MAX_REPLY)
    if "budget" in req and op in WRITES:
        raise Fault("request", "budget", reason="read operations only")
    if len(encoded(req)) > MAX_LINE:
        raise Fault("limit", resource="request")
    return op


def error(e):
    data = e.json()
    detail = data.get("detail")
    if isinstance(detail, dict):
        data["detail"] = compact(detail)
        data.pop("prior", None)
    return {"status": "error", **data}


def compact(proof):
    keys = (
        "status",
        "code",
        "at",
        "op",
        "type",
        "witness",
        "replayed",
        "result",
        "alternatives",
        "side",
        "before",
        "after",
        "solver_calls",
        "ms",
        "scope",
        "mode",
        "except",
    )
    data = {k: proof[k] for k in keys if k in proof}
    if isinstance(proof.get("detail"), dict):
        data["detail"] = compact(proof["detail"])
    return data


def node(d, path):
    for p, e in d.body.walk():
        if p == path:
            return e
    raise Fault("node", "path")


def edit_at(d, path, text):
    target = node(d, path)
    value = parse_expr(text, d.params, target.ty)

    def visit(e, at):
        if at == path:
            return value
        return replace(e, args=tuple(visit(a, f"{at}/{i}") for i, a in enumerate(e.args)))

    return replace(d, body=visit(d.body, "body"))


def options(d, path):
    t = node(d, path).ty
    ops = ["if"]
    if t == "bool":
        ops.extend(["not", *LOGIC, "eq", "ne", *ORDER])
    else:
        ops.extend([*ARITH, "to_" + t])
        if t in ("u8", "u32"):
            ops.extend(BITS)
    return {
        "type": t,
        "values": [n for n, ty in d.params if ty == t],
        "literals": ["true", "false"] if t == "bool" else ["0", "1"],
        "operators": ops,
        "status": "syntactic",
        "requires": "check then verify",
    }


class Session:
    def __init__(self, store, *, read=(), edit=()):
        self.store = store
        self.editable = frozenset(map(binding, edit))
        self.allowed = frozenset(map(binding, read)) | self.editable
        if len(self.allowed) > 128:
            raise Fault("limit", resource="grants")
        self.nonce = secrets.token_hex(5)
        self.serial = 0
        self.reset()

    def reset(self):
        self.base = None
        self.pinned = {}
        self.drafts = {}
        self.refs = {}
        self.names = {}
        self.focus = {}

    def fresh(self, name):
        self.serial += 1
        if name in self.refs:
            del self.names[self.refs[name]]
            self.focus.pop(self.refs[name], None)
        ref = f"@{self.nonce}.{self.serial}"
        self.refs[name] = ref
        self.names[ref] = name
        return ref

    def resolve(self, ref):
        if ref not in self.names:
            raise Fault("stale_ref", hint="use the latest ref from begin, search or patch")
        return self.names[ref]

    def header(self, name):
        d = self.drafts[name]
        return {
            "name": name,
            "ref": self.refs[name],
            "returns": d.ret,
            "editable": name in self.editable,
        }

    def begin(self, revision):
        if self.base is not None:
            raise Fault("active_session")
        snap = self.store.head()
        if revision is not None and revision != snap.revision:
            raise Fault("conflict", revision=snap.revision)
        snapshots = {n: self.store.read(snap, n) for n in sorted(self.allowed)}
        self.base = snap
        self.pinned = snapshots
        self.drafts = dict(snapshots)
        for n in snapshots:
            self.fresh(n)
        return {
            "status": "editing",
            "base": snap.revision,
            "bindings": [self.header(n) for n in self.drafts],
        }

    def commit(self):
        changed = {n: d for n, d in self.drafts.items() if d != self.pinned[n]}
        if changed.keys() - self.editable:
            raise Fault("permission")
        try:
            head = self.store.publish(self.base, changed, reads=self.allowed)
        except Fault as e:
            if e.code == "conflict":
                self.reset()
            raise
        self.reset()
        return {"status": "committed", "revision": head.revision, "changed": sorted(changed)}

    def search(self, req):
        query = req.get("query", "").casefold()
        returns = req.get("returns")
        types = req.get("types")
        limit, offset = req.get("limit", 10), req.get("offset", 0)
        if not 1 <= limit <= 32 or not 0 <= offset <= 128:
            raise Fault("limit", resource="page")
        if (returns is not None and returns not in TYPES) or (
            types is not None and any(t not in TYPES for t in types)
        ):
            raise Fault("bad_type", expected=TYPES)
        hits = []
        for n, d in self.drafts.items():
            if (returns is not None and d.ret != returns) or (
                types is not None and list(d.types) != types
            ):
                continue
            if query not in " ".join((n, *d.names)).casefold():
                continue
            hits.append({**self.header(n), "types": d.types, "effects": []})
        stop = offset + limit
        return {
            "matches": hits[offset:stop],
            "total": len(hits),
            "next": stop if stop < len(hits) else None,
        }

    def stage(self, name, req):
        if name not in self.editable:
            raise Fault("permission", name)
        d = self.drafts[name]
        mode = req["mode"]
        if mode not in MODES:
            raise Fault("edit_mode", allowed=MODES)
        has = {k for k in ("path", "text", "from") if k in req}
        want = set() if mode == "solve" else {"from"} if mode == "reuse" else {"text"}
        if has != want and not (mode == "prefix" and has == {"text", "path"}):
            raise Fault("request", "patch", expected=sorted(want))
        text = req.get("text")
        status = "typed"
        if mode == "prefix":
            proposal = edit_at(d, req.get("path", "body"), text)
        elif mode == "infix":
            from .projection import infix

            proposal = infix(d, text)
        elif mode == "math":
            from .projection import exact

            proposal, _ = exact(d, text)
            status = "proved"
        elif mode in ("function", "delta"):
            from .familiar import revise

            proposal, _ = revise(self.pinned[name], text, delta=mode == "delta")
            status = "proved"
        elif mode == "solve":
            from .synthesis import solve

            result = solve(d.put("?"))
            if result["status"] != "proved":
                return {**compact(result), "unchanged": True}
            proposal = parse(result["source"])
            status = "proved"
        else:
            other = self.drafts[self.resolve(req["from"])]
            if (other.types, other.ret) != (d.types, d.ret):
                raise Fault("incompatible", expected=[d.types, d.ret])
            proposal = replace(d, body=other.body)
            result = verify(proposal)
            if result["status"] != "proved":
                return {**compact(result), "unchanged": True}
            status = "proved"
        if replace(proposal, body=d.body) != d or parse(proposal.source()) != proposal:
            raise Fault("invalid_definition", name)
        self.drafts[name] = proposal
        self.fresh(name)
        return {
            **self.header(name),
            "status": "draft" if proposal.holes else status,
            "holes": len(proposal.holes),
            "changed": proposal != self.pinned[name],
        }

    def dispatch(self, op, req):
        if op == "hello":
            return {
                "protocol": PROTOCOL,
                "compiler": VERSION,
                "operations": list(OPERATIONS),
                "modes": MODES,
                "hint": "begin, context, patch, verify, commit. Replace ref after patch.",
            }
        if op == "docs":
            from .reference import lookup

            return lookup(**{k: v for k, v in req.items() if k != "op"})
        if op == "begin":
            return self.begin(req.get("revision"))
        if self.base is None:
            raise Fault("no_session", hint="begin")
        if op == "abort":
            self.reset()
            return {"status": "aborted"}
        if op == "commit":
            return self.commit()
        if op == "search":
            return self.search(req)
        name = self.resolve(req["ref"])
        d = self.drafts[name]
        if op == "guide":
            from .guide import guide

            return guide(self, name, req)
        if op == "context":
            return {
                **self.header(name),
                "base": self.base.revision,
                "params": d.params,
                "effects": [],
                "pre": d.pre.text(d.names),
                "post": d.post.text((*d.names, "result")),
                "body": d.body.text(d.names),
                "holes": d.holes,
                "callers": [],
            }
        if op == "source":
            return {"source": d.source()}
        if op == "choices":
            return options(d, req.get("path", "body"))
        if op == "holes":
            return {"holes": d.holes}
        if op == "patch":
            return self.stage(name, req)
        if op == "check":
            return {"status": "draft" if d.holes else "typed", "holes": d.holes}
        if op == "verify":
            result = verify(d)
            return result if req.get("full") else compact(result)
        if op == "run":
            return {"status": "tested", "result": run(d, tuple(req["args"]))}
        if op == "compare":
            from .relate import compare

            return compact(compare(self.pinned[name], d, req.get("except", "false")))
        raise Fault("operation")

    def request(self, req):
        try:
            op = validate(req)
            result = self.dispatch(op, req)
            limit = MAX_REPLY if op in WRITES else req.get("budget", 4096)
            size = len(encoded(result))
            if size > limit:
                raise Fault(
                    "context_overflow",
                    required_bytes=size,
                    maximum=MAX_REPLY,
                    hint="raise budget or request a smaller page",
                )
            return result
        except Fault as e:
            return error(e)
        except (UnicodeError, RecursionError, ValueError):
            return {"status": "error", "code": "request"}
        except sqlite3.Error:
            return {"status": "error", "code": "storage"}


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def decode(line):
    if len(line) > MAX_LINE:
        raise Fault("limit", resource="request")
    try:
        return json.loads(line.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as e:
        raise Fault("request") from e


def serve(args, stream, out):
    if not args or len(args) % 2 == 0:
        raise Fault("usage", expected="session DB [--edit NAME | --read NAME]...")
    modes = {"--read": set(), "--edit": set()}
    for mode, name in zip(args[1::2], args[2::2], strict=True):
        if mode not in modes:
            raise Fault("usage", expected=list(modes))
        modes[mode].add(name)
    with Store(args[0]) as store:
        service = Session(store, read=modes["--read"], edit=modes["--edit"])
        while line := stream.readline(MAX_LINE + 1):
            try:
                if len(line) > MAX_LINE:
                    while line and not line.endswith(b"\n"):
                        line = stream.readline(MAX_LINE + 1)
                    raise Fault("limit", resource="request")
                reply = service.request(decode(line))
            except Fault as e:
                reply = error(e)
            print(encoded(reply), file=out, flush=True)
    return 0
