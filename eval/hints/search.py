"""Preselect from public examples and typed call trees. No private tests."""

import time
from dataclasses import dataclass

from axiom.call_expr import display
from axiom.compose import MAX_PROPOSALS
from axiom.core import Fault
from axiom.questions import initial
from axiom.wiring import Wiring, connect

from .evidence import Vocabulary, ranked

LIMIT_MS = 6000


class Pool(Wiring):
    """Keep promising terms before the ordinary six-option truncation."""

    def propose(self):
        issue = self.prepare_library()
        if issue:
            return issue
        self.space.tests.extend(
            initial(self.goal, self.space.api, tuple(self.examples), self.method)
        )
        vocab = Vocabulary(
            self.goal.names, [name for name in self.module.units if name not in self.excluded]
        )
        terms = []
        stop = "exhausted"
        try:
            for t in self.space.matching(tuple(self.examples.values())):
                expression = display(t)
                terms.append((expression, vocab.read(expression)))
        except Fault as e:
            if e.code != "limit" or e.info.get("resource") not in (
                "typed call trees",
                "component evaluations",
            ):
                raise
            stop = e.info["resource"]
        self.remaining()
        return dict(status="rankable", vocab=vocab, terms=terms, stop=stop)


@dataclass
class Material:
    vocab: Vocabulary
    terms: list
    ms: float
    queries: int
    examined: int
    stop: str


def prepare(doc, target, examples, *, initial_ms=0.0, limit=LIMIT_MS):
    before = time.monotonic()
    work = Pool(doc, target, examples, None, "mixed", max(0, int(limit - initial_ms)))
    result = work.run()
    if result["status"] in ("unsupported", "inconsistent") or result.get("code") == "solver_error":
        raise RuntimeError(("pool", result.get("code")))
    if result["status"] != "rankable" and result.get("code") != "timeout":
        raise ValueError(("invalid original", result["status"]))
    return Material(
        result.get("vocab", Vocabulary((), ())),
        result.get("terms", []),
        initial_ms + (time.monotonic() - before) * 1000,
        result["solver_calls"],
        result["search"].get("examined", 0),
        result.get("stop", "timeout"),
    )


def shortlist(menu, names, library):
    before = time.monotonic()
    vocab = Vocabulary(names, library)
    terms = [(o["expression"], vocab.read(o["expression"])) for o in menu["options"]]
    return Material(
        vocab,
        terms,
        (menu["seconds"] + time.monotonic() - before) * 1000,
        menu["solver"],
        0,
        "menu",
    )


def select(doc, target, examples, material, guide, method, *, limit=LIMIT_MS):
    """The full cost of preparation is charged again even if shared across guides."""
    start = time.monotonic()
    hint = material.vocab.read(guide)
    tries = 0
    checks = 0
    expression = snapshot = None
    status = "exhausted"
    ordered = (
        material.terms[:1]
        if method == "first"
        else ranked(
            material.terms,
            hint,
            {"keywords": "names", "small": "links"}.get(method, method),
            MAX_PROPOSALS,
        )
    )
    rank_ms = (time.monotonic() - start) * 1000

    def elapsed():
        return material.ms + (time.monotonic() - start) * 1000

    for expr, _ in ordered:
        remaining = int(limit - elapsed())
        if remaining <= 0:
            status = "timeout"
            break
        tries += 1
        proof = connect(doc, target, expr, examples, timeout_ms=remaining)
        checks += proof.get("solver_calls", 0)
        if (
            proof["status"] in ("inconsistent", "unsupported")
            or proof.get("code") == "solver_error"
        ):
            raise RuntimeError(("failed recheck", proof.get("code")))
        if proof["status"] == "proved":
            if proof["tested"] != len(examples["examples"]) or expr != proof["expression"]:
                raise RuntimeError("verified projection changed")
            status = "proved"
            expression, snapshot = expr, proof["snapshot"]
            break
        if proof.get("code") == "timeout":
            status = "timeout"
            break
    ms = elapsed()
    if ms >= limit or material.stop == "timeout":
        expression = snapshot = None
        status = "timeout"
    return dict(
        expression=expression,
        snapshot=snapshot,
        status=status,
        mentions=len(hint.order),
        names=len(hint.names),
        edges=len(hint.links) - len(hint.names),
        pool=len(material.terms),
        examined=material.examined,
        stop=material.stop,
        trials=tries,
        queries=checks + material.queries,
        prep_ms=material.ms,
        rank_ms=rank_ms,
        search_ms=ms,
    )
