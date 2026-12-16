"""Read names as soft evidence. Never parse a draft as executable source."""

import re
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from .call_expr import MAX_TEXT
from .core import Fault

TOKEN = re.compile(r"[A-Za-z_][A-Za-z_0-9]*(?:(?:\.|::)[A-Za-z_][A-Za-z_0-9]*)*|[()\S]")
MAX_DEPTH = 64
MAX_NAMES = 256


@dataclass(frozen=True, slots=True)
class Evidence:
    order: tuple
    names: frozenset
    links: frozenset


class Vocabulary:
    """Qualified names have priority. Never guess an ambiguous short name."""

    def __init__(self, names, library):
        self.inputs = set(names)
        self.functions = set(library)
        short = defaultdict(list)
        for k in self.functions:
            short[k.rsplit(".", 1)[-1]].append(k)
        self.short = {k: v[0] for k, v in short.items() if len(v) == 1}

    def read(self, text):
        if not isinstance(text, str) or len(text) > MAX_TEXT:
            return Evidence((), frozenset(), frozenset())
        tokens = [s.replace("::", ".") for s in TOKEN.findall(text)]
        order = []
        parents = [None]
        edges = set()
        i = 0
        while i < len(tokens) and len(order) < MAX_NAMES:
            t = tokens[i]
            i += 1
            if t == ")":
                if len(parents) > 1:
                    parents.pop()
                continue
            if t == "(":
                if len(parents) > MAX_DEPTH:
                    break
                parents.append(parents[-1])
                continue
            call = (
                i < len(tokens)
                and tokens[i] == "("
                and t[0].isascii()
                and (t[0].isalpha() or t[0] == "_")
            )
            fn = t if t in self.functions else self.short.get(t)
            name = fn if call or t not in self.inputs else t
            if name is not None:
                order.append(name)
                if parents[-1] is not None:
                    edges.add((parents[-1], name))
            if call:
                if len(parents) > MAX_DEPTH:
                    break
                i += 1
                parents.append(name)
        names = frozenset(order)
        return Evidence(tuple(order), names, names.union(edges))


def validate(text):
    if not isinstance(text, str):
        raise Fault("usage", expected="one hint string")
    if len(text) > MAX_TEXT:
        raise Fault("limit", resource="hint characters", maximum=MAX_TEXT)


def advice(names, library, options, text):
    """Explain a read-only preference over an already verified menu."""
    validate(text)
    vocab = Vocabulary(names, library)
    hint = vocab.read(text)
    scores = {}
    weights = []
    for item in options:
        other = vocab.read(item["expression"])
        common = len(hint.links & other.links)
        total = len(hint.links) + len(other.links)
        choice = item["choice"]
        scores[choice] = Fraction(2 * common, total) if common else Fraction()
        weights.append(dict(choice=choice, matched=common, combined=total))
    order = sorted(scores, key=scores.get, reverse=True)
    maximum = scores[order[0]] if order else Fraction()
    tied = [i for i in order if scores[i] == maximum] if maximum else []
    return dict(
        method="links",
        names=len(hint.names),
        edges=len(hint.links) - len(hint.names),
        weights=weights,
        order=order,
        best=tied,
        preferred=tied[0] if tied else None,
    )
