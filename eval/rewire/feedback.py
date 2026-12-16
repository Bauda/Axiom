"""One trusted Linux checker over length-bounded JSON lines, without a model client."""

import argparse
import contextlib
import json
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

from axiom.core import digest

from ..local import sha
from ..trial import grade_environment
from .public import PUBLIC, rows
from .tools import LANGS, check

MAX_MESSAGE = 1 << 20


def send(data):
    print(json.dumps(data, sort_keys=True, ensure_ascii=True, allow_nan=False), flush=True)


def contract(path):
    files = [
        *Path("axiom").glob("*.py"),
        Path("axiom/driver.c"),
        *Path("eval").glob("*.py"),
        *Path("eval/rewire").glob("*.py"),
    ]
    return digest("public-feedback", [sha(path), {p.as_posix(): sha(p) for p in sorted(files)}])


def serve(path, *, lookup=rows, verify=check, identity=contract):
    if sys.platform != "linux":
        raise RuntimeError("Linux isolation required")
    tasks = lookup(path)
    send({"handshake": identity(path), "environment": grade_environment()})
    for i, line in enumerate(sys.stdin.buffer):
        if len(line) > MAX_MESSAGE:
            raise ValueError("request size")
        data = json.loads(line)
        if (
            set(data) != {"task", "lang", "text", "serial"}
            or data["serial"] != i
            or data["lang"] not in LANGS
        ):
            raise ValueError("invalid public request")
        reply = verify(tasks[data["task"]], data["lang"], data["text"])
        send(dict(serial=i, reply=reply))


class Client:
    def __init__(self, process, path, identity=contract):
        self.process = process
        self.serial = 0
        self.messages = queue.Queue()
        self.thread = threading.Thread(target=self.pump, daemon=True)
        self.thread.start()
        self.hello = self.receive(40)
        if self.hello["handshake"] != identity(path):
            raise ValueError("public tool version mismatch")

    def pump(self):
        while line := self.process.stdout.readline(MAX_MESSAGE + 1):
            self.messages.put(line)
            if len(line) > MAX_MESSAGE:
                break
        self.messages.put(None)

    def receive(self, timeout):
        try:
            line = self.messages.get(timeout=timeout)
        except queue.Empty as e:
            raise RuntimeError("feedback process timeout") from e
        if not line or len(line) > MAX_MESSAGE:
            raise RuntimeError("missing or oversized public reply")
        return json.loads(line)

    def __call__(self, task, lang, text):
        started = time.monotonic()
        command = dict(task=task["id"], lang=lang, text=text, serial=self.serial)
        line = json.dumps(command, ensure_ascii=True).encode() + b"\n"
        if len(line) > MAX_MESSAGE:
            raise ValueError("excessive edit")
        self.process.stdin.write(line)
        self.process.stdin.flush()
        result = self.receive(40)
        if result["serial"] != self.serial:
            raise RuntimeError("out of order feedback")
        self.serial += 1
        return {**result["reply"], "wall": time.monotonic() - started}


def launch(config, module="eval.rewire.feedback"):
    if config is None:
        return [sys.executable, "-u", "-m", module]
    command = json.loads(config.read_bytes())
    if (
        not isinstance(command, list)
        or not command
        or not all(type(v) is str and v for v in command)
    ):
        raise ValueError("expected an owner-controlled command vector")
    return command


@contextlib.contextmanager
def bridge(config=None, path=PUBLIC, *, identity=contract, module="eval.rewire.feedback"):
    """The owner supplies a fixed command. No model input can reach its arguments."""
    with subprocess.Popen(
        launch(config, module),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as proc:
        try:
            yield Client(proc, path, identity)
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=PUBLIC)
    args = parser.parse_args()
    serve(args.public)


if __name__ == "__main__":
    main()
