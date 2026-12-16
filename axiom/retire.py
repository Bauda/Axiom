"""Synthesize approved replacements for a namespace and preserve every remaining client."""

import copy
import itertools
import json
from dataclasses import dataclass

from . import VERSION
from .components import MAX_TESTS, MAX_TREE, Space, render
from .compose import MAX_BINDINGS, MAX_PROPOSALS, first_difference, public, seed
from .core import BOUNDS, Fault, digest
from .evaluate import evaluate, inputs
from .modular import Engine
from .module_relation import Relation
from .modules import execute, resolve
from .revision import project, write_new
from .store import binding
from .verify import Budget, Encoder, z

METHODS = ("single", "trees", "observed", "edges", "adaptive")
TIMEOUT = 12000


@dataclass(frozen=True)
class Scope:
    retired: frozenset
    library: frozenset
    moves: dict
    calls: int


def grant(module, old, library, destination):
    """Match components, never string fragments. The destination must be fresh."""
    if len(module.units) > MAX_BINDINGS:
        raise Fault("limit", resource="migration bindings")
    roots = [binding(path) for path in (old, library, destination)]
    if any(x == y or x.startswith(y + ".") for x, y in itertools.permutations(roots, 2)):
        raise Fault("usage", expected="three disjoint namespace prefixes")
    if any(x in module.units for x in roots):
        raise Fault("usage", expected="namespace prefixes without bare bindings")
    if any(u.tail for u in module.units.values()):
        raise Fault("unsupported", reason="migration needs an acyclic module")

    def members(prefix):
        return frozenset(n for n in module.units if n.startswith(prefix + "."))

    retired = members(old)
    allowed = members(library)
    if not retired or not allowed:
        raise Fault("unknown_binding", old if not retired else library)
    if module.entry in retired or members(destination):
        raise Fault("usage", expected="keep the entry and use a fresh destination")
    for n in sorted(allowed):
        for target in module.units[n].dependencies:
            if target not in allowed:
                raise Fault("unsupported", n, reason="library must be closed", dependency=target)
    incoming = [
        target
        for n in sorted(module.units.keys() - retired)
        for target in module.units[n].dependencies
        if target in retired
    ]
    if not incoming:
        raise Fault("usage", expected="at least one call into the retired package")
    moves = {n: binding(destination + n[len(old) :]) for n in sorted(set(incoming))}
    return Scope(retired, allowed, moves, len(incoming))


def replace_package(doc, scope, adapters):
    """Only call destinations change in surviving source. Preserve spelling everywhere else."""
    if set(adapters) != set(scope.moves.values()):
        raise Fault("roundtrip", "incomplete migration")
    out = copy.deepcopy(doc)
    items = out["bindings"]
    for name in scope.retired:
        del items[name]
    changed = 0
    for value in items.values():
        if isinstance(value, dict):
            for call in value.get("let", ()):
                if call[1] in scope.moves:
                    call[1] = scope.moves[call[1]]
                    changed += 1
    if changed != scope.calls:
        raise Fault("roundtrip", "migration edges")
    items.update(adapters)
    return out


def edge_rows(module, name, tests):
    """A fixed-input control. Sample constants and neighbors in the old implementation."""
    d = module.units[name].signature
    literals = []
    visited = set()

    def visit(n):
        if n in visited:
            return
        visited.add(n)
        u = module.units[n]
        expressions = [u.signature.pre, u.body, *(a for step in u.steps for a in step.args)]
        for expr in expressions:
            for _, item in expr.walk():
                if item.op == "lit" and type(item.value) is int:
                    literals.append(item.value)
        for target in u.dependencies:
            visit(target)

    visit(name)
    offsets = dict.fromkeys((v + i) for v in literals[:64] for i in (0, -1, 1))
    candidates = [*offsets, 2, 3, 7, 8, 15, 16, 31, 32, 63, 64, 127, 128, 254]
    first = tuple(tests[0])
    for point in candidates:
        for i, t in enumerate(d.types):
            if len(tests) == MAX_TESTS:
                return
            if t == "bool" or not BOUNDS[t][0] <= point <= BOUNDS[t][1]:
                continue
            xs = (*first[:i], point, *first[i + 1 :])
            if xs not in tests and evaluate(d.pre, xs, "pre"):
                tests.append(xs)


