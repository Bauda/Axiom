"""Replay and append in a trusted parent. Reply only after committing a complete record."""

import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .core import Fault
from .flow import STDIO
from .flow_runtime import Machine, frames, rejected
from .journal import MAX_REPLY, append, header, initialize, locked, recover, replay


@contextmanager
def engine(flow, native):
    if not native:
        yield Machine(flow).reply
        return
    from .flow_native import build_flow

    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "step.exe"
        build_flow(flow, path)
        with subprocess.Popen(
            [path, "--stdio"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        ) as proc:

            def step(frame):
                if b"\n" in frame:
                    raise Fault("inconsistent", "frame")
                proc.stdin.write(frame + b"\n")
                proc.stdin.flush()
                answer = proc.stdout.readline(MAX_REPLY + 1)
                if (
                    len(answer) > MAX_REPLY
                    or not answer.endswith(b"\n")
                    or answer in (b"!internal\n", b"!invariant\n", b"!ensures\n")
                ):
                    raise Fault("inconsistent", "native transition")
                return answer

            try:
                yield step
                proc.stdin.close()
                if proc.wait(timeout=10) != 0:
                    raise Fault("inconsistent", "native exit")
            finally:
                if proc.poll() is None:
                    proc.kill()


def manage(flow, args):
    from .flow_cli import proved

    header(flow)
    proved(flow)
    match args:
        case ["init", path]:
            return initialize(flow, path)
        case ["audit", path] | ["audit", path, "--expect", _]:
            with locked(path) as stream:
                tip, _ = replay(
                    stream, flow, Machine(flow).reply, args[-1] if len(args) == 4 else None
                )
                return {"status": "checked", "flow": flow.identity, **tip.info()}
        case ["recover", path, "-o", out] | ["recover", path, "-o", out, "--expect", _]:
            with locked(path) as stream:
                tip, tail = replay(
                    stream,
                    flow,
                    Machine(flow).reply,
                    args[-1] if len(args) == 6 else None,
                    allow_partial=True,
                )
                if not tail:
                    raise Fault("usage", expected="a journal with a partial final record")
                recover(stream, tip, out, flow)
                return {"status": "recovered", "tail_bytes": tail, **tip.info()}
        case _:
            raise Fault("usage", expected="axc docs get flow.journal")


def run(flow, path, streams, *, native=False, expected=None):
    from .flow_cli import proved

    header(flow)
    if set(streams) != set(STDIO) or streams[STDIO[0]] is streams[STDIO[1]]:
        raise Fault("effect", "stdio", expected=STDIO)
    reader, writer = (streams[k] for k in STDIO)
    if not reader.readable() or not writer.writable():
        raise Fault("effect", "stdio", expected=STDIO)
    proved(flow)
    read = getattr(reader, "read1", reader.read)
    with locked(path, writing=True) as stream, engine(flow, native) as step:
        tip, _ = replay(stream, flow, step, expected)
        for frame in frames(iter(lambda: read(65536), b"")):
            response = step(frame) if frame is not None else rejected(10)
            # Even a business rejection can advance a logical clock. Only external
            # input rejections are guaranteed to precede every store.
            if not response.startswith(b"!"):
                tip = append(stream, tip, frame, response)
            if writer.write(response) != len(response):
                raise OSError("short reply")
            writer.flush()
