"""Description of small stateful applications used in a controlled edit study."""

import itertools
from dataclasses import dataclass

from axiom.flow import STDIO, resolve


def fields(text):
    pairs = []
    for field in text.split():
        name, limit = field.split(":")
        pairs.append((name, None if limit == "bool" else int(limit)))
    return tuple(pairs)


def names(text):
    return [n for n, _ in fields(text)]


def types(text):
    return " ".join(n + (":bool" if cap is None else ":u32") for n, cap in fields(text))


def bound(text):
    return " and ".join(f"{n} <= {cap}" for n, cap in fields(text) if cap is not None) or "True"


def domain(text):
    return itertools.product(
        *[(False, True) if n is None else range(n + 1) for _, n in fields(text)]
    )


@dataclass(frozen=True)
class Rule:
    name: str
    condition: str
    code: int
    writes: tuple


def rule(name, condition, code, **writes):
    return Rule(name, condition, code, tuple(writes.items()))


@dataclass(frozen=True)
class Change:
    request: str
    history: tuple
    rule: str
    desired: str


def change(request, rule_name, target, *frames):
    return Change(request, frames, rule_name, target)


@dataclass(frozen=True)
class Application:
    family: str
    name: str
    description: str
    inputs: str
    state: str
    rules: tuple
    changes: tuple
    ordered: tuple = ()

    @property
    def invariant(self):
        conditions = [bound(self.state)]
        types_by_name = dict(fields(self.state))
        for a, b in self.ordered:
            conditions.append(f"(not {a} or {b})" if types_by_name[a] is None else f"{a} <= {b}")
        return " and ".join(conditions)

    def states(self):
        for state in domain(self.state):
            row = dict(zip(names(self.state), state, strict=True))
            if all(row[a] <= row[b] for a, b in self.ordered):
                yield state

    def flow(self):
        metric = names(self.state)[0]
        doc = {
            "flow": 1,
            "name": self.name,
            "schema": 1,
            "effects": list(STDIO),
            "input": types(self.inputs),
            "output": f"code:u32 {metric}:u32",
            "requires": bound(self.inputs),
            "ensures": f"out_{metric} == new_{metric}",
            "table": [
                {
                    "name": "record",
                    "rows": 1,
                    "key": "0",
                    "fields": types(self.state),
                    "invariant": self.invariant,
                }
            ],
            "rule": [
                {
                    "name": r.name,
                    "when": r.condition,
                    "set": dict(r.writes),
                    "emit": [str(r.code), f"new_{metric}"],
                }
                for r in self.rules
            ],
        }
        return resolve(doc)
