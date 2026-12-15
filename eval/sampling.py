"""Local sampling profiles. Keep only the final answer and aggregate accounting."""

import time

from .local import CONFIG

THINK_LIMIT = 512
VISIBLE_BUDGET = 256
SAMPLERS = {
    "greedy": {"temperature": 0.0},
    "sample": {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0, "presence_penalty": 1.5},
    "reason": {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0, "presence_penalty": 1.5},
}


def config():
    flags = CONFIG.copy()
    flags[flags.index("--reasoning") + 1] = "auto"
    return [
        *flags,
        "--reasoning-format",
        "deepseek",
        "--reasoning-budget",
        str(THINK_LIMIT),
        "--no-reasoning-preserve",
        "--no-cache-prompt",
    ]


def complete(client, messages, profile, *, seed=81037, grammar=None, timeout=60):
    thinking = profile == "reason"
    payload = {
        **SAMPLERS[profile],
        "messages": messages,
        "cache_prompt": False,
        "stream": False,
        "seed": seed,
        "chat_template_kwargs": {"enable_thinking": thinking},
        "max_tokens": VISIBLE_BUDGET + (THINK_LIMIT if thinking else 0),
    }
    if grammar is not None:
        payload["grammar"] = grammar
    start = time.monotonic()
    response = client.request("v1/chat/completions", payload, timeout=timeout)
    seconds = time.monotonic() - start
    choice = response["choices"][0]
    message = choice["message"]
    answer = message.get("content") or ""
    if "<think>" in answer or "</think>" in answer:
        raise ValueError("unparsed response")
    if len(answer.encode()) > 65536:
        raise ValueError("oversized answer")
    # Never retain private reasoning. Meter the complete generation as returned
    # by the server, including tokens not visible in the final answer.
    return {
        "output": answer,
        "stop": choice["finish_reason"],
        "usage": response["usage"],
        "timings": response.get("timings", {}),
        "seconds": seconds,
        "reasoning_present": bool(message.get("reasoning_content") or message.get("reasoning")),
    }
