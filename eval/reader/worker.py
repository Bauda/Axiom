"""Build the offline scorer in a disposable directory against pinned llama.cpp b13335."""

import contextlib
import hashlib
import io
import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path

from axiom.native import msvc
from eval.local import MODEL_SHA, sha

ARCHIVE = "fa8d292503cb37e6962828649550eeef45418c5ebb31a8503a1fef11199174cf"
HEADERS = "f6b418bb0906cfa215e9e6953fb76e6c2f687fb3aa674ce29ff3757c33e6e14a"
FILES = [
    "LICENSE",
    "ggml/include/ggml-alloc.h",
    "ggml/include/ggml-backend.h",
    "ggml/include/ggml-cpu.h",
    "ggml/include/ggml-opt.h",
    "ggml/include/ggml.h",
    "ggml/include/gguf.h",
    "include/llama.h",
]
IMPORTS = [
    "llama_backend_init",
    "llama_backend_free",
    "llama_context_default_params",
    "llama_model_default_params",
    "llama_model_load_from_file",
    "llama_model_free",
    "llama_init_from_model",
    "llama_free",
    "llama_get_memory",
    "llama_memory_clear",
    "llama_memory_seq_pos_max",
    "llama_model_get_vocab",
    "llama_vocab_n_tokens",
    "llama_tokenize",
    "llama_batch_ext_init",
    "llama_batch_ext_free",
    "llama_batch_ext_clear",
    "llama_batch_ext_add_token",
    "llama_batch_ext_set_output_logits",
    "llama_batch_ext_set_pos",
    "llama_process",
    "llama_get_logits_ith",
    "llama_n_ctx",
    "ggml_backend_load_all_from_path",
    "ggml_backend_dev_by_type",
]
SOURCE = Path(__file__).with_name("likelihood.cpp")


def checked_headers(source):
    data = {n: (source / n).read_bytes() for n in FILES}
    seal = hashlib.sha256(
        b"".join(n.encode() + b"\0" + hashlib.sha256(x).digest() for n, x in data.items())
    ).hexdigest()
    if seal != HEADERS:
        raise ValueError("need matching headers and LICENSE from b13335")
    return data


def build(dest, archive, headers, tokenize):
    if os.name != "nt":
        raise RuntimeError("061 uses the Windows x64 Vulkan release and MSVC")
    bundle = archive.read_bytes()
    if hashlib.sha256(bundle).hexdigest() != ARCHIVE:
        raise ValueError("expected llama-b13335-bin-win-vulkan-x64.zip")
    for name, data in checked_headers(headers).items():
        (dest / name).parent.mkdir(exist_ok=True, parents=True)
        (dest / name).write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        for lib in z.namelist():
            if tokenize and lib == "ggml-vulkan.dll":
                continue
            if Path(lib).name == lib and (
                lib in {"llama.dll", "ggml.dll", "ggml-base.dll", "ggml-vulkan.dll", "libomp.dll"}
                or (lib.startswith("ggml-cpu-") and lib.endswith(".dll"))
            ):
                (dest / lib).write_bytes(z.read(lib))
    cc, env = msvc()
    librarian = shutil.which("lib.exe", path=env["PATH"])
    if not librarian:
        raise RuntimeError("lib.exe is required")

    def run(cmd):
        subprocess.run(cmd, cwd=dest, env=env, check=True, timeout=60)

    for name in ("llama", "ggml"):
        names = [x for x in IMPORTS if x.startswith(name + "_")]
        definition = f"LIBRARY {name}.dll\nEXPORTS\n" + "".join(f"    {x}\n" for x in names)
        (dest / (name + ".def")).write_text(definition, encoding="ascii")
        run(
            [librarian, "/nologo", "/machine:x64", "/def:" + name + ".def", "/out:" + name + ".lib"]
        )
    run(
        [
            cc,
            "/nologo",
            "/std:c++17",
            "/EHsc",
            "/O2",
            "/utf-8",
            "/Iinclude",
            "/Iggml/include",
            str(SOURCE.resolve()),
            "llama.lib",
            "ggml.lib",
            "/Fereader.exe",
            "/link",
            "/Brepro",
        ]
    )
    return dest / "reader.exe"


