"""Conventional control. Compose complete byte tables from the isolated Python APIs."""

import tempfile
from pathlib import Path

from ..sandbox import execute as isolated
from .conventional import py_functions

BUDGET = 24576
DEPTH = 5


def tables(task):
    """No solver or target feature. Derive even the old answers from ordinary Python."""
    body = ["class current:", py_functions(task["api"]), "class old:", py_functions(task["old"])]
    for package, records in (("current", task["api"]), ("old", task["old"])):
        for s in records:
            body.append(
                f"print(*({package}.{s['name']}(x) if x <= {s['limit']} else -1 for x in range(256)))"
            )
    with tempfile.TemporaryDirectory() as work:
        candidate = Path(work) / "library.py"
        candidate.write_text("\n".join(body) + "\n", encoding="utf-8")
        run = isolated(candidate, "python", b"")
    if run.status != "ok":
        raise RuntimeError("unavailable conventional tables")
    result = []
    for line in run.stdout.splitlines():
        row = tuple(map(int, line.split()))
        if len(row) != 256 or not all(-1 <= v <= 255 for v in row):
            raise ValueError("invalid table")
        result.append(row)
    api = sorted((f["name"], t) for f, t in zip(task["api"], result[:-2], strict=True))
    return api, {f["name"]: t for f, t in zip(task["old"], result[-2:], strict=True)}


def solve(api, target):
    # All wrappers are unary and strict. A missing value at a single legal
    # input invalidates every outer call containing the same subterm.
    identity = tuple(range(256))
    level = [(identity, "n")]
    seen = {identity}
    tried = 0
    for _ in range(DEPTH):
        new = []
        for name, table in api:
            for current, expr in level:
                if tried >= BUDGET:
                    return None, tried
                tried += 1
                values = tuple(table[i] for i in current)
                if -1 in values:
                    continue
                call = f"api.{name}({expr})"
                if values == target:
                    return call, tried
                if values not in seen:
                    new.append((values, call))
                    seen.add(values)
        level = new
    return None, tried


def search(task):
    api, targets = tables(task)
    count = 0
    edits = {}
    for name in sorted(targets):
        term, tried = solve(api, targets[name])
        count += tried
        if term is None:
            return dict(slots={}, examined=count, status="exhausted", solver_calls=0, solver_ns=0)
        edits[name] = term
    return dict(slots=edits, examined=count, status="exhaustive", solver_calls=0, solver_ns=0)
