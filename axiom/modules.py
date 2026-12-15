"""Closed modules with typed calls, pinned dependencies and bounded tail groups."""

from dataclasses import dataclass, replace
from functools import cached_property
from types import MappingProxyType

from .core import Definition, Expr, Fault, digest
from .evaluate import evaluate, inputs
from .parse import identifier, parse, parse_expr
from .store import binding

MAX_BINDINGS = 16384
MAX_CALLS = 32
MAX_GROUP = 16
MAX_STACK = 32
MAX_VISITS = 1_000_000
MAX_MODULE_BYTES = 16 << 20


@dataclass(frozen=True)
class Call:
    local: str
    target: str
    args: tuple[Expr, ...]
    ret: str
    interface: str

    def key(self):
        return [self.interface, [e.key() for e in self.args]]


@dataclass(frozen=True)
class Routine:
    # Signature contracts can only refer to the entry arguments and result.
    signature: Definition
    steps: tuple[Call, ...]
    body: Expr
    guard: Expr | None = None
    tail: Call | None = None

    @property
    def scope(self):
        return (*self.signature.params, *((s.local, s.ret) for s in self.steps))

    @property
    def dependencies(self):
        return tuple(s.target for s in self.steps)

    @cached_property
    def identity(self):
        return digest(
            "routine",
            [
                self.signature.interface,
                [s.key() for s in self.steps],
                self.body.key(),
                [self.guard.key(), self.tail.key()] if self.tail else None,
            ],
        )

    def as_scalar(self):
        if self.steps or self.tail:
            raise Fault("unsupported")
        return replace(self.signature, body=self.body)


@dataclass(frozen=True)
class Module:
    entry: str
    units: object
    order: tuple
    groups: object
    identity: str
    linked: object
    snapshot: str
    visits: object

    def calls(self, name):
        if name not in self.units:
            raise Fault("unknown_binding", name)
        return self.units[name]


def signatures(doc):
    if (
        type(doc) is not dict
        or set(doc) != {"format", "entry", "bindings"}
        or type(doc["format"]) is not int
        or doc["format"] != 1
        or type(doc["bindings"]) is not dict
    ):
        raise Fault("module_shape", expected="format 1, entry, bindings")
    items = doc["bindings"]
    if not 1 <= len(items) <= MAX_BINDINGS:
        raise Fault("limit", resource="module bindings")
    if binding(doc["entry"]) not in items:
        raise Fault("unknown_binding", "entry")
    result = {}
    for name, value in items.items():
        name = binding(name)
        if isinstance(value, str):
            d = parse(value)
        elif (
            type(value) is dict
            and {"signature", "body"} <= value.keys() <= {"signature", "body", "let", "tail"}
            and isinstance(value["signature"], str)
        ):
            d = parse(value["signature"] + " body ?")
        else:
            raise Fault("module_shape", name)
        if d.name != name.split(".")[-1]:
            raise Fault("signature", name, expected=name.split(".")[-1])
        result[name] = d
    return result


def expression(text, scope, ty):
    if not isinstance(text, str):
        raise Fault("module_shape", expected="prefix expression")
    e = parse_expr(text, scope, ty)
    for path, node in e.walk():
        if node.op == "?":
            raise Fault("hole", path, expected=node.ty)
    return e


def invocation(raw, scope, headers, at, *, tail=False):
    if type(raw) is not list or len(raw) < 2 or not isinstance(raw[0], str):
        raise Fault("module_shape", at, expected="[local, target, expressions...]")
    local, target, *args = raw
    target = binding(target)
    if target not in headers:
        raise Fault("unknown_binding", target)
    if not tail:
        identifier(local, at)
        if local in dict(scope):
            raise Fault("duplicate", at, name=local)
    d = headers[target]
    if len(args) != len(d.params):
        raise Fault("arity", at, expected=len(d.params), actual=len(args))
    values = tuple(expression(arg, scope, t) for arg, t in zip(args, d.types, strict=True))
    return Call("" if tail else local, target, values, d.ret, d.interface)


def routine(value, at, headers):
    d = headers[at]
    if isinstance(value, str):
        if d.holes:
            raise Fault("hole", at)
        return Routine(d.put("?"), (), d.body)
    raw = value.get("let", [])
    if type(raw) is not list or len(raw) > MAX_CALLS:
        raise Fault("module_shape", at, expected="bounded list of calls")
    scope = list(d.params)
    calls = []
    for i, step in enumerate(raw):
        call = invocation(step, scope, headers, f"{at}/let/{i}")
        scope.append((call.local, call.ret))
        calls.append(call)
    body = expression(value["body"], scope, d.ret)
    guard = tail = None
    if "tail" in value:
        tail = invocation(value["tail"], scope, headers, at + "/tail", tail=True)
        guard = expression(value["tail"][0], scope, "bool")
        dst = headers[tail.target]
        if not d.types or d.types[0] != "u8" or d.types != dst.types or d.ret != dst.ret:
            raise Fault("tail_signature", at)
    return Routine(d, tuple(calls), body, guard, tail)


