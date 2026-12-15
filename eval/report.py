"""Sanitize one-shot smoke records. Never publish source responses or prompts."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path


def summarize(directory, output):
    rows = [json.loads(x) for x in (directory / "attempts.jsonl").read_text().splitlines()]
    if not rows:
        raise ValueError("empty trial")
    table = []
    seen = set()
    for r in rows:
        key = (r["task"], r["variant"])
        if key in seen:
            raise ValueError("duplicate attempt")
        seen.add(key)
        table.append(
            {
                "task": r["task"],
                "variant": r["variant"],
                "outcome": r["outcome"],
                "input": r["usage"]["prompt_tokens"],
                "output": r["usage"]["completion_tokens"],
                "cached": r["usage"].get("prompt_tokens_details", {}).get("cached_tokens"),
                "ms": round(r["seconds"] * 1000, 2),
                "cases": r.get("checked", 0),
            }
        )
    with output.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=table[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    for name in sorted({r["variant"] for r in table}):
        part = [r for r in table if r["variant"] == name]
        print(
            name,
            dict(Counter(r["outcome"] for r in part)),
            {k: round(sum(r[k] for r in part), 2) for k in ("input", "output", "ms")},
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.directory, args.output)
