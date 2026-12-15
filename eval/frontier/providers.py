"""Stateless text requests. No server tools, stored conversations or automatic retries."""

import http.client
import json
import os
import ssl
from contextlib import closing
from dataclasses import asdict, dataclass
from decimal import Decimal
from time import monotonic

from axiom.core import digest

DATE = "2026-12-15"
OPENAI = "gpt-6.3-astra"
ANTHROPIC = "claude-fable-5-2"
MODELS = (OPENAI, ANTHROPIC)
MAX_REPLY = 8 << 20
MAX_PROMPT = 512 << 10
LIMIT = 128000
VERSION = "2026-10-21"


class ProviderError(Exception):
    """Report only a fixed failure code. Never propagate response bodies or credentials."""


def count(n):
    if type(n) is not int or not 0 <= n <= 2_000_000:
        raise ProviderError("invalid token count")
    return n


@dataclass(frozen=True)
class Rate:
    # Nanodollars per token (1,000 per $1 per million). Standard inference in USD.
    ordinary: int
    read: int
    short_write: int
    long_write: int
    generated: int


SHORT = Rate(8000, 400, 10000, 20000, 40000)
LONG = Rate(16000, 800, 20000, 40000, 60000)
FABLE = Rate(8000, 200, 10000, 16000, 40000)


def card(model, n):
    if model == OPENAI:
        return LONG if n > 272000 else SHORT
    if model == ANTHROPIC:
        return FABLE
    raise ProviderError("unapproved provider")


def dollars(nanodollars):
    if type(nanodollars) is not int or nanodollars < 0:
        raise ValueError("invalid charge")
    return format(Decimal(nanodollars) / Decimal(10**9), ".9f")


@dataclass(frozen=True)
class Meter:
    ordinary: int
    read: int
    short_write: int
    long_write: int
    generated: int
    reasoning: int | None

    def __post_init__(self):
        for k, v in asdict(self).items():
            if k != "reasoning" or v is not None:
                count(v)
        if self.reasoning is not None and self.reasoning > self.generated:
            raise ProviderError("invalid reasoning subset")

    @property
    def inputs(self):
        return self.ordinary + self.read + self.short_write + self.long_write

    def cost(self, model):
        rates = card(model, self.inputs)
        return sum(price * getattr(self, key) for key, price in asdict(rates).items())


@dataclass(frozen=True)
class Request:
    model: str
    task: str
    instructions: str
    limit: int
    timeout: int

    def __post_init__(self):
        if self.model not in MODELS:
            raise ProviderError("unapproved provider")
        if not 16 <= count(self.limit) <= LIMIT or not 1 <= count(self.timeout) <= 3600:
            raise ValueError("unsupported request limits")
        for text in (self.task, self.instructions):
            if type(text) is not str or not text.strip():
                raise ValueError("empty text")
        if len(self.task.encode()) + len(self.instructions.encode()) > MAX_PROMPT:
            raise ValueError("oversized prompt")

    @property
    def body(self):
        if self.model == OPENAI:
            return dict(
                model=self.model,
                input=self.task,
                instructions=self.instructions,
                store=False,
                reasoning={"effort": "high"},
                service_tier="default",
                prompt_cache_options={"mode": "explicit"},
                max_output_tokens=self.limit,
            )
        return dict(
            model=self.model,
            system=self.instructions,
            messages=[{"role": "user", "content": self.task}],
            output_config={"effort": "high"},
            service_tier="standard_only",
            max_tokens=self.limit,
        )

    @property
    def identity(self):
        return digest("hosted-request-v1", [self.body, self.timeout, VERSION, DATE])

    @property
    def reserve(self):
        # Never rely on estimates for admission. Reserve the entire input window
        # at the highest write rate and the whole requested generation allowance.
        inputs = 922000 if self.model == OPENAI else 1_000_000
        rate = card(self.model, inputs)
        return inputs * rate.long_write + self.limit * rate.generated


def usage_openai(data):
    if data["service_tier"] != "default":
        raise ProviderError("unexpected processing tier")
    u = data["usage"]
    total, output = count(u["input_tokens"]), count(u["output_tokens"])
    if count(u["total_tokens"]) != total + output:
        raise ProviderError("usage disagreement")
    info = u["input_tokens_details"]
    cached = count(info["cached_tokens"])
    writes = count(info["cache_write_tokens"])
    tiers = info.get("cache_write_tokens_details") or {}
    short = count(tiers.get("ttl_30m_tokens", 0))
    long = count(tiers.get("ttl_12h_tokens", 0))
    if short + long != writes:
        raise ProviderError("unpriced cache write")
    return Meter(
        total - cached - writes,
        cached,
        short,
        long,
        output,
        u["output_tokens_details"]["reasoning_tokens"],
    )