def components(units):
    """Ordinary edges must form a DAG after collapsing disjoint tail cycles."""
    groups = {}
    for n, item in units.items():
        if n in groups:
            continue
        members = [n]
        if item.tail:
            other = item.tail.target
            while other != n:
                if other in members or other in groups or not units[other].tail:
                    raise Fault("cycle", n, reason="tail edges must form a closed cycle")
                if len(members) >= MAX_GROUP:
                    raise Fault("limit", resource="tail group")
                members.append(other)
                other = units[other].tail.target
        for i, k in enumerate(members):
            # There is at most one tail successor. Following it from each root
            # gives canonical slots, independent of names or declaration order.
            groups[k] = tuple(members[i:] + members[:i])

    active = set()
    depth = {}
    visits = {}
    order = []

    def visit(name, stack):
        if name in active:
            raise Fault("cycle", name, reason="ordinary recursive call")
        if stack > MAX_STACK:
            raise Fault("limit", resource="call depth")
        if name in visits:
            return
        group = groups[name]
        active.update(group)
        worst = 0
        height = 1
        for member in group:
            weight = 1
            for other in units[member].dependencies:
                visit(other, stack + 1)
                height = max(height, 1 + depth[other])
                weight += visits[other]
            worst = max(worst, weight)
        active.difference_update(group)
        cost = worst * (256 if units[name].tail else 1)
        if cost > MAX_VISITS or height > MAX_STACK:
            raise Fault("limit", resource="call expansion")
        for member in group:
            visits[member] = cost
            depth[member] = height
            order.append(member)

    for name in sorted(units):
        visit(name, 1)
    return groups, tuple(order), visits


def relink(units, order, groups, previous=None):
    """Dependency order is required. A partial order must include the complete caller closure."""
    linked = dict(previous) if previous is not None else {}
    for name in order:
        records = [
            [units[member].identity, [linked[k] for k in units[member].dependencies]]
            for member in groups[name]
        ]
        linked[name] = digest("linked", records)
    return linked


def callers(module, target):
    """All rooted implementations that contain target, including entire tail cycles."""
    module.calls(target)
    parents = {name: [] for name in module.order}
    for name, unit in module.units.items():
        for dep in unit.dependencies:
            parents[dep].append(name)
        if unit.tail:
            parents[unit.tail.target].append(name)
    todo, seen = [target], {target}
    while todo:
        for parent in parents[todo.pop()]:
            if parent not in seen:
                todo.append(parent)
                seen.add(parent)
    return tuple(name for name in module.order if name in seen)


def resolve(doc):
    headers = signatures(doc)
    units = {name: routine(value, name, headers) for name, value in doc["bindings"].items()}
    groups, order, visits = components(units)
    linked = relink(units, order, groups)
    entry = doc["entry"]
    snapshot = digest("module-snapshot", [doc, linked])
    return Module(
        entry,
        MappingProxyType(units),
        order,
        MappingProxyType(groups),
        linked[entry],
        MappingProxyType(linked),
        snapshot,
        MappingProxyType(visits),
    )


def execute(module, args, entry=None):
    """Reference semantics. Every call, including an unused one, is strict."""
    remaining = MAX_VISITS

    def call(name, values):
        nonlocal remaining
        chain = []
        while True:
            remaining -= 1
            if remaining < 0:
                raise Fault("limit", resource="call expansion")
            unit = module.calls(name)
            d = unit.signature
            inputs(d, values)
            if not evaluate(d.pre, values, "pre"):
                raise Fault("precondition", "pre", binding=name)
            chain.append((name, d, values))
            env = values
            for i, step in enumerate(unit.steps):
                actual = tuple(
                    evaluate(expr, env, f"let/{i}/{j}") for j, expr in enumerate(step.args)
                )
                env = (*env, call(step.target, actual))
            if unit.tail and evaluate(unit.guard, env, "guard"):
                actual = tuple(
                    evaluate(expr, env, f"tail/{j}") for j, expr in enumerate(unit.tail.args)
                )
                if actual[0] >= values[0]:
                    raise Fault("decrease", "tail/0", binding=name)
                name = unit.tail.target
                values = actual
                continue
            result = evaluate(unit.body, env, "body")
            break
        for key, d, vs in reversed(chain):
            if not evaluate(d.post, (*vs, result), "post"):
                raise Fault("postcondition", "post", binding=key, result=result)
        return result

    return call(module.entry if entry is None else entry, tuple(args))
