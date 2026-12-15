"""Owner-held append capability. A guest receives neither a file name nor a descriptor."""

import hashlib
import os
import stat
import struct
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .core import Fault
from .flow import JOURNAL, MAX_FRAME
from .revision import write_new

MAGIC = b"AXFLOW\x00\x01"
MARK = b"EV01"
LENGTHS = struct.Struct("<4sIHH")
HEADER_SIZE = LENGTHS.size + 16
LIMIT_BYTES = 64 * 1024 * 1024
LIMIT_RECORDS = 65536
MAX_REPLY = 88


def checksum(tag, *chunks):
    acc = hashlib.sha256(b"axiom/flow-journal/1/" + tag + b"\0")
    for chunk in chunks:
        acc.update(chunk)
    return acc.digest()


def header(flow):
    if not set(JOURNAL) <= set(flow.effects):
        raise Fault("effect", "journal", expected=JOURNAL)
    return MAGIC + bytes.fromhex(flow.identity)


@dataclass(frozen=True)
class Tip:
    count: int
    length: int
    stamp: bytes

    def info(self):
        return {"records": self.count, "bytes": self.length, "tip": self.stamp.hex()}


def initialize(flow, path):
    data = header(flow)
    try:
        write_new(path, data)
    except FileExistsError as e:
        raise Fault("output_exists") from e
    return {"status": "created", **Tip(0, len(data), checksum(b"start", data)).info()}


def lock(handle, writing):
    try:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK if writing else msvcrt.LK_NBRLCK, 1)
        else:
            import fcntl

            fcntl.flock(
                handle.fileno(), fcntl.LOCK_NB | (fcntl.LOCK_EX if writing else fcntl.LOCK_SH)
            )
    except OSError as e:
        raise Fault("journal_lock") from e


@contextmanager
def locked(path, *, writing=False):
    """No implicit create or truncate. Use only a single-link regular file in a trusted directory."""
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise Fault("permission", "journal")
    flags = (os.O_RDWR | os.O_APPEND) if writing else os.O_RDONLY
    flags |= (
        getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )
    fd = os.open(path, flags)
    with os.fdopen(fd, "r+b" if writing else "rb", buffering=0) as stream:
        actual = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(actual.st_mode)
            or actual.st_nlink != 1
            or not os.path.samestat(before, actual)
        ):
            raise Fault("permission", "journal")
        stream.seek(0)
        lock(stream, writing)
        yield stream


def packet(tip, frame, reply):
    if not 1 <= len(frame) <= MAX_FRAME or b"\n" in frame:
        raise Fault("journal_corrupt", record=tip.count + 1)
    if (
        not 2 <= len(reply) <= MAX_REPLY
        or reply.startswith(b"!")
        or not reply.endswith(b"\n")
        or b"\n" in reply[:-1]
    ):
        raise Fault("inconsistent", "journal")
    fields = LENGTHS.pack(MARK, tip.count + 1, len(frame), len(reply))
    lead = fields + checksum(b"lengths", tip.stamp, fields)[:16]
    stamp = checksum(b"record", tip.stamp, lead, frame, reply)
    data = lead + frame + reply + stamp
    advanced = Tip(tip.count + 1, tip.length + len(data), stamp)
    if advanced.count > LIMIT_RECORDS or advanced.length > LIMIT_BYTES:
        raise Fault("journal_full", **tip.info())
    return data, advanced


def append(stream, tip, frame, reply):
    if stream.closed or not stream.writable():
        raise Fault("permission", "journal")
    data, new = packet(tip, frame, reply)
    if os.fstat(stream.fileno()).st_size != tip.length:
        raise Fault("conflict", "journal")
    if stream.write(data) != len(data):
        raise OSError("incomplete record")
    stream.flush()
    os.fsync(stream.fileno())
    return new


def lengths(lead, tip):
    expected = MARK + struct.pack("<I", tip.count + 1)
    n = min(len(expected), len(lead))
    if lead[:n] != expected[:n]:
        raise Fault("journal_corrupt", record=tip.count + 1)
    if len(lead) < LENGTHS.size:
        return None
    fields = lead[: LENGTHS.size]
    _, _, size, output = LENGTHS.unpack(fields)
    partial = lead[LENGTHS.size :]
    if (
        not 1 <= size <= MAX_FRAME
        or not 2 <= output <= MAX_REPLY
        or partial != checksum(b"lengths", tip.stamp, fields)[: len(partial)]
    ):
        raise Fault("journal_corrupt", record=tip.count + 1)
    return None if len(lead) < HEADER_SIZE else (size, output)


def replay(stream, flow, reply, expected=None, *, allow_partial=False):
    root = header(flow)
    stream.seek(0)
    size = os.fstat(stream.fileno()).st_size
    if size > LIMIT_BYTES:
        raise Fault("journal_full")
    if stream.read(len(root)) != root:
        raise Fault("journal_identity", expected=flow.identity)
    tip = Tip(0, len(root), checksum(b"start", root))
    while tip.length < size:
        if tip.count >= LIMIT_RECORDS:
            raise Fault("journal_full", **tip.info())
        lead = stream.read(HEADER_SIZE)
        sizes = lengths(lead, tip)
        if sizes is None:
            break
        n, m = sizes
        rest = stream.read(n + m + 32)
        if len(rest) < n + m:
            break
        frame, result = rest[:n], rest[n : n + m]
        if (
            b"\n" in frame
            or result.startswith(b"!")
            or not result.endswith(b"\n")
            or b"\n" in result[:-1]
        ):
            raise Fault("journal_corrupt", record=tip.count + 1)
        data, advanced = packet(tip, frame, result)
        if not data.startswith(lead + rest):
            raise Fault("journal_corrupt", record=tip.count + 1)
        if len(rest) < n + m + 32:
            break
        if reply(frame) != result:
            raise Fault("journal_replay", record=tip.count + 1)
        tip = advanced
    if os.fstat(stream.fileno()).st_size != size or stream.tell() != size:
        raise Fault("conflict", "journal")
    if expected is not None and expected != tip.stamp.hex():
        raise Fault("conflict", "journal", **tip.info())
    if tip.length != size and not allow_partial:
        raise Fault("journal_partial", tail_bytes=size - tip.length, **tip.info())
    return tip, size - tip.length


@contextmanager
def staged(out):
    """Expose the complete file at a fresh name only after independent verification."""
    path = Path(out)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as copy:
        tmp = Path(copy.name)
        try:
            yield copy
            copy.flush()
            os.fsync(copy.fileno())
            copy.close()
            try:
                os.link(tmp, path)
            except FileExistsError as e:
                raise Fault("output_exists") from e
        finally:
            copy.close()
            tmp.unlink(missing_ok=True)


def recover(stream, tip, out, flow):
    """Create a new, checked-prefix copy. Never truncate the source file."""
    from .flow_runtime import Machine

    stream.seek(0)
    with staged(out) as copy:
        left = tip.length
        while left:
            chunk = stream.read(min(left, 65536))
            if not chunk or copy.write(chunk) != len(chunk):
                raise OSError("short recovery copy")
            left -= len(chunk)
        replay(copy, flow, Machine(flow).reply, expected=tip.stamp.hex())
