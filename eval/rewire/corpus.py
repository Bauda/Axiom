"""Development task descriptions. Only admission and scoring need the oracles."""

from dataclasses import dataclass
from itertools import product


def fields(args):
    return [(arg.split(":")[0], arg.split(":")[1] if ":" in arg else "u8") for arg in args.split()]


@dataclass(frozen=True)
class Api:
    name: str
    args: str
    meaning: str
    ax: str
    py: str
    rs: str
    ret: str = "u8"
    pre: str = "true"
    post: str = "true"

    def record(self):
        params = fields(self.args)
        names = ", ".join(n for n, _ in params)
        formal = " ".join(f"{n}:{t}" for n, t in params)
        signature = f"def {self.name} {formal} -> {self.ret} effects pure"
        rust = ", ".join(f"{n}: {t}" for n, t in params)
        return dict(
            name=self.name,
            description=f"api.{self.name}({names}) -> {self.ret} = {self.meaning}",
            ax=f"{signature} pre {self.pre} post {self.post} body {self.ax}",
            py=f"def {self.name}({names}): return {self.py}",
            rs=f"pub fn {self.name}({rust}) -> {self.ret} {{ {self.rs} }}",
        )


@dataclass(frozen=True)
class Change:
    text: str
    expression: str
    oracle: object


@dataclass(frozen=True)
class App:
    slug: str
    family: str
    description: str
    limits: dict
    result: str
    api: tuple
    old: Change
    changes: tuple

    def inputs(self):
        domains = [(False, True) if top is None else range(top + 1) for top in self.limits.values()]
        return list(product(*domains))

    def document(self):
        params = [(name, "bool" if top is None else "u8") for name, top in self.limits.items()]
        formal = " ".join(f"{n}:{t}" for n, t in params)
        terms = [
            f"le {n} {limit}"
            for n, limit in self.limits.items()
            if limit is not None and limit < 255
        ]
        pre = "true" if not terms else "and " * (len(terms) - 1) + " ".join(terms)
        contract = f"{formal} -> {self.result} effects pure pre {pre} post true"
        api = [a.record() for a in self.api]
        return dict(
            app=self.slug,
            family=self.family,
            description=self.description,
            params=[list(pair) for pair in params],
            limits=list(self.limits.values()),
            result=self.result,
            old=self.old.expression,
            initial=self.old.text,
            target="policy.select",
            contract=contract,
            api=api,
        )


def applications():
    from .calendar import SCHEDULING
    from .codec import DATA
    from .commerce import PRICING
    from .display import PRESENTATION
    from .state import STATE

    return PRICING + SCHEDULING + STATE + DATA + PRESENTATION
