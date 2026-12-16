"""Render the existing project. No grading code or private oracle imports."""

import json
from pathlib import Path

from axiom.call_expr import read
from axiom.components import render
from axiom.compose import Search, amended
from axiom.modules import resolve

PUBLIC = Path("research/035-public.json")
MENUS = Path("research/035-menus.json")


def project(task):
    name = task["target"]
    names = [n for n, _ in task["params"]]
    header = task["contract"]
    doc = dict(
        format=1,
        entry="service.emit",
        bindings={
            name: f"def select {header} body ?",
            "service.emit": dict(
                signature=f"def emit {header}",
                let=[["answer", name, *names]],
                body="answer",
            ),
            **{"api." + a["name"]: a["ax"] for a in task["api"]},
        },
    )
    builder = Search(doc, name, 6000, "hybrid")
    term = read(task["old"], builder.goal, builder.module, builder.excluded)
    return amended(doc, name, render(builder.goal, term))


def current(task):
    return resolve(project(task))


def rows(path=PUBLIC):
    data = json.loads(path.read_bytes())
    if not isinstance(data, list) or len({t["id"] for t in data}) != len(data):
        raise ValueError("task manifest")
    return {t["id"]: t for t in data}
