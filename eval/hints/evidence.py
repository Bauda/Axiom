"""Read names as soft evidence. Never parse a draft as executable source."""

import heapq
import re
from collections import defaultdict
from dataclasses import dataclass

from axiom.call_expr import MAX_TEXT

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


def ranked(rows, hint, method, count):
    """Stable top-k over (expression, evidence) pairs. Empty evidence retains order."""
    if method not in ("names", "links", "order"):
        raise ValueError("ranking method")
    if not hint.order:
        return rows[:count]
    features = getattr(hint, method)
    positions = defaultdict(int)
    if method == "order":
        for i, t in enumerate(features):
            positions[t] |= 1 << i

    def score(row):
        wanted = getattr(row[1], method)
        if method == "order":
            # Bit i marks an increase in LCS length at column i.
            bits = 0
            for t in wanted:
                both = positions.get(t, 0) | bits
                bits = both & ~(both - ((bits << 1) | 1))
            same = bits.bit_count()
        else:
            same = len(features.intersection(wanted))
        return 2 * same / (len(features) + len(wanted))

    return heapq.nlargest(count, rows, key=score)
