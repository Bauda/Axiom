"""Example-guided composition. A menu is advice. Only an explicit edit can save."""

import json

from .call_expr import display, read
from .components import render
from .compose import MAX_BINDINGS, MAX_PROPOSALS, Search, amended, public
from .core import BOUNDS, Fault
from .evaluate import evaluate, inputs
from .modular import Engine
from .modules import execute, resolve, signatures
from .questions import MAX_OPTIONS, initial, interview
from .revision import project, write_new
from .store import binding
from .synthesis import accepts


def samples(goal, doc):
    if type(doc) is not dict or set(doc) != {"examples"}:
        raise Fault("example_conflict", expected="examples")
    rows = doc["examples"]
    if type(rows) is not list or not 1 <= len(rows) <= 8:
        raise Fault("example_conflict", expected="one to eight examples")
    result = {}
    for i, row in enumerate(rows):
        if type(row) is not list or len(row) != 2 or type(row[0]) is not list:
            raise Fault("example_conflict", str(i), expected="[arguments, result]")
        xs, y = tuple(row[0]), row[1]
        inputs(goal, xs)
        valid = (
            type(y) is bool
            if goal.ret == "bool"
            else type(y) is int and BOUNDS[goal.ret][0] <= y <= BOUNDS[goal.ret][1]
        )
        if not valid:
            raise Fault("input", f"examples/{i}/result", expected=goal.ret)
        if xs in result:
            raise Fault("duplicate", f"examples/{i}")
        if not evaluate(goal.pre, xs, "pre") or not accepts(goal, xs, y):
            raise Fault("example_conflict", str(i), expected="legal call and permitted result")
        result[xs] = y
    return result


def gap(doc, name):
    """Preserve the signature, including names. A replacement needs a valid original."""
    binding(name)
    project(doc)
    headers = signatures(doc)
    if len(headers) > MAX_BINDINGS:
        raise Fault("limit", resource="composition bindings")
    if name not in headers:
        raise Fault("unknown_binding", name)
    value = doc["bindings"][name]
    if (isinstance(value, str) and headers[name].body.op == "?") or (
        isinstance(value, dict) and value["body"] == "?"
    ):
        return doc, None
    original = resolve(doc)
    if original.units[name].tail:
        raise Fault("usage", expected="non-tail target")
    return amended(doc, name, headers[name].put("?").source()), original


