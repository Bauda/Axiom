"""One owner-selected module body. Each accepted revision closes all proof assumptions."""

import copy
import json
import os
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

from .core import Fault, digest
from .modular import Engine
from .modules import MAX_MODULE_BYTES, callers, expression, relink, resolve
from .parse import parse
from .projection import project as checked_form
from .projection import read_infix
from .session import MAX_LINE, compact, decode, encoded, error

MAX_CHANGES = 512


def project(doc):
    data = json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    if len(data) > MAX_MODULE_BYTES:
        raise Fault("limit", resource="module bytes")
    return data


def write_new(path, data):
    """Expose a complete file in the same directory without replacing an existing name."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.link(tmp, path)
        finally:
            stream.close()
            tmp.unlink(missing_ok=True)


def changed(module, name, unit, affected, doc):
    units = {**module.units, name: unit}
    linked = relink(units, affected, module.groups, module.linked)
    return replace(
        module,
        units=MappingProxyType(units),
        linked=MappingProxyType(linked),
        identity=linked[module.entry],
        snapshot=digest("module-snapshot", [doc, linked]),
    )


def body_text(unit):
    return unit.body.text(tuple(n for n, _ in unit.scope))


def receipt(revision, action, parent, module, name, proof):
    record = dict(
        revision=revision,
        action=action,
        parent=parent,
        target=name,
        snapshot=module.snapshot,
        linked=module.identity,
        proof=proof["key"],
        body=body_text(module.calls(name)),
    )
    return {**record, "event": digest("module-event", record)}


class Editor:
    """Single-writer buffer. Never load a proof or a dependency list from a request."""

    def __init__(self, doc, name, output=None, *, timeout_ms=3000):
        self._doc = copy.deepcopy(doc)
        self._data = project(self._doc)
        self._module = resolve(self._doc)
        self._name = name
        self._affected = callers(self._module, name)
        self._engine = Engine(timeout_ms)
        self._output = output
        self._saved = False
        proof = self._engine.verify(self._module)
        if proof["status"] != "proved":
            raise Fault("unverified", "initial", detail=compact(proof))
        event = receipt(0, "open", None, self._module, name, proof)
        self._history = [(event, self._doc["bindings"][name])]

    @property
    def module(self):
        return self._module

    @property
    def revision(self):
        return len(self._history) - 1

    def document(self):
        return copy.deepcopy(self._doc)

    def _history_at(self, index):
        if type(index) is not int or not 0 <= index <= self.revision:
            raise Fault("request", expected="existing revision")
        return self._history[index]

    def _value(self, unit, body):
        source = self._doc["bindings"][self._name]
        expr = expression(body, unit.scope, unit.signature.ret)
        new = replace(unit, body=expr)
        if isinstance(source, str):
            value = new.as_scalar().source()
            # Full-source limits can be stricter than the isolated expression limit.
            if parse(value) != new.as_scalar():
                raise Fault("inconsistent")
        else:
            value = {**source, "body": body_text(new)}
        return new, value

    def _revise(self, req):
        start = time.perf_counter_ns()
        name = self._name
        old = self._module.calls(name)
        action = req["op"]
        if action == "restore":
            prior, value = self._history_at(req["revision"])
            new = replace(old, body=expression(prior["body"], old.scope, old.signature.ret))
            action = "restore-" + str(req["revision"])
        elif action == "formula":
            if type(req["text"]) is not str:
                raise Fault("request", "text", expected="checked infix")
            # Scope includes earlier results in the exact order of the let list.
            frame = replace(old.signature, params=old.scope)
            new, value = self._value(old, checked_form(frame, read_infix(req["text"]), "checked"))
        else:
            new, value = self._value(old, req["body"])
        checked = time.perf_counter_ns()
        if new == old and (
            req["op"] in ("edit", "formula") or value == self._doc["bindings"][name]
        ):
            return dict(status="unchanged", **self._history[-1][0])
        if self.revision >= MAX_CHANGES:
            raise Fault("limit", resource="module changes")
        doc = {**self._doc, "bindings": {**self._doc["bindings"], name: value}}
        data = project(doc)
        candidate = changed(self._module, name, new, self._affected, doc)
        if req["op"] == "restore" and candidate.snapshot != prior["snapshot"]:
            raise Fault("inconsistent")
        linked = time.perf_counter_ns()
        proof = self._engine.verify(candidate)
        verified = time.perf_counter_ns()
        stats = dict(
            check_ms=(checked - start) / 1e6,
            link_ms=(linked - checked) / 1e6,
            proof_ms=(verified - linked) / 1e6,
            checked=proof["checked"],
            reused=proof["reused"],
            solver_calls=proof["solver_calls"],
            relinked=len(self._affected),
        )
        if proof["status"] != "proved":
            return {**compact(proof), **stats, "revision": self.revision}
        event = receipt(
            self.revision + 1, action, self._history[-1][0]["event"], candidate, name, proof
        )
        self._history.append((event, value))
        self._doc, self._module, self._data = doc, candidate, data
        return dict(status="proved", **event, **stats)

    def _save(self):
        if self._output is None or self._saved:
            raise Fault("permission")
        rebuilt = resolve(json.loads(self._data))
        proof = Engine(self._engine.timeout_ms).verify(rebuilt)
        if proof["status"] != "proved":
            raise Fault("unverified", "rebuild", detail=compact(proof))
        if rebuilt != self._module or proof["key"] != self._history[-1][0]["proof"]:
            raise Fault("inconsistent")
        write_new(self._output, self._data)
        self._saved = True
        return dict(status="saved", bytes=len(self._data), **self._history[-1][0])

    def _apply(self, req):
        if type(req) is not dict:
            raise Fault("request")
        fields = {
            "head": set(),
            "event": {"revision"},
            "edit": {"base", "body"},
            "formula": {"base", "text"},
            "restore": {"base", "revision"},
            "save": {"base"},
        }
        op = req.get("op")
        if type(op) is not str or op not in fields or req.keys() != fields[op] | {"op"}:
            raise Fault("request")
        if op == "head":
            unit = self._module.calls(self._name)
            d = unit.signature
            return dict(
                status="ready",
                scope=unit.scope,
                ret=d.ret,
                pre=d.pre.text(d.names),
                post=d.post.text((*d.names, "result")),
                fanout=len(self._affected) - 1,
                can_save=self._output is not None and not self._saved,
                **self._history[-1][0],
            )
        if op == "event":
            return dict(status="recorded", **self._history_at(req["revision"])[0])
        if type(req["base"]) is not int or req["base"] != self.revision:
            raise Fault("conflict", revision=self.revision)
        if op == "save":
            return self._save()
        return self._revise(req)

    def request(self, req):
        try:
            return self._apply(req)
        except Fault as e:
            return error(e)
        except (ValueError, RecursionError):
            return dict(status="error", code="request")
        except OSError:
            return dict(status="error", code="io")


def edit_formula(doc, name, text, output=None):
    """One verified edit with the same revision and publication checks as a session."""
    editor = Editor(doc, name, output)
    original = editor.module.snapshot
    result = editor._apply(dict(op="formula", base=0, text=text))
    if output is not None and result["status"] in ("proved", "unchanged"):
        try:
            saved = editor._apply(dict(op="save", base=editor.revision))
        except FileExistsError as e:
            raise Fault("output_exists") from e
        result.update(saved=True, bytes=saved["bytes"])
    return {**result, "before": original}


def serve(doc, name, output, stream, out):
    editor = Editor(doc, name, output)
    while line := stream.readline(MAX_LINE + 1):
        try:
            if len(line) > MAX_LINE:
                while line and not line.endswith(b"\n"):
                    line = stream.readline(MAX_LINE + 1)
                raise Fault("limit", resource="request")
            result = editor.request(decode(line))
        except Fault as e:
            result = error(e)
        print(encoded(result), file=out, flush=True)
