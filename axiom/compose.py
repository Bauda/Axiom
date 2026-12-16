"""Construct one missing implementation from closed, verified API calls."""

import json
from dataclasses import replace

from .components import MAX_TESTS, Space
from .core import BOUNDS, TRUE, Fault, digest
from .evaluate import evaluate, inputs
from .modular import Engine, obligations
from .modules import callers, execute, resolve, signatures
from .revision import project, write_new
from .store import binding
from .synthesis import accepts, zero
from .verify import Budget, Encoder, variable, verify, z

MAX_PROPOSALS = 48
MAX_BINDINGS = 256
STRATEGIES = ("trees", "observed", "equations", "static", "adaptive")
EXPERIMENTS = ("exact", "flag", "probe", "hybrid")


def amended(doc, name, value):
    return {**doc, "bindings": {**doc["bindings"], name: value}}


def seed(goal):
    low = tuple(False if t == "bool" else BOUNDS[t][0] for t in goal.types)
    high = tuple(True if t == "bool" else BOUNDS[t][1] for t in goal.types)
    base = tuple(False if t == "bool" else 0 for t in goal.types)
    one = tuple(True if t == "bool" else 1 for t in goal.types)
    points = [base, one, high, low]
    for i in range(min(4, len(goal.params))):
        points.append((*base[:i], one[i], *base[i + 1 :]))
    return [x for x in dict.fromkeys(points) if evaluate(goal.pre, x, "pre")]


def unique(goal, budget, points):
    """Prove at most one answer or replay two legal answers. Existence comes later."""
    enc = Encoder(goal)
    given = z.And(enc.domain, enc.expr(goal.pre, enc.x, "pre"))
    a, b = variable("out_a", goal.ret), variable("out_b", goal.ret)
    bad = budget.query(given, enc.contract(goal, a), enc.contract(goal, b), a != b)
    if bad is not None:
        xs = enc.concrete(bad, enc.x)
        inputs(goal, xs)
        pair = enc.concrete(bad, (a, b))
        if (
            pair[0] == pair[1]
            or not evaluate(goal.pre, xs, "pre")
            or not all(accepts(goal, xs, y) for y in pair)
        ):
            raise Fault("replay_mismatch", "ambiguity")
        return {
            "status": "refuted",
            "code": "ambiguous",
            "replayed": True,
            "witness": dict(zip(goal.names, xs, strict=True)),
            "alternatives": pair,
        }
    if not points:
        model = budget.query(given)
        if model is None:
            raise Fault("replay_mismatch", "domain")
        xs = enc.concrete(model, enc.x)
        inputs(goal, xs)
        if not evaluate(goal.pre, xs, "pre"):
            raise Fault("replay_mismatch", "sample")
        points.append(xs)
    return None


def first_difference(module, name, proof):
    """Identify the first legal hypothetical result absent from this implementation."""
    routine = module.units[name]
    values = tuple(proof["witness"][n] for n in routine.signature.names)
    for i, step in enumerate(routine.steps):
        where = f"let/{i}"
        if where not in proof["abstract_results"]:
            break
        args = tuple(evaluate(expr, values) for expr in step.args)
        actual = execute(module, args, step.target)
        other = proof["abstract_results"][where]
        if actual != other:
            target = module.units[step.target].signature
            if not accepts(target, args, other):
                raise Fault("replay_mismatch", where)
            return step.interface, dict(
                at=where, binding=step.target, inputs=args, actual=actual, permitted=other
            )
        values = (*values, actual)
    raise Fault("replay_mismatch", "abstract_trace")


def interpretation(module, name, proof):
    """Build a finite alternative implementation at the generated call edges only."""
    routine = module.units[name]
    d = routine.signature
    xs = tuple(proof["witness"][n] for n in d.names)
    inputs(d, xs)
    if not evaluate(d.pre, xs, "pre"):
        raise Fault("replay_mismatch", "hypothetical input")
    values = xs
    choices = {}
    conflict = False
    abstract = proof["abstract_results"]
    for i, step in enumerate(routine.steps):
        where = f"let/{i}"
        if i >= len(abstract):
            break
        if where not in abstract:
            raise Fault("replay_mismatch", where)
        args = tuple(evaluate(expr, values) for expr in step.args)
        sig = module.units[step.target].signature
        inputs(sig, args)
        result = abstract[where]
        typed = (
            type(result) is bool
            if sig.ret == "bool"
            else type(result) is int and BOUNDS[sig.ret][0] <= result <= BOUNDS[sig.ret][1]
        )
        if not typed or not evaluate(sig.pre, args, "pre") or not accepts(sig, args, result):
            raise Fault("replay_mismatch", where)
        key = step.target, args
        if key in choices and choices[key] != result:
            conflict = True
        choices[key] = result
        values = (*values, result)
    if len(abstract) != len(values) - len(xs):
        raise Fault("replay_mismatch", "trace length")
    return xs, None if conflict else choices


def public(proof):
    return {k: v for k, v in proof.items() if k != "proofs"}