def validate_adapter(value, goal, library):
    """Keep the replacement inside the granted call language, independently of enumeration."""
    if type(value) is not dict or set(value) != {"signature", "let", "body"}:
        raise Fault("roundtrip", "adapter fields")
    if value["signature"] != goal.source().rsplit("body ?", 1)[0].strip():
        raise Fault("roundtrip", "adapter signature")
    available = {name: 0 for name in goal.names}
    consumed = set()
    for local, target, *args in value["let"]:
        if target not in library or local in available or any(k not in available for k in args):
            raise Fault("roundtrip", "adapter call")
        available[local] = 1 + sum(available[k] for k in args)
        consumed.update(args)
    outputs = available.keys() - consumed - set(goal.names)
    if outputs != {value["body"]} or not 1 <= available[value["body"]] <= MAX_TREE:
        raise Fault("roundtrip", "adapter root")


def audit_projection(before, after, scope, original, validator=validate_adapter):
    """Independently check the grant on the actual serialized document."""
    units = after["bindings"]
    keep = before["bindings"].keys() - scope.retired
    if after["entry"] != before["entry"] or units.keys() != keep | set(scope.moves.values()):
        raise Fault("roundtrip", "migration bindings")
    for name in keep:
        prior = before["bindings"][name]
        observed = copy.deepcopy(units[name])
        if isinstance(observed, dict) and isinstance(prior, dict):
            if len(prior.get("let", ())) != len(observed.get("let", ())):
                raise Fault("roundtrip", "migration call count")
            for expected, step in zip(prior.get("let", ()), observed.get("let", ()), strict=True):
                if step[1] != scope.moves.get(expected[1], expected[1]):
                    raise Fault("roundtrip", "migration destination")
                step[1] = expected[1]
        if observed != prior:
            raise Fault("roundtrip", "migration client")
    for old, new in scope.moves.items():
        validator(units[new], original.units[old].signature, scope.library)


