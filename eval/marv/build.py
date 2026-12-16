"""Build the pinned Linux Marv control without host files or network in the build root."""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

from ..sandbox import Unavailable

ARCHIVE = "70c0263e422c457f930f24c1c77cd319fe932ea03a6d4bab1982ef5b09b753ce"
COMPILER = "86efea0f844a170caf7ffbfb21bd03579abaf25dd558165936a7eecbc526f05c"
RELEASE = "v0.10.1"
DRIVER = Path(__file__).with_name("driver.c")


def compiler():
    path = os.environ.get("MARV")
    if not path or not Path(path).is_file():
        raise Unavailable("set MARV to the pinned Linux x86-64 compiler")
    exe = Path(path).resolve(strict=True)
    if exe.stat().st_size != 13521792 or hashlib.sha256(exe.read_bytes()).hexdigest() != COMPILER:
        raise Unavailable("different Marv release")
    return exe


def command(tool, exe, work, *argv, linker=False):
    mounts = []
    for src, dst in (
        ("/lib/x86_64-linux-gnu", "/lib/x86_64-linux-gnu"),
        ("/lib64/ld-linux-x86-64.so.2", "/lib64/ld-linux-x86-64.so.2"),
        (exe, "/marv"),
        (work / "unit.mv", "/unit.mv"),
    ):
        mounts.extend(["--ro-bind", str(src), dst])
    if linker:
        for path in (
            "/usr/include",
            "/usr/lib/gcc",
            "/usr/libexec/gcc",
            "/usr/bin/cc",
            "/usr/bin/as",
            "/usr/bin/ld",
            "/usr/bin/nm",
        ):
            mounts.extend(["--ro-bind", path, path])
        mounts.extend(
            [
                "--symlink",
                "/lib/x86_64-linux-gnu",
                "/usr/lib/x86_64-linux-gnu",
                "--ro-bind",
                str(DRIVER.resolve()),
                "/driver.c",
            ]
        )
    with tempfile.TemporaryFile() as logs, tempfile.TemporaryFile() as report:
        args = [
            "prlimit",
            "--as=1073741824",
            "--cpu=10",
            "--core=0",
            "--fsize=33554432",
            "--nofile=128",
            "--nproc=256",
            "--",
            tool,
            "--unshare-all",
            "--unshare-user",
            "--disable-userns",
            "--clearenv",
            "--new-session",
            "--cap-drop",
            "ALL",
            "--die-with-parent",
            "--hostname",
            "builder",
            "--json-status-fd",
            str(report.fileno()),
            *mounts,
            "--setenv",
            "PATH",
            "/usr/bin",
            "--dev",
            "/dev",
            "--size",
            "67108864",
            "--tmpfs",
            "/tmp",
            "--chdir",
            "/tmp",
            "--bind",
            str(work / "out"),
            "/out",
            "--remount-ro",
            "/",
            "--",
            *argv,
        ]
        run = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            stdout=logs,
            stderr=logs,
            pass_fds=(report.fileno(),),
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
            timeout=15,
        )
        logs.seek(0)
        diagnostic = logs.read(4096).decode(errors="replace")
        report.seek(0)
        states = [json.loads(line) for line in report]
        if len(states) < 2 or "net-namespace" not in states[0] or "exit-code" not in states[-1]:
            raise Unavailable("Marv build isolation unavailable")
        return run.returncode, diagnostic


def product(path):
    if not path.exists():
        raise Unavailable("missing build product")
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 1 <= info.st_size <= 32 << 20:
        raise Unavailable("invalid build product")


def compile_marv(text, output, arity, fields):
    """Only trusted source framing and validated expression slots are supported."""
    if not 1 <= arity <= 16 or not 1 <= fields <= 16 or not 1 <= len(text.encode()) <= 131072:
        raise ValueError("outside policy subset")
    tool = os.environ.get("BWRAP") or shutil.which("bwrap")
    if not tool:
        raise Unavailable("bubblewrap required")
    exe = compiler()
    with tempfile.TemporaryDirectory() as root:
        work = Path(root)
        (work / "unit.mv").write_text(text, encoding="utf-8")
        out = work / "out"
        out.mkdir()
        code, log = command(
            tool,
            exe,
            work,
            "/marv",
            "build",
            "/unit.mv",
            "--entry",
            "step",
            "--emit",
            "object",
            "--out",
            "/out/unit.o",
        )
        if code:
            return log or "compile_error"
        product(out / "unit.o")
        code, log = command(
            tool, exe, work, "/usr/bin/nm", "-g", "--defined-only", "/out/unit.o", linker=True
        )
        entry = re.fullmatch(r"[a-f0-9]+ T (marv_b3_[a-f0-9]{64})\s*", log)
        if code or not entry:
            raise Unavailable("expected exactly one exported Marv function")
        flags = [
            "-DENTRY=" + entry[1],
            f"-DARITY={arity}",
            f"-DFIELDS={fields}",
            "-DPARAMETERS=" + ",".join(["int64_t"] * arity),
            "-DARGUMENTS=" + ",".join(f"args[{i}]" for i in range(arity)),
        ]
        code, log = command(
            tool,
            exe,
            work,
            "/usr/bin/cc",
            "-O2",
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-Wl,-z,noexecstack",
            *flags,
            "/driver.c",
            "/out/unit.o",
            "-o",
            "/out/candidate",
            linker=True,
        )
        if code:
            raise Unavailable("Marv control link failed: " + log[:350])
        path = out / "candidate"
        product(path)
        with path.open("rb") as src, output.open("xb") as dest:
            shutil.copyfileobj(src, dest)
        output.chmod(0o700)
    return ""