def usage_anthropic(data):
    u = data["usage"]
    if (
        u["service_tier"] != "standard"
        or u.get("speed", "standard") != "standard"
        or u.get("inference_geo", "global") != "global"
    ):
        raise ProviderError("unexpected processing tier")
    if any((u.get("server_tool_use") or {}).values()):
        raise ProviderError("unapproved server tool")
    tiers = u.get("cache_creation") or {}
    short = count(tiers.get("ephemeral_5m_input_tokens", 0))
    long = count(tiers.get("ephemeral_1h_input_tokens", 0))
    if short + long != count(u["cache_creation_input_tokens"]):
        raise ProviderError("unpriced cache write")
    return Meter(
        u["input_tokens"],
        u["cache_read_input_tokens"],
        short,
        long,
        u["output_tokens"],
        (u.get("output_tokens_details") or {}).get("thinking_tokens"),
    )


def visible(data, model):
    # Thinking payloads are discarded. Keep a single final assistant message only.
    if model == OPENAI:
        items = [b for b in data["output"] if b["type"] != "reasoning"]
        if any(b["type"] != "message" for b in items):
            raise ProviderError("unexpected output item")
        if data["status"] != "completed":
            return "incomplete", ""
        if (
            not items
            or any(b["role"] != "assistant" for b in items)
            or any(b.get("phase") != "commentary" for b in items[:-1])
            or items[-1].get("phase") not in (None, "final_answer")
            or items[-1].get("status", "completed") != "completed"
        ):
            return "invalid", ""
        pieces = items[-1]["content"]
        key = "output_text"
    else:
        pieces = [b for b in data["content"] if b["type"] not in ("thinking", "redacted_thinking")]
        if data["role"] != "assistant" or any(b["type"] not in ("text", "refusal") for b in pieces):
            raise ProviderError("unexpected output item")
        if data["stop_reason"] != "end_turn":
            return ("refusal" if data["stop_reason"] == "refusal" else "incomplete"), ""
        key = "text"
    if any(b["type"] == "refusal" for b in pieces):
        return "refusal", ""
    if any(b["type"] != key for b in pieces):
        raise ProviderError("unexpected output item")
    text = "".join(b["text"] for b in pieces)
    return ("completed", text) if text.strip() else ("empty", "")


def decode(request, data):
    try:
        if data["model"] != request.model:
            raise ProviderError("model drift")
        meter = (usage_openai if request.model == OPENAI else usage_anthropic)(data)
        capacity = 922000 if request.model == OPENAI else 1_000_000
        charge = meter.cost(request.model)
        if (
            not 0 < meter.inputs <= capacity
            or meter.generated > request.limit
            or charge > request.reserve
        ):
            raise ProviderError("impossible usage")
        outcome, answer = visible(data, request.model)
        return {
            "model": request.model,
            "status": outcome,
            "answer": answer,
            "meter": asdict(meter),
            "estimated_nanousd": charge,
            "rates_as_of": DATE,
        }
    except (KeyError, AttributeError, TypeError, ValueError, RecursionError):
        raise ProviderError("malformed response") from None


def _post_once(request):
    """Called only after durable reservation. Fixed TLS hosts. No redirects, retries or tools."""
    first = request.model == OPENAI
    host = "api.openai.com" if first else "api.anthropic.com"
    path = "/v1/responses" if first else "/v1/messages"
    key = os.environ.get("OPENAI_API_KEY" if first else "ANTHROPIC_API_KEY")
    if not key:
        raise ProviderError("key unavailable")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if first:
        headers["Authorization"] = "Bearer " + key
    else:
        headers.update({"x-api-key": key, "anthropic-version": VERSION})
    deadline = monotonic() + request.timeout
    try:
        with closing(
            http.client.HTTPSConnection(
                host, timeout=request.timeout, context=ssl.create_default_context()
            )
        ) as conn:
            conn.request("POST", path, body=json.dumps(request.body).encode(), headers=headers)
            response = conn.getresponse()
            if response.status != 200:
                raise ProviderError("HTTP " + str(response.status))
            raw = bytearray()
            while len(raw) <= MAX_REPLY:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise ProviderError("timeout")
                if conn.sock is not None:
                    conn.sock.settimeout(remaining)
                chunk = response.read1(min(MAX_REPLY + 1 - len(raw), 65536))
                if not chunk:
                    break
                raw.extend(chunk)
            if len(raw) > MAX_REPLY:
                raise ProviderError("oversized response")
            return decode(request, json.loads(raw))
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        raise ProviderError("transport or encoding failure") from None
