"""Authoring helpers for 044. Reference implementations never enter the editor."""

import itertools
from dataclasses import asdict, dataclass

INPUTS = tuple(itertools.product(range(256), (False, True)))


@dataclass(frozen=True)
class Api:
    name: str
    py: str
    rs: str
    high: int = 255
    limit: int = 255


def cap(name, k):
    return Api(name, f"min(n, {k})", f"n.min({k})", k)


def scale(name, k, limit=None):
    if limit is None:
        limit = 255 // k
    return Api(name, f"n * {k}", f"n * {k}", k * limit, limit)


def add(name, k, limit=None):
    if limit is None:
        limit = 255 - k
    return Api(name, f"n + {k}", f"n + {k}", k + limit, limit)


def shift(name, k):
    return Api(name, f"max(n, {k}) - {k}", f"n.saturating_sub({k})", 255 - k)


def divide(name, k, limit=255):
    return Api(name, f"n // {k}", f"n / {k}", limit // k, limit)


def modulo(name, k):
    return Api(name, f"n % {k}", f"n % {k}", k - 1)


def ceiling(name, k):
    return Api(name, f"0 if n == 0 else (n - 1) // {k} + 1", f"n.div_ceil({k})", (255 + k - 1) // k)


def chain(path):
    value = "n"
    for name in path.split():
        value = f"api.{name}({value})"
    return value


@dataclass(frozen=True)
class Feature:
    text: str
    py: str
    rs: str


@dataclass(frozen=True)
class Project:
    slug: str
    family: str
    description: str
    first: Api
    second: Api
    providers: tuple[Api, ...]
    paths: tuple[str, str]
    work: tuple[Feature, Feature]
    oracle: object

    def document(self):
        a, b = self.first.name, self.second.name
        return dict(
            app=self.slug,
            family=self.family,
            description=self.description,
            old=[asdict(self.first), asdict(self.second)],
            api=[asdict(item) for item in self.providers],
            initial={"py": f"{b} if flag else {a}", "rs": f"if flag {{ {b} }} else {{ {a} }}"},
        )

    def reference(self, lang, version):
        if not version:
            return dict(decision=self.document()["initial"]["rs" if lang == "rust" else "py"])
        change = self.work[version - 1]
        a, b = (chain(p) for p in self.paths)
        if lang == "rust":
            a, b = a.replace("api.", "api::"), b.replace("api.", "api::")
        return {
            self.first.name: a,
            self.second.name: b,
            "decision": change.rs if lang == "rust" else change.py,
        }

    def expected(self):
        results = [self.oracle(n, flag) for n, flag in INPUTS]
        if any(
            len(row) != 5 or any(type(v) is not int or not 0 <= v <= 255 for v in row)
            for row in results
        ):
            raise ValueError("oracle result")
        by_input = [(a, b) for a, b, *_ in results]
        if by_input[::2] != by_input[1::2]:
            raise ValueError("adapter depends on flag")
        return [list(p) for p in by_input[::2]], list(
            map(list, zip(*(v[2:] for v in results), strict=True))
        )


def applications():
    from . import access, agenda, media, operations, storage

    projects = (
        *access.cases(),
        *agenda.cases(),
        *media.cases(),
        *operations.cases(),
        *storage.cases(),
    )
    if len({c.slug for c in projects}) != len(projects) or len(projects) != 20:
        raise ValueError("coverage")
    return projects