class Migration:
    validator = staticmethod(validate_adapter)

    def __init__(self, doc, old, library, destination, method, timeout_ms):
        self.budget = Budget(timeout_ms)
        self.deadline = self.budget.start + timeout_ms / 1000
        self.method = method
        project(doc)
        self.doc = copy.deepcopy(doc)
        self.before = resolve(self.doc)
        self.scope = grant(self.before, old, library, destination)
        self.library = {k: v for k, v in self.doc["bindings"].items() if k in self.scope.library}
        self.stats = {}
        self.proof_calls = 0
        self.events = []
        self.output = None

    def remaining(self):
        time_left = int(self.budget.timeout_ms - self.budget.elapsed_ms)
        if time_left <= 0:
            raise Fault("timeout", "migration")
        return time_left

    def verify(self, graph):
        proof = Engine(self.remaining()).verify(graph, deadline=self.deadline)
        self.proof_calls += proof["solver_calls"]
        return public(proof)

    def equivalent(self, relation, old, new):
        prior = relation.budget.calls
        proof = relation.run(old, new)
        self.proof_calls += relation.budget.calls - prior
        self.remaining()
        return proof

    def search(self, old, new):
        goal = self.before.units[old].signature
        stats = self.stats[old] = dict(proposals=0, concrete=0, abstract=0, differences=0)
        space = Space(
            self.before,
            self.before.units.keys() - self.scope.library,
            goal,
            "trees" if self.method in ("trees", "single") else "observed",
            stats,
            self.remaining,
        )
        space.tests.extend(seed(goal))
        if not space.tests:
            encoder = Encoder(goal)
            model = self.budget.query(encoder.domain, encoder.expr(goal.pre, encoder.x, "pre"))
            if model is None:
                raise Fault("replay_mismatch", "migration precondition")
            xs = encoder.concrete(model, encoder.x)
            inputs(goal, xs)
            space.tests.append(xs)
        if self.method == "edges":
            edge_rows(self.before, old, space.tests)
        seen = set()
        depth = 1 if self.method == "single" else MAX_TREE
        while True:
            self.remaining()
            labels = tuple(execute(self.before, xs, old) for xs in space.tests)
            stats["examples"] = len(labels)
            for term in space.matching(labels, calls=True, depth=depth):
                replacement = render(goal, term)
                sequence = digest("migration-proposal", replacement)
                if sequence in seen:
                    continue
                if len(seen) >= MAX_PROPOSALS:
                    raise Fault("limit", resource="migration proposals")
                seen.add(sequence)
                stats["proposals"] += 1
                validate_adapter(replacement, goal, self.scope.library)
                try:
                    candidate = resolve(
                        dict(format=1, entry=new, bindings={**self.library, new: replacement})
                    )
                except Fault as e:
                    if e.code != "limit":
                        raise
                    self.events.append(dict(target=old, code=e.code, resource=e.info["resource"]))
                    continue
                proof = self.verify(candidate)
                if proof["status"] == "proved":
                    proof = self.equivalent(
                        Relation(self.before, candidate, self.remaining(), "callers"), old, new
                    )
                    if proof["status"] == "proved":
                        return dict(status="proved", adapter=replacement)
                    if proof.get("code") == "behavior_change":
                        stats["differences"] += 1
                elif proof.get("binding") == new and "detail" in proof:
                    proof = proof["detail"]
                else:
                    return proof
                adaptive = self.method == "adaptive"
                if proof.get("code") == "insufficient_contract":
                    interface, detail = first_difference(candidate, new, proof)
                    stats["abstract"] += 1
                    refine = adaptive and interface not in space.distinguish
                    self.events.append(
                        dict(target=old, code=proof["code"], refined=refine, **detail)
                    )
                    if refine:
                        space.distinguish.add(interface)
                        break
                elif proof["status"] == "refuted" and proof.get("replayed"):
                    xs = tuple(proof["witness"][n] for n in goal.names)
                    if xs in space.tests:
                        raise Fault("replay_mismatch", "migration sample")
                    stats["concrete"] += 1
                    self.events.append(
                        dict(target=old, code=proof["code"], inputs=xs, refined=adaptive)
                    )
                    if adaptive:
                        if len(space.tests) >= MAX_TESTS:
                            raise Fault("limit", resource="migration examples")
                        space.tests.append(xs)
                        break
                else:
                    return proof
            else:
                return dict(status="unknown", code="search_exhausted")

    def migrate(self):
        initial = self.verify(self.before)
        if initial["status"] != "proved":
            return {**initial, "phase": "original"}
        replacements = {}
        for old, new in self.scope.moves.items():
            selected = self.search(old, new)
            if selected["status"] != "proved":
                return {**selected, "phase": "adapter", "target": old}
            replacements[new] = selected["adapter"]
        patched = replace_package(self.doc, self.scope, replacements)
        data = project(patched)
        emitted = json.loads(data)
        after = resolve(emitted)
        if after.snapshot != resolve(patched).snapshot:
            raise Fault("roundtrip", "migration snapshot")
        audit_projection(self.doc, emitted, self.scope, self.before, self.validator)
        final = self.verify(after)
        if final["status"] != "proved":
            return {**final, "phase": "final"}
        # Every surviving binding including the entry is compared on its entire domain.
        # The memo contains only facts about this exact pair of freshly proved graphs.
        relation = Relation(self.before, after, self.remaining(), "callers")
        pairs = {
            **self.scope.moves,
            **{n: n for n in self.before.order if n not in self.scope.retired},
        }
        for old, new in pairs.items():
            proof = self.equivalent(relation, old, new)
            if proof["status"] != "proved":
                return {**proof, "phase": "comparison", "target": old}
        key = digest(
            "migration-v1",
            [
                VERSION,
                initial["key"],
                final["key"],
                self.scope.moves,
                sorted(self.scope.library),
                self.method,
                self.budget.timeout_ms,
            ],
        )
        self.remaining()
        self.output = data
        return dict(
            status="proved",
            key=key,
            snapshot=after.snapshot,
            linked=after.identity,
            verified=len(pairs),
            comparisons=relation.counts,
            removed=sorted(self.scope.retired),
            moves=self.scope.moves,
            calls=self.scope.calls,
            adapters=replacements,
            proofs=dict(before=initial["key"], after=final["key"]),
        )

    def run(self):
        if z is None:
            return dict(status="unsupported", code="solver_missing")
        try:
            outcome = self.migrate()
            self.remaining()
        except Fault as e:
            status = "inconsistent" if e.code in ("roundtrip", "replay_mismatch") else "unknown"
            outcome = {"status": status, **e.json()}
        except z.Z3Exception:
            outcome = dict(status="unknown", code="solver_error")
        return {
            **outcome,
            "before": self.before.snapshot,
            "strategy": self.method,
            "search": self.stats,
            "events": self.events,
            "solver_calls": self.budget.calls + self.proof_calls,
            "ms": self.budget.elapsed_ms,
        }


def retire(
    doc,
    old,
    library,
    destination,
    output=None,
    *,
    method="adaptive",
    timeout_ms=TIMEOUT,
    defaults=False,
):
    if type(defaults) is not bool or (defaults and method != "adaptive"):
        raise Fault("usage", expected="one migration strategy")
    if defaults:
        from .defaults import Configured

        return publish(
            Configured(doc, old, library, destination, "defaults/boundary", timeout_ms), output
        )
    if method not in METHODS:
        raise Fault("usage", expected="migration strategy")
    return publish(Migration(doc, old, library, destination, method, timeout_ms), output)


def publish(job, output):
    result = job.run()
    if output is not None and result["status"] == "proved":
        try:
            write_new(output, job.output)
        except FileExistsError as e:
            raise Fault("output_exists") from e
        result["saved"] = True
    return result
