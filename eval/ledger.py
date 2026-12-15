"""Local-only experimental records. File names never contain model text."""

import contextlib
import json
import os
import tempfile
from pathlib import Path

from axiom.core import digest


def put(path, kind, body):
    """The first writer wins. A partial write can never look like a completed record."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"kind": kind, "body": body, "seal": digest("ledger/" + kind, body)}
    encoded = (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)
    return data["seal"]


def get(path, kind):
    data = json.loads(path.read_bytes())
    if (
        set(data) != {"kind", "body", "seal"}
        or data["kind"] != kind
        or data["seal"] != digest("ledger/" + kind, data["body"])
    ):
        raise ValueError(f"unverified {kind} record")
    return data["body"]


@contextlib.contextmanager
def writer(root):
    """Prevent concurrent resumption under one OS. Use only one host at a time."""
    with (root / ".writer.lock").open("a+b") as f:
        if f.tell() == 0:
            f.write(b"0")
            f.flush()
        f.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def claim(path, job):
    """Only a successful new claim is permission to issue a request."""
    if path.exists():
        if get(path, "started")["job"] != job:
            raise ValueError("foreign attempt")
        return False
    from .pilot import timestamp

    put(path, "started", {"job": job, "when": timestamp()})
    return True
