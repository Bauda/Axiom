"""Check the thinking channel and final token constraint on unrelated public prompts."""

import argparse
import csv
import tempfile
from pathlib import Path

from ..local import worker
from ..sampling import config
from .dialogue import choice_grammar
from .run import model_action

CASES = (
    "Pick the label for eight times three. 1. 24   2. 35. Return the digit only.",
    "Reply with the digit 1.",
    "Which is the capital of Italy? 1. Rome 2. Venice 0. None. Print the index.",
)


def check(client):
    digits = choice_grammar(2, reasoning=False)
    wrapped = choice_grammar(2, reasoning=True)
    records = []
    for i, prompt in enumerate(CASES):
        for mode, grammar, profile in (
            ("sample", digits, "sample"),
            ("digits", digits, "reason"),
            ("free", None, "reason"),
            ("wrapped", wrapped, "reason"),
        ):
            request = dict(
                messages=[dict(role="user", content=prompt)], grammar=grammar, profile=profile
            )
            r = model_action(client, request, 358369 + i, 60)
            records.append(
                dict(
                    case=i + 1,
                    mode=mode,
                    seed=358369 + i,
                    input=r["usage"]["prompt_tokens"],
                    output=r["usage"]["completion_tokens"],
                    visible=r["visible_tokens"],
                    reasoning=int(r["reasoning_present"]),
                    stop=r["stop"],
                    digit=int(r["output"].strip() in {"0", "1", "2"}),
                )
            )
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    if args.csv.exists():
        raise ValueError("use a new path")
    with (
        tempfile.TemporaryDirectory() as work,
        worker(args.server, args.model, Path(work) / "worker.log", config=config()) as client,
    ):
        records = check(client)
    with args.csv.open("x", encoding="ascii", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
        out.writeheader()
        out.writerows(records)


if __name__ == "__main__":
    main()
