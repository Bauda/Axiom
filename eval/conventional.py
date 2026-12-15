"""Trusted function wrappers. Run untrusted Python and compiled Rust only in the judge."""

import functools
import json
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

from .sandbox import Unavailable


def unfence(answer):
    stripped = answer.strip()
    match = re.fullmatch(r"```(?:python|py|rust|rs)?[ \t]*\n(.*?)\n```", stripped, re.DOTALL)
    return match[1].strip() if match else stripped


def python_source(d, answer):
    body = textwrap.dedent(answer)
    if not body.strip():
        raise ValueError("empty")
    signature = ", ".join(d.names)
    values = ", ".join(
        f"(s[{i}]=='true')" if t == "bool" else f"int(s[{i}])" for i, t in enumerate(d.types)
    )
    check = "type(v) is bool" if d.ret == "bool" else "type(v) is int and 0<=v<=4294967295"
    return f"""def {d.name}({signature}):
{textwrap.indent(body, "    ")}

import sys
for line in sys.stdin:
    s=line.split()
    v={d.name}({values})
    if not ({check}): raise ValueError("out of range")
    print(str(v).lower())
"""


def rust_source(d, answer):
    signature = ", ".join(f"{n}: {t}" for n, t in d.params)
    values = ", ".join(f"s.next().unwrap().parse::<{t}>().unwrap()" for t in d.types)
    return f"""#![forbid(unsafe_code)]
use std::io::BufRead;
fn {d.name}({signature}) -> {d.ret} {{
{answer}
}}
fn main() {{
    for line in std::io::stdin().lock().lines() {{
        let text = line.unwrap();
        let mut s = text.split_whitespace();
        println!("{{}}", {d.name}({values}));
    }}
}}
"""


@functools.lru_cache(maxsize=1)
def sysroot():
    root = Path(
        subprocess.check_output(["rustc", "--print", "sysroot"], text=True, timeout=10).strip()
    )
    if not (root / "bin/rustc").is_file() or root in (Path("/"), Path("/usr")):
        raise Unavailable("expected a standalone Rust toolchain directory")
    return root.resolve()


def compile_rust(source, output):
    """Compile in disposable namespaces. Never execute a binary at build time."""
    tool = os.environ.get("BWRAP") or shutil.which("bwrap")
    if not tool:
        raise Unavailable("bubblewrap required")
    with (
        tempfile.TemporaryDirectory() as work,
        tempfile.TemporaryFile() as logs,
        tempfile.TemporaryFile() as report,
    ):
        work = Path(work)
        src = work / "unit.rs"
        src.write_text(source)
        (work / "out").mkdir()
        mounts = []
        for path in (
            "/lib/x86_64-linux-gnu",
            "/lib64/ld-linux-x86-64.so.2",
            "/usr/lib/gcc",
            "/usr/libexec/gcc",
            "/usr/bin/cc",
            "/usr/bin/ld",
            "/usr/bin/as",
        ):
            mounts.extend(["--ro-bind", path, path])
        args = [
            "prlimit",
            "--as=3221225472",
            "--fsize=33554432",
            "--cpu=20",
            "--nproc=256",
            "--core=0",
            "--nofile=256",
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
            "--symlink",
            "/lib/x86_64-linux-gnu",
            "/usr/lib/x86_64-linux-gnu",
            "--ro-bind",
            str(sysroot()),
            "/rust",
            "--setenv",
            "PATH",
            "/usr/bin:/rust/bin",
            "--setenv",
            "LD_LIBRARY_PATH",
            "/rust/lib",
            "--dev",
            "/dev",
            "--size",
            "268435456",
            "--tmpfs",
            "/tmp",
            "--ro-bind",
            str(src),
            "/unit.rs",
            "--bind",
            str(work / "out"),
            "/out",
            "--chdir",
            "/tmp",
            "--remount-ro",
            "/",
            "--",
            "/rust/bin/rustc",
            "--sysroot",
            "/rust",
            "--edition=2021",
            "-Copt-level=3",
            "-Coverflow-checks=yes",
            "-Cpanic=abort",
            "-Ccodegen-units=1",
            "-Clinker-features=-lld",
            "-o",
            "/out/candidate",
            "/unit.rs",
        ]
        p = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            stdout=logs,
            stderr=logs,
            timeout=25,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
            pass_fds=(report.fileno(),),
        )
        logs.seek(0)
        diagnostic = logs.read(4096).decode(errors="replace")
        report.seek(0)
        states = [json.loads(line) for line in report]
        if len(states) < 2 or "net-namespace" not in states[0] or "exit-code" not in states[-1]:
            raise Unavailable(diagnostic[:500])
        if p.returncode:
            return diagnostic or "compile_error"
        product = work / "out/candidate"
        if product.is_symlink() or not product.is_file() or product.stat().st_nlink != 1:
            raise Unavailable("invalid build product")
        shutil.copyfile(product, output)
        output.chmod(0o700)
        return ""