class Search:
    def __init__(self, doc, name, timeout_ms, strategy):
        self.budget = Budget(timeout_ms)
        self.deadline = self.budget.start + timeout_ms / 1000
        self.doc = doc
        self.name = binding(name)
        self.strategy = strategy
        project(doc)
        headers = signatures(doc)
        if len(headers) > MAX_BINDINGS:
            raise Fault("limit", resource="composition bindings")
        if name not in headers:
            raise Fault("unknown_binding", name)
        source = doc["bindings"][name]
        self.goal = goal = headers[name]
        if goal.body.op != "?" or (
            isinstance(source, dict)
            and (set(source) != {"signature", "body"} or source["body"] != "?")
        ):
            raise Fault("usage", expected="one missing binding with body ? and no calls")
        # A temporary literal resolves graph edges. It is never executed or verified
        # as the missing routine, and no search component can depend on it.
        shadow = replace(goal, body=zero(goal.ret))
        self.module = resolve(amended(doc, name, shadow.source()))
        self.excluded = set(callers(self.module, name))
        self.stats = {"filtered": len(self.excluded), "proposals": 0, "concrete": 0, "abstract": 0}
        self.events = []
        self.proof_calls = 0

    def remaining(self):
        n = int(self.budget.timeout_ms - self.budget.elapsed_ms)
        if n <= 0:
            raise Fault("timeout", "composition")
        return n

    def check(self, module):
        proof = Engine(self.remaining()).verify(module, deadline=self.deadline)
        self.proof_calls += proof["solver_calls"]
        return public(proof)

    def prepare(self):
        issue = self.prepare_library()
        if issue:
            return issue
        self.space.tests.extend(seed(self.goal))
        return unique(self.goal, self.budget, self.space.tests)

    def prepare_library(self):
        probe = replace(self.goal, body=zero(self.goal.ret), post=TRUE)
        domain = verify(probe, self.remaining())
        self.proof_calls += domain["solver_calls"]
        if domain["status"] != "proved":
            return {**domain, "phase": "domain"}
        subset = {n: v for n, v in self.doc["bindings"].items() if n not in self.excluded}
        if subset:
            lib = resolve({"format": 1, "entry": min(subset), "bindings": subset})
            proof = self.check(lib)
            if proof["status"] != "proved":
                return {**proof, "phase": "library"}
        self.space = Space(
            self.module, self.excluded, self.goal, self.strategy, self.stats, self.remaining
        )
        return None

    def refine(self, module, proof):
        if proof.get("code") == "insufficient_contract":
            interface, detail = first_difference(module, self.name, proof)
            self.stats["abstract"] += 1
            if self.strategy in ("probe", "hybrid"):
                xs, table = interpretation(module, self.name, proof)
                if self.space.add_world(xs, table):
                    self.events.append(
                        dict(
                            kind="abstract", refined=True, probe=xs, overrides=len(table), **detail
                        )
                    )
                    return True
            added = (
                self.strategy in ("adaptive", "probe", "hybrid")
                and interface not in self.space.distinguish
            )
            self.events.append(dict(kind="abstract", refined=added, **detail))
            if added:
                self.space.distinguish.add(interface)
            return added
        if proof["status"] == "refuted" and proof.get("replayed"):
            xs = tuple(proof["witness"][n] for n in self.goal.names)
            if any(
                xs == point and i not in self.space.overrides
                for i, point in enumerate(self.space.tests)
            ):
                raise Fault("replay_mismatch", "sample")
            if len(self.space.tests) >= MAX_TESTS:
                raise Fault("limit", resource="composition examples")
            self.space.tests.append(xs)
            self.stats["concrete"] += 1
            self.events.append(dict(kind="concrete", code=proof["code"], inputs=xs))
            return True
        return None

    def search(self):
        issue = self.prepare()
        if issue:
            return issue
        seen = set()
        while True:
            for replacement in self.space.candidates():
                key = digest("composition-proposal", replacement)
                if key in seen:
                    continue
                if len(seen) >= MAX_PROPOSALS:
                    raise Fault("limit", resource="composition candidates")
                seen.add(key)
                self.stats["proposals"] += 1
                patch = amended(self.doc, self.name, replacement)
                try:
                    candidate = resolve(patch)
                except Fault as e:
                    if e.code != "limit":
                        raise
                    self.events.append({"kind": "limit", "resource": e.info["resource"]})
                    continue
                proof = obligations(candidate, self.name, self.remaining())
                self.proof_calls += proof["solver_calls"]
                if proof["status"] == "proved":
                    data = project(patch)
                    checked = resolve(json.loads(data))
                    if (
                        checked.snapshot != candidate.snapshot
                        or checked.units[self.name].signature.interface != self.goal.interface
                    ):
                        raise Fault("roundtrip", "module")
                    complete = self.check(checked)
                    if complete["status"] != "proved":
                        return {**complete, "phase": "full"}
                    self.remaining()
                    return dict(
                        status="proved",
                        replacement=replacement,
                        snapshot=checked.snapshot,
                        linked=checked.identity,
                        proof=complete,
                        unique=True,
                    )
                restart = self.refine(candidate, proof)
                if restart is None:
                    return {**proof, "phase": "proposal"}
                if restart:
                    break
            else:
                return dict(status="unknown", code="search_exhausted")

    def run(self):
        if z is None:
            return {"status": "unsupported", "code": "solver_missing"}
        try:
            outcome = self.search()
        except Fault as err:
            status = "inconsistent" if err.code in ("replay_mismatch", "roundtrip") else "unknown"
            outcome = {"status": status, **err.json()}
        except z.Z3Exception:
            outcome = {"status": "unknown", "code": "solver_error"}
        return {
            **outcome,
            "target": self.name,
            "interface": self.goal.interface,
            "strategy": self.strategy,
            "search": self.stats,
            "events": self.events,
            "solver_calls": self.budget.calls + self.proof_calls,
            "ms": self.budget.elapsed_ms,
        }


def compose(doc, name, output=None, *, timeout_ms=6000, strategy="hybrid"):
    if strategy not in STRATEGIES + EXPERIMENTS:
        raise Fault("usage", expected="supported component search")
    result = Search(doc, name, timeout_ms, strategy).run()
    if output is not None and result["status"] == "proved":
        data = project(amended(doc, name, result["replacement"]))
        try:
            write_new(output, data)
        except FileExistsError as e:
            raise Fault("output_exists") from e
        result["saved"] = True
    return result
