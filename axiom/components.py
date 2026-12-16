"""Bounded generation of typed call trees. Observations never authorize a program."""

import itertools
from collections import defaultdict
from dataclasses import dataclass

from .core import Fault
from .modules import execute
from .synthesis import accepts, equation_shape

MAX_TREE = 5
MAX_ARITY = 3
MAX_VISITS = 2048
MAX_TERMS = 24576
MAX_VALUES = 65536
MAX_TESTS = 24


@dataclass(frozen=True, slots=True)
class Term:
    name: str
    args: tuple | None
    ty: str
    outputs: tuple
    key: tuple
    sensitive: bool


def partitions(size, count):
    """All nonnegative ordered costs summing to size."""
    if not count:
        if not size:
            yield ()
        return
    if count == 1:
        yield (size,)
        return
    for i in range(size + 1):
        for rest in partitions(size - i, count - 1):
            yield (i, *rest)


def render(goal, term):
    """Name common subexpressions once. The result is a normal, untrusted definition."""
    steps = []
    saved = {}
    used = set(goal.names)

    def visit(node):
        if node.args is None:
            return node.name
        if node.key not in saved:
            arguments = [visit(child) for child in node.args]
            i = len(steps)
            while f"value{i}" in used:
                i += 1
            local = f"value{i}"
            used.add(local)
            steps.append([local, node.name, *arguments])
            saved[node.key] = local
        return saved[node.key]

    body = visit(term)
    return dict(signature=goal.source().rsplit("body ?", 1)[0].strip(), let=steps, body=body)


def library(module, excluded, goal, *, exact_first=False):
    available = []
    useful = {goal.ret}
    for _ in range(MAX_TREE):
        for name in sorted(module.units):
            sig = module.units[name].signature
            if (
                name not in excluded
                and sig.ret in useful
                and len(sig.params) <= MAX_ARITY
                and module.visits[name] <= MAX_VISITS
                and name not in available
            ):
                available.append(name)
                useful.update(sig.types)

    def order(name):
        d = module.units[name].signature
        return (int(exact_first and not equation_shape(d.post, len(d.params))), name)

    return [(n, module.units[n].signature) for n in sorted(available, key=order)]


class Space:
    """Each round re-groups terms after adding a witness or preserving an interface."""

    def __init__(self, module, excluded, goal, strategy, stats, remaining):
        self.module = module
        self.goal = goal
        self.stats = stats
        self.remaining = remaining
        self.tests = []
        self.distinguish = set()
        self.api = library(
            module, excluded, goal, exact_first=strategy in ("equations", "hybrid", "flag")
        )
        if strategy == "exact":
            self.api = [(n, d) for n, d in self.api if equation_shape(d.post, len(d.params))]
        self.flag = strategy == "flag"
        self.overrides = {}
        self.memo = {}
        self.separate = strategy == "trees"
        if strategy in ("static", "flag"):
            self.distinguish.update(
                d.interface for _, d in self.api if not equation_shape(d.post, len(d.params))
            )
        self.interfaces = {n: d.interface for n, d in self.api}
        stats.update(
            components=len(self.api),
            examined=0,
            retained=0,
            merged=0,
            blocked=0,
            evaluations=0,
            hits=0,
            rounds=0,
            hypothetical=0,
            substitutions=0,
        )

    def add_world(self, xs, table):
        """Another sample of the same root inputs under a permitted call model."""
        if (
            not table
            or len(self.tests) >= MAX_TESTS
            or any(self.tests[i] == xs and old == table for i, old in self.overrides.items())
        ):
            return False
        self.overrides[len(self.tests)] = table
        self.tests.append(xs)
        self.stats["hypothetical"] += 1
        return True

    def apply(self, n, vs, row):
        key = n, vs
        table = self.overrides.get(row)
        if table and key in table:
            self.stats["substitutions"] += 1
            return table[key]
        if key in self.memo:
            self.stats["hits"] += 1
            return self.memo[key]
        if len(self.memo) >= MAX_VALUES:
            raise Fault("limit", resource="component evaluations")
        if self.module.visits[n] > 4:
            self.remaining()
        self.stats["evaluations"] += 1
        try:
            result = execute(self.module, vs, n)
        except Fault as e:
            if e.code != "precondition" or e.info.get("binding") != n:
                raise Fault("replay_mismatch", n, observed=e.json()) from e
            result = None
        self.memo[key] = result
        return result

    def terms(self, depth=MAX_TREE):
        for i, (name, ty) in enumerate(self.goal.params):
            yield 0, Term(name, None, ty, tuple(x[i] for x in self.tests), (i,), False)
        for size in range(1, depth + 1):
            for name, d in self.api:
                for costs in partitions(size - 1, len(d.params)):
                    pools = [self.levels[ty, c] for ty, c in zip(d.types, costs, strict=True)]
                    if not all(pools):
                        continue
                    for children in itertools.product(*pools):
                        if self.stats["examined"] >= MAX_TERMS:
                            raise Fault("limit", resource="typed call trees")
                        self.stats["examined"] += 1
                        if self.stats["examined"] % 32 == 1:
                            self.remaining()
                        results = []
                        for i in range(len(self.tests)):
                            value = self.apply(
                                name, tuple(child.outputs[i] for child in children), i
                            )
                            if value is None:
                                self.stats["blocked"] += 1
                                break
                            results.append(value)
                        else:
                            sensitive = self.interfaces[name] in self.distinguish or any(
                                c.sensitive for c in children
                            )
                            key = (name, *(child.key for child in children))
                            yield size, Term(name, children, d.ret, tuple(results), key, sensitive)

    def candidates(self):
        for term in self.matching():
            yield render(self.goal, term)

    def matching(self, labels=(), *, calls=False, depth=MAX_TREE):
        """Only observed answers constrain the prefix. All rows constrain contracts."""
        self.stats["rounds"] += 1
        self.levels = defaultdict(list)
        seen = set()
        for size, t in self.terms(depth):
            extra = t.key if self.separate or t.sensitive else None
            # If a replacement must make a call, keep the first matching call
            # even when it behaves like an input on the initial sample.
            label = (t.ty, t.outputs, t.sensitive if self.flag else extra, calls and t.args is None)
            if label in seen:
                self.stats["merged"] += 1
                continue
            seen.add(label)
            self.levels[t.ty, size].append(t)
            self.stats["retained"] += 1
            if (
                (not calls or t.args is not None)
                and t.ty == self.goal.ret
                and t.outputs[: len(labels)] == labels
                and all(
                    accepts(self.goal, vs, out)
                    for vs, out in zip(self.tests, t.outputs, strict=True)
                )
            ):
                yield t
