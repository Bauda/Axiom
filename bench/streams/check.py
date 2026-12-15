"""Cross-check full process streams, step outputs and final rows before benchmarking."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from .build import ARMS, build, tools
from .data import DISTRIBUTIONS, PROGRAMS, datasets, faults


def sha(data):
    return hashlib.sha256(data).hexdigest()


def command(work, app, arm, kind, n=0, repeats=1, size=0):
    base = work / app
    if kind == "process":
        return [str(work / "process"), str(base / (arm + "-stdio"))]
    return [str(base / (arm + "-kernel")), kind, str(n), str(repeats), str(size)]


def compare(work, app, arm, kind, raw, want, n):
    cmd = command(work, app, arm, kind, n, 1, len(raw))
    result = subprocess.run(cmd, input=raw, capture_output=True, timeout=45)
    if result.returncode or result.stdout != want:
        got = result.stdout
        i = next(
            (i for i, (a, b) in enumerate(zip(got, want, strict=False)) if a != b),
            min(len(want), len(got)),
        )
        raise RuntimeError(
            (
                app,
                arm,
                kind,
                result.returncode,
                result.stderr[:150],
                i,
                got[i : i + 80],
                want[i : i + 80],
            )
        )


def verify(work, app, n, arms=ARMS):
    records = 0
    by_kind = {}
    for mode in DISTRIBUTIONS:
        for kind, data in datasets(app, n, mode).items():
            for arm in arms:
                compare(work, app, arm, kind, data.source, data.reply, n)
            by_kind[mode + "-" + kind] = sha(data.reply)
            records += n
    negative = 0
    for raw, reply in faults(app, n):
        for arm in arms:
            compare(work, app, arm, "process", raw, reply, 0)
        negative += reply.count(b"\n")
    return {
        "app": app,
        "records_per_arm": records,
        "boundary_per_arm": negative,
        "digests": by_kind,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--program", choices=PROGRAMS)
    parser.add_argument(
        "--by-scalar", action="store_true", help="match decoding one Unicode scalar at a time"
    )
    parser.add_argument("--events", type=int, default=512)
    args = parser.parse_args()
    if not 16 <= args.events <= 100000:
        parser.error("event count outside check range")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        tools(work)
        for app in PROGRAMS if args.program is None else (args.program,):
            build(work, app, by_scalar=args.by_scalar)
            print(json.dumps(verify(work, app, args.events)), flush=True)


if __name__ == "__main__":
    main()
