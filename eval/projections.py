"""One-shot diagnostic ablation. A fixed infix answer receives two independent lowerings."""

import argparse
import hashlib
import json
import random
import re
import time
from pathlib import Path

from axiom.core import Fault
from axiom.grammar import gbnf
from axiom.projection import exact, infix
from axiom.verify import verify

from .local import CONFIG, MODEL_ID, MODEL_SHA, sha, worker
from .smoke import prompt
from .tasks import judge, sketch, tasks

PREFIX = (
    "A bare value is a variable, decimal, true or false. No parentheses or commas. "
    "Unary: not. Binary: add sub mul div mod min max eq ne lt le gt ge and or. "
    "Ternary: if TEST THEN ELSE. Example: if gt y 4 sub y 4 0. u32 is 0 through 4294967295."
)
FAMILIAR = (
    "Complete a function. Output ONLY a single Python-style expression for the return value. "
    "No assignment, markdown or explanation. Available: + - * // % min max abs, comparisons, "
    "and or not, True False, and X if CONDITION else Y. Use mathematical integers. "
    "u32 inputs and the final u32 output range from 0 through 4294967295."
)


def messages(task, arm):
    if arm != "infix":
        return prompt(task, PREFIX)
    return [
        {"role": "system", "content": FAMILIAR},
        {"role": "user", "content": task[2] + "\n" + task[0] + " " + task[1]},
    ]


def score(task, arm, answer, *, allow_return=False):
    base = sketch(task)
    evidence = {}
    try:
        # Freeze the original protocol even as the distributed surface evolves.
        if (
            arm in ("math", "checked")
            and not allow_return
            and re.match(r"^return[ \t]+", answer.strip())
        ):
            raise Fault("syntax", "body", expected="one infix expression")
        if arm == "math":
            d, evidence = exact(base, answer)
        else:
            d = infix(base, answer) if arm == "checked" else base.put(answer.strip())
    except Fault as e:
        return {"outcome": e.code, "stage": "edit", "error": e.json()}
    behavior = judge(d)
    if "contract" not in evidence:
        evidence["contract"] = verify(d)
    if evidence["contract"]["status"] != "proved" and behavior["outcome"] == "pass":
        behavior["outcome"] = "unproved"
    return {"stage": "behavior", **behavior, "proof": evidence, "body": d.body.text(d.names)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("server")
    parser.add_argument("model")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = {
        "experiment": "public-projections-v1",
        "model": MODEL_ID,
        "weights": MODEL_SHA,
        "server": sha(args.server),
        "config": CONFIG,
        "seed": 20261215,
        "temperature": 0,
        "max_tokens": 96,
        "tasks": tasks(),
        "prefix": PREFIX,
        "infix": FAMILIAR,
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    order = list(tasks())
    rng = random.Random(3017)
    rng.shuffle(order)
    start = time.monotonic()
    with (
        worker(args.server, args.model, args.out / "worker.log") as client,
        (args.out / "attempts.jsonl").open("x") as f,
    ):
        warm = client.chat(
            [{"role": "user", "content": "Reply with the digit 1."}], limit=4, timeout=240
        )
        (args.out / "warm.json").write_text(
            json.dumps({"startup_s": time.monotonic() - start, **warm})
        )
        for i, task in enumerate(order):
            arms = ["infix", "prefix", "grammar"]
            for arm in arms[i % 3 :] + arms[: i % 3]:
                chat = messages(task, arm)
                grammar = gbnf(sketch(task)) if arm == "grammar" else None
                p = hashlib.sha256(json.dumps([chat, grammar]).encode()).hexdigest()
                response = client.chat(chat, grammar=grammar)
                for variant in ["checked", "math"] if arm == "infix" else [arm]:
                    begin = time.monotonic()
                    result = (
                        {"outcome": "truncated"}
                        if response["stop"] == "length"
                        else score(task, variant, response["output"])
                    )
                    record = {
                        "task": task[0],
                        "variant": variant,
                        "prompt": chat,
                        "grammar": grammar,
                        "digest": p,
                        "grade_seconds": time.monotonic() - begin,
                        **response,
                        **result,
                    }
                    print(json.dumps(record), file=f, flush=True)
                    print(
                        task[0],
                        variant,
                        result["outcome"],
                        response["usage"]["total_tokens"],
                        flush=True,
                    )


if __name__ == "__main__":
    main()
