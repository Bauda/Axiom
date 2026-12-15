"""One ephemeral, authenticated, loopback-only llama.cpp worker for a local trial."""

import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

MODEL_SHA = "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
MODEL_ID = "Qwen/Qwen3-4B-GGUF@bc640142c66e1fdd12af0bd68f40445458f3869b:Q4_K_M"
LEGACY_CONFIG = [
    "-c",
    "8192",
    "-ngl",
    "99",
    "-t",
    "4",
    "-np",
    "1",
    "-fa",
    "on",
    "--reasoning",
    "off",
    "--no-webui",
    "--no-agent",
    "--no-ui-mcp-proxy",
    "--cache-reuse",
    "0",
]
# Request-level cache_prompt=false alone can still accumulate idle slot snapshots.
CONFIG = [*LEGACY_CONFIG, "--cache-ram", "0", "--no-cache-idle-slots"]


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def final_answer(response, seconds):
    """Retain aggregate billing and a bounded final answer. Discard mixed channels."""
    choice = response["choices"][0]
    message = choice["message"]
    answer = message.get("content") or ""
    usage = response["usage"]
    charge = {k: usage[k] for k in ("prompt_tokens", "completion_tokens")}
    if "total_tokens" in usage:
        charge["total_tokens"] = usage["total_tokens"]
    for field, name in (
        ("prompt_tokens_details", "cached_tokens"),
        ("completion_tokens_details", "reasoning_tokens"),
    ):
        if usage.get(field) and name in usage[field]:
            charge[field] = {name: usage[field][name]}
    if any(
        type(n) is not int or n < 0
        for x in charge.values()
        for n in (x.values() if isinstance(x, dict) else (x,))
    ):
        raise ValueError("invalid accounting")
    data = {
        "stop": choice["finish_reason"],
        "usage": charge,
        "timings": {
            k: v for k, v in response.get("timings", {}).items() if type(v) in (float, int)
        },
        "seconds": seconds,
        "reasoning_present": bool(message.get("reasoning_content") or message.get("reasoning")),
    }
    if not isinstance(answer, str):
        return {**data, "output": "", "rejection": "invalid_content"}
    if re.search(r"<\s*/?\s*(think|reasoning)\b", answer, re.IGNORECASE):
        return {**data, "output": "", "rejection": "mixed_channels"}
    if len(answer.encode()) > 65536:
        return {**data, "output": "", "rejection": "oversized"}
    return {**data, "output": answer}


class Local:
    def __init__(self, port, key):
        self.base = f"http://127.0.0.1:{port}/"
        self.key = key
        self.client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, route, body=None, timeout=60):
        req = urllib.request.Request(
            self.base + route,
            None if body is None else json.dumps(body).encode(),
            {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        with self.client.open(req, timeout=timeout) as response:
            return json.loads(response.read(4 << 20))

    def chat(self, messages, *, seed=20261215, limit=96, grammar=None, timeout=60):
        body = {
            "messages": messages,
            "temperature": 0,
            "seed": seed,
            "max_tokens": limit,
            "chat_template_kwargs": {"enable_thinking": False},
            "cache_prompt": False,
            "stream": False,
        }
        if grammar:
            body["grammar"] = grammar
        begin = time.perf_counter()
        data = self.request("v1/chat/completions", body, timeout)
        return final_answer(data, time.perf_counter() - begin)


@contextmanager
def worker(server, model, log, *, config=None):
    """Use only a trusted local server and the pinned model. Stop even on trial failure."""
    server, model = Path(server).resolve(strict=True), Path(model).resolve(strict=True)
    if sha(model) != MODEL_SHA:
        raise ValueError(f"Expected {MODEL_ID}")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    key = secrets.token_urlsafe(32)
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper()
        in {
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "PATH",
            "HOME",
            "USERPROFILE",
            "LOCALAPPDATA",
            "LD_LIBRARY_PATH",
        }
    }
    with tempfile.TemporaryDirectory() as work, open(log, "xb") as out:
        keyfile = Path(work) / "auth"
        keyfile.write_text(key + "\n", encoding="ascii")
        cmd = [
            str(server),
            "-m",
            str(model),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--api-key-file",
            str(keyfile),
            *(CONFIG if config is None else config),
        ]
        with subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            cwd=work,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc:
            try:
                client = Local(port, key)
                client.pid = proc.pid
                deadline = time.monotonic() + 240
                while time.monotonic() < deadline and proc.poll() is None:
                    try:
                        if client.request("health", timeout=2).get("status") == "ok":
                            break
                    except (TimeoutError, urllib.error.URLError):
                        pass
                    time.sleep(0.25)
                else:
                    raise RuntimeError(
                        f"llama-server unavailable ({proc.poll()}). Check private log."
                    )
                yield client
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
