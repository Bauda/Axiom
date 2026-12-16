"""Account for both automatic methods independently of model calls."""

import argparse
import json
import tempfile
import time
from pathlib import Path

from axiom.core import digest
from axiom.modules import resolve
from axiom.retire import retire

from .dynamic import search
from .public import PUBLIC, labels, manual, project, rows, unpack
from .tools import meter

AUTO = {"packet": "axiom", "compact": "axiom", "dynamic": "python"}


def verified(task):
    with tempfile.TemporaryDirectory() as work, meter() as charges:
        output = Path(work) / "retired.axm"
        r = retire(project(task), "legacy", "api", "bridge", output)
        if r["status"] in ("unsupported", "inconsistent") or r.get("code") in (
            "solver_error",
            "solver_missing",
        ):
            raise RuntimeError("unavailable verified migration")
        if charges["solver_calls"] != r["solver_calls"]:
            raise RuntimeError("solver meter mismatch")
        if output.exists() != (r["status"] == "proved"):
            raise RuntimeError("partial migration")
        slots = {}
        if output.exists():
            saved = json.loads(output.read_bytes())
            slots = {name: unpack(saved["bindings"]["bridge." + name]) for name in labels(task)}
            if resolve(manual(task, slots)).snapshot != r["snapshot"]:
                raise RuntimeError("changed adapter projection")
    return dict(
        slots=slots,
        examined=sum(a["examined"] for a in r["search"].values()),
        status=r.get("code", r["status"]),
        **charges,
    )


def generate(tasks):
    data = {}
    for i, (key, t) in enumerate(tasks.items()):
        row = dict(task=digest("upgrade-public", t))
        for mode, method in [("python", search), ("axiom", verified)][:: 1 if i % 2 == 0 else -1]:
            start = time.monotonic()
            result = method(t)
            row[mode] = {**result, "seconds": time.monotonic() - start}
        data[key] = row
        print(i + 1, key, row["python"]["status"], row["axiom"]["status"], flush=True)
    return data


def identity(material):
    return digest(
        "upgrade-help",
        {
            k: {
                m: {f: v for f, v in row[m].items() if f in ("status", "slots")}
                for m in ("python", "axiom")
            }
            for k, row in material.items()
        },
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--public", type=Path, default=PUBLIC)
    args = cli.parse_args()
    if args.out.exists():
        cli.error("fresh destination required")
    data = generate(rows(args.public))
    with args.out.open("x", encoding="ascii", newline="\n") as stream:
        json.dump(data, stream, separators=(",", ":"), sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(identity(data))
