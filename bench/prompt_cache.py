"""Measure host-memory growth with no prompt token reuse. Contains no task data."""

import argparse
import hashlib
import json
import tempfile
import time
from pathlib import Path

from eval.local import MODEL_SHA, sha, worker
from eval.metrics import peak_rss
from eval.sampling import config


def measure(server, model, legacy, n):
    flags = config(legacy=legacy)
    with tempfile.TemporaryDirectory() as work:
        log = Path(work) / "worker.log"
        with worker(server, model, log, config=flags) as client:
            client.chat([{"role": "user", "content": "Reply with 1."}], limit=4)
            warm = peak_rss(client.pid)
            begin = time.monotonic()
            prompts = []
            peaks = []
            text = hashlib.sha256()
            for i in range(n):
                messages = [
                    {
                        "role": "user",
                        "content": f"Group {i}. " + "x " * 480 + "Return the digit 1 alone.",
                    }
                ]
                reply = client.chat(messages, seed=16391, limit=4, grammar='root ::= "1"')
                usage = reply["usage"]
                text.update(json.dumps(reply["output"]).encode() + b"\n")
                if (
                    usage["prompt_tokens_details"]["cached_tokens"] != 0
                    or reply["output"] != "1"
                    or reply["stop"] != "stop"
                ):
                    raise RuntimeError("unexpected response or prompt token reuse")
                prompts.append((usage["prompt_tokens"], usage["completion_tokens"]))
                if i + 1 in (1, n // 2, n):
                    peaks.append((i + 1, peak_rss(client.pid)))
            duration = time.monotonic() - begin
    return {
        "config": flags,
        "prompts": len(prompts),
        "input": sum(a for a, _ in prompts),
        "output": sum(b for _, b in prompts),
        "cached": 0,
        "answer_digest": text.hexdigest(),
        "warm_peak_bytes": warm,
        "peak_bytes": peaks,
        "seconds": duration,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--requests", type=int, default=48)
    parser.add_argument(
        "--order",
        choices=("bounded", "AB", "BA", "ABBA"),
        default="bounded",
        help="A uses the old idle cache. B disables the RAM cache. Fresh process per letter.",
    )
    args = parser.parse_args()
    if not 4 <= args.requests <= 256:
        parser.error("expected 4..256 requests")
    order = "B" if args.order == "bounded" else args.order
    runs = [measure(args.server, args.model, x == "A", args.requests) for x in order]
    print(
        json.dumps(
            {"server": sha(args.server), "model": MODEL_SHA, "order": order, "runs": runs}, indent=2
        )
    )


if __name__ == "__main__":
    main()
