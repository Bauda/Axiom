"""Advisory ranking for scoped changes and relative quantities.

The words in a request affect priority only. A fact must hold at the trace
point, and an edit still has to satisfy the normal checks before use.
"""

import itertools
import re
from dataclasses import replace

from .core import BOUNDS, Expr, Fault
from .evaluate import evaluate
from .guard_edits import COMPARE, tokens
from .guard_patch import MAX_TERMS, Test, combine, negate, numbers
from .guard_path import Paths, next_facts

# Evidence following these markers often describes preserved behavior or an
# incidental condition on an example. The example itself is always mandatory.
SECONDARY = re.compile(
    r"\b(?:even (?:if|when|with)|keep|preserve|whether|regardless|otherwise|still)\b",
    re.I,
)
ORDER = {
    "after",
    "before",
    "ahead",
    "behind",
    "decrease",
    "increase",
    "earlier",
    "later",
    "higher",
    "lower",
    "greater",
    "smaller",
    "larger",
    "past",
    "strictly",
    "exceed",
    "below",
    "above",
}
EQUALITY = {"equal", "same", "match", "exact", "exactly", "tie", "whole", "unchanged", "identical"}
DISTINCT = {"different", "unequal", "differ", "distinct", "mismatch"}
SYMMETRIC = {"gap", "lead", "apart", "difference", "distance", "margin"}
GAP = SYMMETRIC | {"unit", "step", "fall", "rise", "skip", "past", "short", "within"}
ADJACENT = {"before", "after", "advance", "reach", "next", "adjacent", "previous"}


def forms(word):
    # Short spelling variants, without an unbounded or language-specific dictionary.
    yield word
    if len(word) > 4 and word.endswith("ies"):
        yield word[:-3] + "y"
    if len(word) > 5 and word.startswith("non"):
        yield word[3:]
    if len(word) > 5 and word.startswith("un"):
        yield word[2:]
    for suffix in ("s", "es", "ed", "ing", "al"):
        stem = word.removesuffix(suffix)
        if stem != word and len(stem) >= 3:
            yield stem
            if suffix in ("ed", "ing", "al"):
                yield stem + "e"


def roots(words):
    return {f for w in words for part in w.split("_") for f in forms(part) if len(f) > 1}


def constant_under_tag(term, context, tags):
    """Three-valued filter for redundant siblings. It grants no proof."""
    if term.op == "not":
        child = constant_under_tag(term.args[0], context, tags)
        return None if child is None else not child
    if term.op in ("and", "or"):
        a, b = (constant_under_tag(c, context, tags) for c in term.args)
        enough = term.op == "or"
        if enough in (a, b):
            return enough
        return None if None in (a, b) else not enough
    if term.op in COMPARE:
        a, b = term.args
        if (a in tags and b.op == "lit") or (b in tags and a.op == "lit"):
            return evaluate(term, context, "when")
    return None


def number(ty, value):
    return Expr("lit", ty, value=value)


def distance(x, y):
    # Distance must fit too. Keep this in the normal typed and checked core.
    return Expr("sub", x.ty, (Expr("max", x.ty, (x, y)), Expr("min", x.ty, (x, y))))