class Wiring(Search):
    def __init__(self, doc, name, examples, expression, method, timeout_ms):
        draft, self.original = gap(doc, name)
        super().__init__(draft, name, timeout_ms, "hybrid")
        self.examples = {} if examples is None else samples(self.goal, examples)
        self.expression = expression
        self.method = method
        self.engine = Engine(timeout_ms)

    def checked(self, term):
        replacement = render(self.goal, term)
        patch = amended(self.doc, self.name, replacement)
        module = resolve(json.loads(project(patch)))
        if module.units[self.name].signature.interface != self.goal.interface:
            raise Fault("roundtrip", "signature")
        proof = self.engine.verify(module, deadline=self.deadline)
        self.proof_calls += proof["solver_calls"]
        return module, replacement, public(proof)

    def replay(self, module):
        for i, (xs, y) in enumerate(self.examples.items()):
            observed = execute(module, xs, self.name)
            if type(observed) is not type(y) or observed != y:
                return dict(
                    status="refuted",
                    code="example_conflict",
                    at=str(i),
                    replayed=True,
                    args=xs,
                    expected=y,
                    actual=observed,
                )
        return None

    def apply(self):
        term = read(self.expression, self.goal, self.module, self.excluded)
        module, replacement, proof = self.checked(term)
        if proof["status"] != "proved":
            return {**proof, "phase": "full"}
        conflict = self.replay(module)
        if conflict:
            return conflict
        self.remaining()
        return dict(
            status="proved",
            scope="declared contracts",
            tested=len(self.examples),
            replacement=replacement,
            expression=display(term),
            snapshot=module.snapshot,
            linked=module.identity,
            proof=proof,
        )

    def menu(self, approved, stop):
        if not approved:
            return dict(status="unknown", code="search_exhausted", stop=stop)
        points = [
            xs
            for i, xs in enumerate(self.space.tests)
            if xs not in self.examples and i not in self.space.overrides
        ]
        options, predictions = [], []
        for i, (expression, m) in enumerate(approved, 1):
            values = tuple(execute(m, xs, self.name) for xs in points)
            options.append(dict(choice=i, expression=expression, snapshot=m.snapshot))
            predictions.append(values)
        decision = interview(points, predictions)
        self.remaining()
        return dict(
            status="suggested",
            scope="declared contracts",
            tested=len(self.examples),
            probes=len(points),
            options=options,
            decision=decision,
            stop=stop,
        )

    def propose(self):
        issue = self.prepare_library()
        if issue:
            return issue
        self.space.tests.extend(
            initial(self.goal, self.space.api, tuple(self.examples), self.method)
        )
        approved, seen = [], set()
        labels = tuple(self.examples.values())
        while True:
            terms = self.space.matching(labels)
            while True:
                try:
                    term = next(terms)
                except StopIteration:
                    return self.menu(approved, "exhausted")
                except Fault as e:
                    if e.code != "limit":
                        raise
                    return self.menu(approved, e.info["resource"])
                if term.key in seen:
                    continue
                if len(seen) >= MAX_PROPOSALS:
                    return self.menu(approved, "candidates")
                seen.add(term.key)
                self.stats["proposals"] += 1
                try:
                    m, _, proof = self.checked(term)
                except Fault as err:
                    if err.code != "limit":
                        raise
                    continue
                if proof["status"] != "proved":
                    if proof.get("binding") != self.name or "detail" not in proof:
                        return {**proof, "phase": "full"}
                    split = self.refine(m, proof["detail"])
                    if split is None:
                        return {**proof, "phase": "full"}
                    if split:
                        break
                    continue
                if self.replay(m):
                    raise Fault("replay_mismatch", "labels")
                points = [
                    (xs, term.outputs[i])
                    for i, xs in enumerate(self.space.tests)
                    if i not in self.space.overrides
                ]
                if any(execute(m, xs, self.name) != y for xs, y in points):
                    raise Fault("replay_mismatch", "predictions")
                if any(
                    all(execute(prev, xs, self.name) == y for xs, y in points)
                    for _, prev in approved
                ):
                    continue
                approved.append((display(term), m))
                if len(approved) == MAX_OPTIONS:
                    return self.menu(approved, "choices")
                if len(points) == len(labels):
                    return self.menu(approved, "no probes")

    def search(self):
        if self.original is not None:
            checked = self.check(self.original)
            if checked["status"] != "proved":
                return {**checked, "phase": "original"}
        result = self.propose() if self.expression is None else self.apply()
        if self.original is not None:
            result["before"] = self.original.snapshot
        return result


def suggest(doc, name, examples, *, method="mixed", timeout_ms=6000, hint=None):
    if examples is None:
        raise Fault("example_conflict", expected="examples")
    if hint is not None:
        from .hints import validate

        validate(hint)
    work = Wiring(doc, name, examples, None, method, timeout_ms)
    result = work.run()
    if hint is not None and result["status"] == "suggested":
        from .hints import advice

        names = [k for k in work.module.units if k not in work.excluded]
        result["advice"] = advice(work.goal.names, names, result["options"], hint)
    return {**result, "method": method}


def connect(doc, name, expression, examples=None, output=None, *, timeout_ms=6000):
    if not isinstance(expression, str):
        raise Fault("usage", expected="call expression")
    result = Wiring(doc, name, examples, expression, None, timeout_ms).run()
    if output is not None and result["status"] == "proved":
        data = project(amended(doc, name, result["replacement"]))
        try:
            write_new(output, data)
        except FileExistsError as e:
            raise Fault("output_exists") from e
        result["saved"] = True
    return result
