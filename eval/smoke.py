"""One-shot diagnostic pilot. Never run model-generated shell or Python."""

import argparse
import hashlib
import json
import random
from pathlib import Path

from .local import CONFIG, MODEL_ID, MODEL_SHA, sha, worker
from .tasks import grade, sketch, tasks


def prompt(task, reference):
    return [
        {
            "role": "system",
            "content": "Complete one function in the Axiom language. Output ONLY the single prefix expression "
            "to replace ?. No markdown, prose, or body keyword. Every machine integer operation "
            "must stay in range. if evaluates only the selected branch. " + reference,
        },
        {"role": "user", "content": task[2] + "\n" + sketch(task).source()},
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("server")
    parser.add_argument("model")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    cards = json.loads(Path(__file__).with_name("references-v1.json").read_text())
    manifest = {
        "experiment": "public-smoke-v1",
        "model": MODEL_ID,
        "weights": MODEL_SHA,
        "server": sha(args.server),
        "config": CONFIG,
        "seed": 20261215,
        "temperature": 0,
        "max_tokens": 96,
        "tasks": tasks(),
        "references": cards,
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    order = list(tasks())
    rng = random.Random(20261215)
    rng.shuffle(order)
    with (
        worker(args.server, args.model, args.out / "worker.log") as client,
        (args.out / "attempts.jsonl").open("x") as f,
    ):
        for i, task in enumerate(order):
            for variant in list(cards)[:: 1 if i % 2 else -1]:
                messages = prompt(task, cards[variant])
                p = hashlib.sha256(json.dumps(messages).encode()).hexdigest()
                response = client.chat(messages)
                result = (
                    {"outcome": "truncated"}
                    if response["stop"] == "length"
                    else grade(task, response["output"])
                )
                record = {
                    "task": task[0],
                    "variant": variant,
                    "prompt": messages,
                    "digest": p,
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
