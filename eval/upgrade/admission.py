"""Independent eligibility and mutation checks before any migration proposals are generated."""

import argparse
import csv
import json
import random
from pathlib import Path

from axiom.core import digest

from .corpus import INPUTS, applications
from .public import LANGS, labels
from .tools import check, evaluate


def examples(original, revised, position):
    rng = random.Random(440511 + position)
    changed = [i for i, (a, b) in enumerate(zip(original, revised, strict=True)) if a != b]
    if not changed:
        raise ValueError("unchanged case")
    first = rng.choice(changed)
    second = rng.choice([i for i in range(len(original)) if i != first])
    return [[list(INPUTS[i]), revised[i]] for i in (first, second)]


def plans():
    position = 0
    for c in applications():
        pairs, tables = c.expected()
        archive = [a * 256 + b for a, b in pairs]
        if len(set(map(tuple, tables))) != 3 or not any(a != b for a, b in pairs):
            raise ValueError("not a distinct change")
        for i, expected in enumerate(tables):
            task = {**c.document(), "id": c.slug + "_" + str(i), "compatibility": archive}
            if i:
                task.update(
                    request=c.work[i - 1].text, examples=examples(tables[0], expected, position)
                )
                position += 1
            yield c, i, task, tables[0], expected


def row(task, old, expected):
    return dict(
        task=task["id"],
        family=task["family"],
        source=digest("upgrade-public", task),
        archive=digest("upgrade-readout", task["compatibility"]),
        table=digest("upgrade-answers", [INPUTS, expected]),
        changed=sum(a != b for a, b in zip(old, expected, strict=True)),
        decisions=len(expected),
        pairs=len(task["compatibility"]),
    )


def eligibility(c, version, task, expected):
    for lang in LANGS:
        reply = evaluate(task, lang, c.reference(lang, version), INPUTS, original=version == 0)
        if reply["stage"] != "executed":
            raise ValueError((task["id"], lang, reply))
        if reply["outputs"] != expected or reply["archive"] != task["compatibility"]:
            raise ValueError((task["id"], lang, "behavior mismatch"))


def mutation(c, task, expected):
    # Substitute a plausible but wrong wrapper with an equal or tighter range.
    # Preserve the old decision on the entire unaffected branch.
    replace_first = c.first.high >= c.second.high
    first, second = labels(task)
    change, keep = (first, second) if replace_first else (second, first)
    for lang in ("python", "axiom"):
        slots = c.reference(lang, 1)
        slots[change] = slots[keep]
        slots["decision"] = c.reference(lang, 0)["decision"]
        inputs = [xs for xs in INPUTS if xs[1] == replace_first]
        got = evaluate(task, lang, slots, inputs, feedback=True)
        if got["stage"] != "executed":
            raise ValueError((task["id"], lang, "unexecutable mutation", got))
        want = [y for (_, flag), y in zip(INPUTS, expected, strict=True) if flag == replace_first]
        errors = sum(a != b for a, b in zip(got["archive"], task["compatibility"], strict=True))
        if not errors or got["outputs"] != want:
            raise ValueError((task["id"], lang, "mutation not masked"))
        probe = {**task, "examples": [[list(inputs[0]), want[0]], [list(inputs[-1]), want[-1]]]}
        status = check(probe, lang, slots)
        if status["stage"] != "compatibility" or not status["feature_examples"]:
            raise ValueError((task["id"], lang, "mutation slipped past archive"))
    return errors


def admit(public, evidence):
    if public.exists() or evidence.exists() or public.resolve() == evidence.resolve():
        raise ValueError("two fresh paths required")
    tasks = []
    records = []
    for c, version, t, old, expected in plans():
        eligibility(c, version, t, expected)
        if not version:
            failures = mutation(c, t, expected)
        else:
            failures = 0
            control = c.reference("python", 1)
            control["decision"] = c.reference("python", 0)["decision"]
            if check(t, "python", control)["stage"] != "example":
                raise ValueError("original policy passes the new examples")
            tasks.append(t)
        records.append(
            dict(**row(t, old, expected), checked="python rust interpreter native", masked=failures)
        )
        print(t["id"], "admitted", flush=True)
    with evidence.open("x", encoding="ascii", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    with public.open("x", encoding="ascii", newline="\n") as stream:
        json.dump(tasks, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("public", type=Path)
    cli.add_argument("evidence", type=Path)
    args = cli.parse_args()
    admit(args.public, args.evidence)
