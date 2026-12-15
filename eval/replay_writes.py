"""Replay each guided write independently, preserving the original session scores."""

import argparse
import csv
import json
import textwrap
import time
from collections import Counter
from pathlib import Path

from axiom import VERSION
from axiom.core import Fault
from axiom.evaluate import run
from axiom.exhaustive import complete
from axiom.familiar import revise
from axiom.parse import parse

from .cold import jobs
from .guided import GUIDED
from .ledger import get


def replay(lesson, event):
    original = event["result"]["observation"]
    old = original.get("code", original["status"])
    old_detail = original.get("detail", {}).get("code", "")
    raw = event["request"]["text"].strip().replace("\r\n", "\n")
    action, text = raw.split(None, 1)
    if action != "write":
        raise ValueError("unexpected command")
    pinned = parse(lesson.source)
    start = time.monotonic()
    try:
        proposal, _ = revise(pinned, textwrap.dedent(text))
    except Fault as e:
        status = e.code
        detail = e.info.get("detail", {}).get("code", "")
        if status == "inconsistent" or detail in (
            "solver_error",
            "solver_missing",
            "replay_mismatch",
        ):
            raise
        proposal = None
    else:
        status, detail = "proved", ""
    elapsed = round((time.monotonic() - start) * 1000, 3)
    checked = errors = 0
    if proposal is not None:
        if complete(proposal, 20000)["status"] != "proved":
            raise ValueError("proof disagreement")
        for xs in lesson.domain():
            checked += 1
            errors += int(run(proposal, xs) != lesson.oracle(*xs))
    return dict(
        old=old,
        old_detail=old_detail,
        new=status,
        detail=detail,
        checks=checked,
        mismatches=errors,
        projection_ms=elapsed,
    )


def rows(root):
    manifest = get(root / "manifest.json", "cold-manifest")
    if manifest["jobs"] != jobs(GUIDED) or manifest["installed"]["version"] != GUIDED.version:
        raise ValueError("wrong trial")
    for job in manifest["jobs"]:
        cell = get(root / "attempts" / (job["id"] + ".json"), "cold-cell")
        if (
            cell.get("kind") != "empirical"
            or cell["job"] != job
            or get(root / "claims" / job["id"], "started")["job"] != job
        ):
            raise ValueError("missing conversation")
        if job["arm"] == "packet":
            continue
        i = 0
        for e in cell["session"]["events"]:
            if e["result"].get("action") != "write":
                continue
            i += 1
            yield dict(
                kind="compiler-replay",
                compiler=VERSION,
                task=job["task"],
                arm=job["arm"],
                write=i,
                **replay(GUIDED.case(job["task"]), e),
            )


def report(path, receipts):
    from .cold import compare

    compare(receipts, GUIDED)
    with receipts.open(encoding="ascii") as f:
        expected = {
            (r["task"], r["arm"], i)
            for r in csv.DictReader(f)
            if r["arm"] != "packet"
            for i in range(1, int(r["patches"]) + 1)
        }
    counts = Counter()
    seen = set()
    ms = 0
    checks = 0
    with path.open(encoding="ascii") as f:
        for row in csv.DictReader(f):
            task, arm, index = row["task"], row["arm"], int(row["write"])
            key = (task, arm, index)
            if (
                row["kind"] != "compiler-replay"
                or task not in {t.name for t in GUIDED.lessons}
                or arm not in GUIDED.arms[1:]
                or key in seen
                or index < 1
                or (index > 1 and (task, arm, index - 1) not in seen)
            ):
                raise ValueError("invalid row")
            seen.add(key)
            accepted = row["new"] == "proved"
            prior = row["old"] == "proved"
            n = int(row["checks"])
            wrong = int(row["mismatches"])
            if n != (len(GUIDED.case(task).domain()) if accepted else 0) or not 0 <= wrong <= n:
                raise ValueError("invalid verification")
            checks += n
            ms += float(row["projection_ms"])
            counts["writes"] += 1
            counts["old_proved"] += prior
            counts["new_proved"] += accepted
            counts["lost"] += prior and not accepted
            counts["new_correct"] += accepted and not wrong
            counts["recovered_correct"] += accepted and not prior and not wrong
            counts["new_timeouts"] += row["detail"] == "timeout"
            counts["prior_timeouts"] += row["old_detail"] == "timeout"
            if index == 1:
                counts["first"] += 1
                counts["first_correct"] += accepted and not wrong
                counts["first_recovered_correct"] += accepted and not prior and not wrong
    if seen != expected:
        raise ValueError("incomplete replay")
    return dict(eligible=False, counts=counts, checks=checks, projection_ms=round(ms, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--receipts", type=Path, default=Path("research/011-attempts.csv"))
    args = parser.parse_args()
    if args.replay:
        with args.csv.open("x", encoding="ascii", newline="") as stream:
            for i, row in enumerate(rows(args.replay)):
                if not i:
                    w = csv.DictWriter(stream, fieldnames=row, lineterminator="\n")
                    w.writeheader()
                w.writerow(row)
    print(json.dumps(report(args.csv, args.receipts), sort_keys=True))


if __name__ == "__main__":
    main()
