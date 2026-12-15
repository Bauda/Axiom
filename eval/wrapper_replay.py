"""Diagnostic replay of frozen conventional answers. Does not change original results."""

import argparse
import json
from pathlib import Path

from .envelope import python_body, rust_body
from .pilot import grade_one, make_plan, read, save
from .pilot_tasks import catalog, definition


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True)
    tasks = {t[0]: t for t in catalog()}
    for row in make_plan():
        arm = row["arm"]
        if arm not in ("python", "rust"):
            continue
        file = args.out / (row["id"] + ".json")
        if file.exists():
            continue
        answer = read(args.trial / "answers" / file.name)
        task = tasks[row["task"]]
        text = answer["reply"]["output"]
        cleaned = (python_body if arm == "python" else rust_body)(definition(task), text)
        answer["reply"]["output"] = cleaned
        res = grade_one(task, answer, arm)
        save(
            file,
            {"arm": arm, "task": row["task"], "changed": text != cleaned, "after": res["outcome"]},
        )
    # Read prior scores only after normalized candidates have been separately evaluated.
    rows = []
    for p in sorted(args.out.glob("*.json")):
        x = read(p)
        original = read(args.trial / "grades" / f"{p.stem}-{x['arm']}.json")
        rows.append({**x, "before": original["outcome"]})
    print(json.dumps(sorted(rows, key=lambda x: (x["arm"], x["task"])), indent=2))


if __name__ == "__main__":
    main()
