"""Keep ordering, target-directed search and the cost of combining both explicit."""

import time
from fractions import Fraction

from axiom.hints import Vocabulary
from axiom.questions import initial
from axiom.wiring import Wiring

from ..hints.search import LIMIT_MS, Material, Pool
from .trees import Language, explore, matches


def reader(work):
    return Vocabulary(
        work.goal.names, [name for name in work.module.units if name not in work.excluded]
    )


class Ordered(Pool):
    def prepare_library(self):
        issue = super().prepare_library()
        if issue:
            return issue
        evidence = reader(self).read(self.draft)
        order = list(dict.fromkeys(evidence.order))
        old = self.space.api
        preferred = sorted(old, key=lambda x: order.index(x[0]) if x[0] in order else len(order))
        args = tuple(self.examples), self.method
        if initial(self.goal, old, *args) != initial(self.goal, preferred, *args):
            raise ValueError("changed the probes")
        self.space.api = preferred
        return None


class Bound(Wiring):
    def propose(self):
        issue = self.prepare_library()
        if issue:
            return issue
        self.space.tests.extend(self.examples)
        vocab = reader(self)
        hint = vocab.read(self.draft)
        lang = Language(self.goal, self.space.api, hint)
        labels = tuple(self.examples.values())
        products, stop = explore(
            lang, lambda path: matches(self.space, path, labels), self.remaining, self.stats
        )
        terms = []
        for text, score in products:
            found = vocab.read(text)
            if score != Fraction(
                2 * len(found.links & hint.links), len(found.links) + len(hint.links)
            ):
                raise ValueError("inconsistent score")
            terms.append((text, found))
        self.remaining()
        return dict(status="rankable", vocab=vocab, terms=terms, stop=stop)


def prepare(cls, doc, target, examples, draft, ms):
    start = time.monotonic()
    work = cls(doc, target, examples, None, "mixed", max(0, int(LIMIT_MS - ms)))
    work.draft = draft
    result = work.run()
    if result["status"] != "rankable" and result.get("code") != "timeout":
        raise RuntimeError(("unavailable search", result.get("code")))
    stats = result["search"]
    material = Material(
        result.get("vocab", reader(work)),
        result.get("terms", []),
        ms + (time.monotonic() - start) * 1000,
        result["solver_calls"],
        stats.get("examined", 0),
        result.get("stop", "timeout"),
    )
    return material, {k: stats.get(k, 0) for k in ("prefixes", "peak", "complete")}


def union(full, bound):
    start = time.monotonic()
    seen = {text for text, _ in full.terms}
    items = [*full.terms, *(p for p in bound.terms if p[0] not in seen)]
    return Material(
        full.vocab,
        items,
        full.ms + bound.ms + (time.monotonic() - start) * 1000,
        full.queries + bound.queries,
        full.examined,
        "timeout" if "timeout" in (full.stop, bound.stop) else full.stop + " + " + bound.stop,
    )