class Relative(Paths):
    def __init__(self, flow, request, budget, regions, counts, *, relations):
        super().__init__(flow, request, budget, regions, counts, ground=True)
        self.relations = relations
        self.main = SECONDARY.split(request, maxsplit=1)[0].strip() or request
        self.vocab = tokens(re.sub(r"\bcodes?\s+[0-9]+\b", "", self.main, flags=re.I))
        self.words = roots(self.vocab)
        self.named = {x for x in self.args if roots([self.labels[x.value]]) & self.words}
        self.digits = numbers(self.vocab)
        self.quantity = self.zero << 6

    def quantities(self, old, context, options):
        quantities = []
        fields = [x for x in self.args if x.ty in BOUNDS and x not in self.tags][:12]
        for x in fields:
            quantities.append((x, context[x.value]))
        # Reuse an existing amount, e.g. a running total, without distributing
        # through or discarding any of its checked arithmetic.
        bounds = []
        for _, atom in old.walk():
            if atom.op not in COMPARE:
                continue
            a, b = atom.args
            if a.ty == "bool" or a in self.tags or b in self.tags:
                continue
            bounds.append((a, b))
            for x in (a, b):
                if x.op not in ("add", "sub") or len(quantities) >= 16:
                    continue
                try:
                    value = evaluate(x, context, "when")
                except Fault:
                    continue
                if (x, value) not in quantities:
                    quantities.append((x, value))
        order = bool(self.words & ORDER)
        differs = bool(self.words & DISTINCT)
        equality = bool(self.words & EQUALITY)
        gap = self.words & GAP
        adjacent = self.words & ADJACENT
        prices = {}
        for (x, a), (y, b) in itertools.combinations(quantities, 2):
            if x.ty != y.ty or x == y:
                continue
            high, low = (x, y) if a >= b else (y, x)
            d = abs(a - b)
            pair = (x, y) in bounds or (y, x) in bounds
            origin = 0 if pair or x in self.named or y in self.named else 2
            signals = self.quantity
            if a == b and equality:
                prices[combine("eq", x, y)] = (origin + 1, signals | self.relation)
            if a != b and differs:
                prices[combine("ne", x, y)] = (origin + 1, signals)
            if a != b and order:
                prices[combine("lt", low, high)] = (origin + 1, signals)
            if not d:
                continue
            # A request to move a boundary by one position can be expressed
            # with a strict comparison on the original endpoints plus a gap.
            thresholds = set(self.digits) if gap else set()
            if pair and adjacent:
                thresholds.add(1)
            for n in sorted(thresholds):
                if n < 1 or n > BOUNDS[x.ty][1]:
                    continue
                op = "eq"
                if "at least" in self.main.lower() or "at minimum" in self.main.lower():
                    op = "ge"
                elif "more than" in self.main.lower() or "greater than" in self.main.lower():
                    op = "gt"
                elif "at most" in self.main.lower() or "within" in self.words:
                    op = "le"
                if not {"eq": d == n, "ge": d >= n, "gt": d > n, "le": d <= n}[op]:
                    continue
                delta = combine(op, distance(x, y), number(x.ty, n))
                if not self.words & SYMMETRIC:
                    delta = combine("and", combine("lt", low, high), delta)
                prices[delta] = (origin, signals | self.literal | self.boundary)
        for atom, (cost, flags) in prices.items():
            previous = options.get(atom)
            if previous:
                flags |= previous.signals
            options[atom] = Test(atom, cost, flags, ("quantity",))
        return bool(prices)

    def contextual(self, index, context, needed, terms, required):
        # A morphological match can make a flag relevant even if it missed
        # the initial shortlist. Respect the ordinary implication filters.
        initial = {t.expr: t for t in terms}
        for x in self.args:
            if x.ty == "bool" and x in self.named:
                atom = x if context[x.value] else negate(x)
                initial[atom] = Test(atom, 1, 1 << x.value, ("field", x))
        terms, required = super().contextual(
            index, context, needed, list(initial.values()), required
        )
        old = self.flow.rules[index].guard
        known = set()
        for atom in next_facts(self.flow, index, context):
            x = atom.args[0] if atom.op == "not" else atom
            if x.ty == "bool" and x.op == "var":
                known.add(x)
        options = {t.expr: t for t in terms}
        for atom, t in list(options.items()):
            # Siblings contribute high marker bits. Keep the predicate itself
            # available when a request refers to a different branch.
            markers = t.signals & ~(2 * self.zero - 1)
            if markers and (
                constant_under_tag(atom, context, self.tags) is True
                or (not needed and not any(x in self.named for _, x in atom.walk()))
            ):
                required &= ~markers
                options[atom] = replace(t, price=max(t.price, 5), signals=t.signals & ~markers)
        for x in self.args:
            if x.ty != "bool":
                continue
            flag = 1 << x.value
            atom = x if context[x.value] else negate(x)
            required &= ~flag
            # An implied fact removed by the path analysis needs no new test.
            if atom in options and (
                x in self.named
                or (
                    not needed
                    and x in known
                    and self.words & {"priority", "precedence", "simultaneous"}
                )
            ):
                t = options[atom]
                options[atom] = replace(t, price=1, signals=t.signals | flag)
                required |= flag
        if not (set(self.digits) - {0, 1}):
            required &= ~self.literal
        if "missing" in self.words or "empty" in self.words:
            required |= self.zero
        elif not self.words & {"positive", "zero", "nonempty", "nonzero"}:
            required &= ~self.zero
        if not self.words & EQUALITY:
            required &= ~self.relation
        if self.relations and self.quantities(old, context, options):
            required |= self.quantity

        def price(t):
            return (t.price, -(t.signals & required).bit_count(), t.expr.text(self.labels))

        return sorted(options.values(), key=price)[:MAX_TERMS], required
