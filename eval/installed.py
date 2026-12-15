"""Interact with a separate installed compiler, from an otherwise empty directory."""

import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from axiom.session import MAX_LINE, MAX_REPLY, encoded


class Installation:
    def __init__(self, python):
        self.python = Path(python).absolute()
        if not self.python.is_file():
            raise ValueError("missing installed interpreter")
        # A virtual environment interpreter may be a symlink. Resolving it
        # would accidentally select the base install on Unix.
        self.argv = [str(self.python), "-I", "-m", "axiom"]
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "LOCALAPPDATA", "LD_LIBRARY_PATH"}
        }

    def call(self, *args, source=""):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run(
                [*self.argv, *map(str, args), "--json"],
                input=source.encode(),
                capture_output=True,
                timeout=30,
                cwd=work,
                env=self.env,
            )
        if result.returncode:
            raise RuntimeError(f"installed compiler {args[0]} exited {result.returncode}")
        return json.loads(result.stdout)

    @contextmanager
    def session(self, db, *, edit, read):
        with (
            tempfile.TemporaryDirectory() as work,
            ThreadPoolExecutor(max_workers=1) as pool,
            subprocess.Popen(
                [*self.argv, "session", str(db.absolute()), "--edit", edit, "--read", read],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=work,
                env=self.env,
            ) as child,
        ):

            def request(data):
                line = encoded(data).encode("ascii") + b"\n"
                if len(line) > MAX_LINE:
                    raise ValueError("oversized request")
                child.stdin.write(line)
                child.stdin.flush()
                response = pool.submit(child.stdout.readline, MAX_REPLY + 4).result(timeout=15)
                if not response.endswith(b"\n"):
                    raise RuntimeError("session framing")
                return json.loads(response)

            try:
                yield request
                child.stdin.close()
                if child.wait(timeout=10):
                    raise RuntimeError("session failure")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()


def seed(folder, lesson, current, previous, read_name, read_source):
    """Authorized setup phase with both compiler installs. No source tree on the child path."""
    db = (folder / "case.axdb").absolute()
    owner = previous if lesson.upgrade else current
    owner.call("store", "init", db)
    first = owner.call("store", "add", db, 0, lesson.binding, "-", source=lesson.source)
    second = owner.call("store", "add", db, first["revision"], read_name, "-", source=read_source)
    checked = current.call("store", "audit", db, second["event"])
    if lesson.upgrade:
        if checked["current_policy"]:
            raise ValueError("expected an older publication policy")
        checked = current.call("store", "revalidate", db, second["revision"])
    if not checked["current_policy"]:
        raise ValueError("new policy mismatch")
    return db, checked


def begin(request, lesson, head):
    state = request({"op": "begin", "revision": head["revision"]})
    target = next(item for item in state["bindings"] if item["name"] == lesson.binding)
    patch = request({"op": "patch", "ref": target["ref"], "mode": "prefix", "text": lesson.invalid})
    if patch.get("status") not in ("typed", "draft"):
        raise ValueError("seed patch")
    target["ref"] = patch["ref"]
    failure = request({"op": "verify", "ref": target["ref"]})
    if failure.get("code") != lesson.diagnostic:
        raise ValueError("wrong failure")
    return state, failure


def reopen(current, db, lesson, head, read_name):
    """Independent process. Return immutable source and audit for subsequent scoring."""
    snap = current.call("store", "audit", db)
    if snap["revision"] not in (head["revision"], head["revision"] + 1):
        raise ValueError("unexpected number of commits")
    previous = current.call("store", "show", db, read_name, head["revision"])
    if previous["id"] != current.call("store", "show", db, read_name)["id"]:
        raise ValueError("unauthorized edit")
    answer = current.call("store", "show", db, lesson.binding)
    if answer["event"] != snap["event"] or snap["unreachable"]:
        raise ValueError("snapshot drift")
    return {"audit": snap, "after": answer, "before": head}
