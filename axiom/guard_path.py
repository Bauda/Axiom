"""Rank small guard exceptions using the surrounding program and public examples."""

from dataclasses import replace

from .core import BOUNDS, Expr, Fault
from .evaluate import evaluate
from .flow import names
from .guard_edits import COMPARE, Edit, discriminants, replace_arg, tokens, variables
from .guard_patch import MAX_TERMS, ORDINAL, Test, combine, implied, mentions, negate, numbers, stem
from .guard_region import Region


def sibling_facts(term, context, needed):
    """Terms already on the desired side of a conjunction or disjunction.

    To turn P and Q on at (True, False), consider retaining P. To turn
    P or Q off at (True, False), consider retaining the exclusion of Q.
    """
    if term.op == "not":
        yield from sibling_facts(term.args[0], context, not needed)
    elif term.op in ("and", "or"):
        for child in term.args:
            try:
                holds = evaluate(child, context, "when")
            except Fault:
                # A child skipped by the old guard might be undefined.
                continue
            if holds != needed:
                yield from sibling_facts(child, context, needed)
            elif (term.op == "and") == needed:
                yield child if needed else negate(child)


def next_facts(flow, index, context):
    """Conditions selecting the action if the inspected guard falls through."""
    for rule in flow.rules[index + 1 :]:
        try:
            if evaluate(rule.guard, context, "when"):
                yield from implied(rule.guard, True)
                break
        except Fault:
            # The full counterfactual replay will reject this site.
            break


class Paths:
    def __init__(self, flow, request, budget, regions, counts, *, ground):
        self.flow = flow
        self.budget = budget
        self.regions = regions
        self.counts = counts
        self.ground = ground
        self.fixed = {}
        self.args = variables(flow.scope)
        self.labels = names(flow.scope)
        self.tags = set(discriminants(flow))
        self.vocab = tokens(request)
        self.words = self.vocab | {stem(w) for w in self.vocab}
        self.named = {x for x in self.args if mentions(self.labels[x.value], self.words)}
        self.digits = numbers(self.vocab)
        self.boundary = 1 << len(self.args)
        self.literal = self.boundary << 1
        self.relation = self.boundary << 2
        self.zero = self.boundary << 3

    def forced(self, index, needed, tag, value):
        # Only a total equality between an input field and a literal.
        # This query cannot discharge any safety or coverage condition.
        key = (index, needed, tag, value)
        if key not in self.fixed:
            if index not in self.regions:
                self.regions[index] = Region(self.flow, index, self.budget)
            r = self.regions[index]
            self.fixed[key] = (
                self.budget.query(
                    r.domain, r.entry, r.original != needed, r.context[tag.value] != value
                )
                is None
            )
            self.counts["tag_queries"] += 1
        return self.fixed[key]

    def contextual(self, index, context, needed, terms, required):
        old = self.flow.rules[index].guard
        known = set(implied(old, not needed))
        for rule in self.flow.rules[:index]:
            known.update(implied(rule.guard, False))
        options = {t.expr: t for t in terms}
        for tag in sorted(self.tags, key=lambda x: x.value):
            n = context[tag.value]
            fact = combine("eq", tag, Expr("lit", tag.ty, value=n))
            if fact not in options:
                continue
            if self.forced(index, needed, tag, n):
                known.add(fact)
                required &= ~options.pop(fact).signals
                self.counts["implied_tags"] += 1
            elif tag in self.named and n in self.digits:
                t = options[fact]
                options[fact] = replace(t, signals=t.signals | self.literal)
        if self.ground:
            required = self.cuts(index, context, options, required)
        marker = self.zero << 1
        seen = set()
        for atom in sibling_facts(old, context, needed):
            if atom in seen or atom in known or atom.op == "lit" or sum(1 for _ in atom.walk()) > 9:
                continue
            seen.add(atom)
            t = options.get(atom, Test(atom, 4, 0, ("sibling", atom)))
            options[atom] = replace(t, price=1, signals=t.signals | marker)
            required |= marker
            marker <<= 1
            if len(seen) >= 3:
                break
        for atom in next_facts(self.flow, index, context):
            if atom in known or atom.op == "lit":
                continue
            # A neighboring boolean can identify the intended fall-through
            # even if the request uses different words for the field.
            x = atom.args[0] if atom.op == "not" else atom
            if x.op == "var" and x.ty == "bool":
                t = options.get(atom, Test(atom, 1, 1 << x.value, ("field", x)))
                options[atom] = replace(t, price=1)
        for atom in known:
            if atom in options:
                required &= ~options.pop(atom).signals
        ordered = sorted(options.values(), key=lambda t: (t.price, t.expr.text(self.labels)))
        return ordered[:MAX_TERMS], required

    def boundaries(self, old, context):
        # A request naming both sides of a comparison at equality
        # can often be satisfied by changing just the inclusive bound.
        dual = {"lt": "le", "le": "lt", "gt": "ge", "ge": "gt"}

        def visit(e):
            if e.op in dual and all(a in self.named for a in e.args):
                left, right = e.args
                if context[left.value] == context[right.value]:
                    yield replace(e, op=dual[e.op])
            for i, child in enumerate(e.args):
                for candidate in visit(child):
                    yield replace_arg(e, i, candidate)

        if self.ground:
            for expr in visit(old):
                yield Edit(expr, 0, "boundary")

    def cuts(self, index, context, options, required):
        old = self.flow.rules[index].guard
        used = {x for _, x in old.walk() if x.op == "var"}
        ordinal = {i - 1 for i, word in enumerate(ORDINAL) if i and word in self.vocab}
        for x in self.args[:24]:
            if x.ty == "bool" or x in self.tags or x not in self.named | used:
                continue
            for cut in sorted(set(self.digits) | ordinal):
                if cut > BOUNDS[x.ty][1]:
                    continue
                value = context[x.value]
                op = "eq" if value == cut else ("lt" if value < cut else "gt")
                atom = combine(op, x, Expr("lit", x.ty, value=cut))
                price = 1 if x in self.named else 2
                if x not in used:
                    price += 1
                t = options.get(atom, Test(atom, price, 0, ("threshold", x)))
                flags = t.signals | self.literal
                if x in used and cut:
                    flags |= self.boundary
                if cut == 0:
                    flags |= self.zero
                options[atom] = replace(t, price=min(price, t.price), signals=flags)
        for _, atom in old.walk():
            if atom.op not in COMPARE:
                continue
            a, b = atom.args
            if a.ty == "bool" or a in self.tags or b in self.tags:
                continue
            if b.op == "add" and b.args[1].op == "lit" and a.op == "var":
                # A request can change a distance by a small explicit amount.
                x = b.args[0]
                try:
                    v = evaluate(x, context, "when")
                except Fault:
                    continue
                diff = context[a.value] - v
                if diff in self.digits and 0 <= diff <= BOUNDS[a.ty][1]:
                    fact = combine("eq", Expr("sub", a.ty, (a, x)), Expr("lit", a.ty, value=diff))
                    options[fact] = Test(fact, 1, self.literal | self.boundary, ("distance", a, x))
        return required