def packet(prefix, suffix, serial=False):
    a = prefix.encode()
    b = suffix.encode()
    if not 0 < len(a) <= 32768 or not 0 < len(b) <= 1024 or type(serial) is not bool:
        raise ValueError("invalid wire request")
    return struct.pack("<III", len(a), len(b), serial) + a + b


def check_scores(raw, vocab, tokenize=False):
    if set(raw) != {"prefix", "suffix", "logp"}:
        raise ValueError("unexpected worker response")
    n, ids, lp = raw["prefix"], raw["suffix"], raw["logp"]
    if (
        type(n) is not int
        or not 0 < n <= 32784
        or type(ids) is not list
        or not 0 < len(ids) <= 1040
        or any(type(i) is not int or not 0 <= i < vocab for i in ids)
    ):
        raise ValueError("invalid token counts or ids")
    fits = n + len(ids) <= 2048 and len(ids) <= 256
    if (
        type(lp) is not list
        or len(lp) != (len(ids) if fits and not tokenize else 0)
        or any(type(x) not in (int, float) or not math.isfinite(x) or x > 0 for x in lp)
    ):
        raise ValueError("invalid scores")
    return fits


def exchange(proc, data=None, *, timeout):
    def stop():
        if proc.poll() is None:
            proc.kill()

    timer = threading.Timer(timeout, stop)
    timer.daemon = True
    timer.start()
    try:
        if data is not None:
            proc.stdin.write(data)
            proc.stdin.flush()
        line = proc.stdout.readline(65537)
        if not line.endswith(b"\n") or len(line) > 65536:
            raise RuntimeError("invalid worker frame or timeout")
        return json.loads(line)
    finally:
        timer.cancel()


class Worker:
    def __init__(self, proc, exe, tokenize):
        self.proc = proc
        self.tokenize = tokenize
        self.identity = {
            "cpp": sha(SOURCE),
            "exe": sha(exe),
            "headers": HEADERS,
            "archive": ARCHIVE,
            "model": MODEL_SHA,
        }
        hello = exchange(proc, timeout=300)
        if hello.get("ctx") != (0 if tokenize else 2048) or hello.get("vocab") != 151936:
            raise ValueError(f"unexpected worker configuration {hello}")
        self.vocab = hello["vocab"]

    def read(self, prefix, suffix, serial=False):
        start = time.perf_counter_ns()
        raw = exchange(self.proc, packet(prefix, suffix, serial), timeout=95)
        check_scores(raw, self.vocab, self.tokenize)
        return raw, time.perf_counter_ns() - start


@contextlib.contextmanager
def worker(model, archive, headers, log, *, tokenize=False):
    if sha(model) != MODEL_SHA:
        raise ValueError("wrong Q4_K_M weights")
    with tempfile.TemporaryDirectory(prefix="axr-") as tmp, log.open("xb") as err:
        dest = Path(tmp).resolve()
        exe = build(dest, archive, headers, tokenize)
        env = {
            k: os.environ[k]
            for k in ("SYSTEMROOT", "LOCALAPPDATA", "USERPROFILE", "TEMP", "TMP")
            if k in os.environ
        }
        env["PATH"] = str(dest) + os.pathsep + str(Path(env["SYSTEMROOT"]) / "System32")
        flags = {
            "cwd": dest,
            "stderr": err,
            "stdout": subprocess.PIPE,
            "env": env,
            "creationflags": subprocess.CREATE_NO_WINDOW,
        }
        out = subprocess.run(
            [exe, "--selftest"], check=True, stdin=subprocess.DEVNULL, timeout=15, **flags
        )
        if out.stdout.strip() != b"ok":
            raise RuntimeError("log softmax self-test failed")
        cmd = [exe, "--tokens" if tokenize else "--score", model.resolve(), dest]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, **flags) as proc:
            try:
                yield Worker(proc, exe, tokenize)
                proc.stdin.close()
                if proc.wait(timeout=30):
                    raise RuntimeError("worker failed on close")
            finally:
                if proc.poll() is None:
                    proc.kill()
