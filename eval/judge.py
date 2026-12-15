"""Parent-owned manifest, single isolated candidate, one JSON outcome."""

import argparse
import hashlib
import json
from pathlib import Path

from .sandbox import Unavailable, execute
from .tasks import ORACLES, cases, sketch, tasks


def encode(values):
    return "".join(" ".join(str(x).lower() for x in args) + "\n" for args in values).encode()


def judge(candidate, lang, task, timeout=3):
    d = sketch(task)
    values = list(cases(d))
    raw = encode(values)
    digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
    proc = execute(
        candidate, lang, raw, wall=timeout, argv=("--batch",) if lang == "native" else ()
    )
    result = {
        "task": task[0],
        "candidate": digest,
        "outcome": proc.status,
        "seconds": proc.elapsed,
        "exit": proc.exit,
        "input_bytes": len(raw),
        "output_bytes": len(proc.stdout),
    }
    if proc.status == "ok":
        expected = [str(ORACLES[task[0]](*x)).lower().encode() for x in values]
        result["outcome"] = "pass" if proc.stdout.splitlines() == expected else "wrong"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.manifest.read_text())
        task = next(t for t in tasks() if t[0] == data["task"])
        result = judge(
            args.manifest.parent / data["candidate"], data["language"], task, data["timeout"]
        )
    except (ValueError, TypeError, KeyError, OSError, Unavailable, StopIteration) as e:
        print(json.dumps({"outcome": "infrastructure", "reason": type(e).__name__}))
        return 4
    print(json.dumps(result, sort_keys=True))
    return 0 if result["outcome"] == "pass" else 5


if __name__ == "__main__":
    raise SystemExit(main())
