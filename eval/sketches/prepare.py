"""Freeze the two menus without importing answers or defining a model client."""

import argparse
import json
import random
import tempfile
import time
from itertools import product
from pathlib import Path

from axiom.core import digest

from ..rewire.materials import prepare
from ..rewire.public import rows
from ..sandbox import execute as isolated
from .paths import PUBLIC


def sample(task):
    points = [tuple(x) for x, _ in task["examples"]]
    domain = [(False, True) if limit is None else range(limit + 1) for limit in task["limits"]]
    rest = [x for x in product(*domain) if x not in points]
    points.extend(random.Random(560929).sample(rest, min(20 - len(points), len(rest))))
    return dict(
        params=task["params"],
        result=task["result"],
        signatures=task["signatures"],
        points=points,
        answers=[y for _, y in task["examples"]],
    )


def conventional(task):
    start = time.monotonic()
    data = sample(task)
    program = Path(__file__).with_name("enumerator.py").read_text(encoding="utf-8")
    # Only the original project functions enter this process. No draft or answer table.
    api = "class api:\n" + "\n".join("    " + f["py"] for f in task["api"])
    driver = "import json,sys\nprint(json.dumps(choices(json.load(sys.stdin),api)))"
    with tempfile.TemporaryDirectory() as work:
        script = Path(work) / "search.py"
        script.write_text("\n".join([program, api, driver, ""]), encoding="utf-8")
        run = isolated(script, "python", json.dumps(data).encode(), wall=6.0)
    seconds = time.monotonic() - start
    if run.status == "timeout" or (run.status == "ok" and seconds > 6):
        return dict(seconds=seconds, stop="timeout", examined=None, evaluations=None, options=[])
    if run.status != "ok":
        raise RuntimeError(("independent Python enumeration", task["id"], run.status))
    return dict(seconds=seconds, **json.loads(run.stdout))


def generate(tasks):
    result = {}
    for i, (key, t) in enumerate(tasks.items()):
        methods = [("axiom", prepare), ("dynamic", conventional)]
        result[key] = {k: fn(t) for k, fn in methods[:: 1 if i % 2 == 0 else -1]}
        print(i + 1, key, flush=True)
    return result


def identity(material):
    return digest(
        "sketch-aid",
        {k: {name: m["options"] for name, m in pair.items()} for k, pair in material.items()},
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--public", type=Path, default=PUBLIC)
    args = cli.parse_args()
    if args.out.exists():
        cli.error("use a new path")
    data = generate(rows(args.public))
    with args.out.open("x", encoding="ascii", newline="\n") as out:
        json.dump(data, out, sort_keys=True, separators=(",", ":"), allow_nan=False)
        out.write("\n")
    print(identity(data))
