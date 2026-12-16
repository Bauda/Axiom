"""Generate and freeze dev21 proposals using public project data only."""

import argparse
import json
import time
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.wiring import suggest

from .public import PUBLIC, project, rows


def prepare(t):
    start = time.monotonic()
    result = suggest(project(t), t["target"], {"examples": t["examples"]})
    seconds = time.monotonic() - start
    if result["status"] not in ("suggested", "unknown"):
        raise ValueError((t["id"], result["status"], result.get("code")))
    return dict(
        task=digest("rewire-public", t),
        options=result.get("options", []),
        decision=result.get("decision"),
        reason=result.get("code"),
        stop=result.get("stop"),
        seconds=seconds,
        solver=result["solver_calls"],
    )


def identity(data):
    return digest(
        "rewire-choices",
        {
            k: {p: v for p, v in m.items() if p not in ("seconds", "solver")}
            for k, m in data.items()
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("menus", type=Path)
    parser.add_argument("--public", type=Path, default=PUBLIC)
    args = parser.parse_args()
    if args.menus.exists() or VERSION != "0.1.0.dev21":
        raise ValueError("use dev21 and a new path")
    data = {k: prepare(t) for k, t in rows(args.public).items()}
    with args.menus.open("x", encoding="ascii", newline="\n") as f:
        json.dump(data, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")
    print(len(data), identity(data), round(sum(d["seconds"] for d in data.values()), 3))


if __name__ == "__main__":
    main()
