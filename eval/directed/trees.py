"""Bound the maximum dependency overlap of a typed prefix without consulting behavior."""

import heapq
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from axiom.components import MAX_TERMS, MAX_TREE
from axiom.core import Fault


@dataclass(frozen=True)
class Rule:
    name: str
    children: tuple
    param: int | None


class Language:
    def __init__(self, goal, api, hint):
        self.start = ((goal.ret, None),)
        self.rules = defaultdict(list)
        self.arity = max((len(d.params) for _, d in api), default=0)
        self.bits = {}
        self.target = self.calls = self.leaves = self.edges = 0
        # The numeric index is local. Labels never get lexical priority from hash iteration.
        for label in sorted(hint.links, key=repr):
            self.target |= self.bit(label)
            if isinstance(label, tuple):
                self.edges |= self.bit(label)
        self.total = self.target.bit_count()
        for i, (name, ty) in enumerate(goal.params):
            self.rules[ty].append(Rule(name, (), i))
            self.leaves |= self.bit(name)
        for name, d in api:
            self.rules[d.ret].append(Rule(name, tuple((ty, name) for ty in d.types), None))
            self.calls |= self.bit(name)
        self.moves = {}
        self.available = {}

    def bit(self, label):
        if label not in self.bits:
            self.bits[label] = 1 << len(self.bits)
        return self.bits[label]

    def choices(self, slot):
        if slot not in self.moves:
            ty, parent = slot
            options = []
            for rule in self.rules[ty]:
                mask = self.bit(rule.name)
                if parent is not None:
                    mask |= self.bit((parent, rule.name))
                options.append((rule, mask))
            self.moves[slot] = options
        return self.moves[slot]

    def possible(self, slot, left):
        # Giving every child the entire remaining budget can only overestimate reachability.
        key = slot, left
        if key not in self.available:
            bits = 0
            for rule, mask in self.choices(slot):
                if rule.param is not None:
                    bits |= mask
                elif left:
                    bits |= mask
                    for child in rule.children:
                        bits |= self.possible(child, left - 1)
            self.available[key] = bits
        return self.available[key]

    def upper(self, slots, seen, left):
        potential = 0
        for slot in slots:
            potential |= self.possible(slot, left)
        fresh = self.target & potential & ~seen
        # Each call consumes a slot and adds at most arity slots. A new node
        # contributes at most one incoming edge, and repeated labels count once.
        more = min(left, (fresh & self.calls).bit_count())
        more += min(
            len(slots) + left * max(0, self.arity - 1),
            (fresh & self.leaves).bit_count(),
        )
        more += min(len(slots) + left * self.arity, (fresh & self.edges).bit_count())
        more = min(more, fresh.bit_count())
        common = (seen & self.target).bit_count()
        return Fraction(2 * (common + more), self.total + seen.bit_count() + more or 1)


def expression(path):
    stack = []
    for rule in reversed(path):
        value = rule.name
        if rule.param is None:
            value += "(" + ", ".join(stack.pop() for _ in rule.children) + ")"
        stack.append(value)
    if len(stack) != 1:
        raise ValueError("incomplete derivation")
    return stack[0]


def matches(space, path, labels):
    # Evaluate only completed expressions, using the same concrete component
    # evaluator as bottom-up search. A precondition failure rules out this tree.
    for i, (xs, y) in enumerate(zip(space.tests, labels, strict=True)):
        stack = []
        for rule in reversed(path):
            if rule.param is not None:
                value = xs[rule.param]
            else:
                value = space.apply(rule.name, tuple(stack.pop() for _ in rule.children), i)
                if value is None:
                    return False
            stack.append(value)
        if len(stack) != 1 or stack[0] != y or type(stack[0]) is not type(y):
            return False
    return True


def explore(lang, accepts, remaining, stats, *, depth=MAX_TREE, limit=MAX_TERMS):
    """Emit complete public matches. An interrupted expansion cannot certify a maximum."""
    stats.update(prefixes=0, complete=0, peak=0)
    products = []
    if not lang.total:
        return products, "empty hint"
    queue = [(-lang.upper(lang.start, 0, depth), 0, 0, 0, (), lang.start, 0, depth)]
    best = None
    while queue:
        stats["peak"] = max(stats["peak"], len(queue))
        bound, _, _, _, path, slots, seen, left = heapq.heappop(queue)
        if best is not None and best >= -bound:
            return products, "bounded"
        for rule, labels in lang.choices(slots[0]):
            budget = left - int(rule.param is None)
            if budget < 0:
                continue
            if stats["prefixes"] >= limit:
                return products, "prefix limit"
            stats["prefixes"] += 1
            if stats["prefixes"] % 32 == 1:
                remaining()
            now = seen | labels
            pending = rule.children + slots[1:]
            score = lang.upper(pending, now, budget)
            if best is not None and best >= score:
                continue
            prefix = (*path, rule)
            if pending:
                # The unique serial prevents a comparison of two rule objects.
                heapq.heappush(
                    queue,
                    (
                        -score,
                        (now & ~lang.target).bit_count(),
                        -(now & lang.target).bit_count(),
                        stats["prefixes"],
                        prefix,
                        pending,
                        now,
                        budget,
                    ),
                )
                continue
            stats["complete"] += 1
            try:
                match = accepts(prefix)
            except Fault as e:
                if e.code == "limit" and e.info.get("resource") == "component evaluations":
                    return products, "component limit"
                raise
            if match:
                products.append((expression(prefix), score))
                best = score
    return products, "exhausted"
