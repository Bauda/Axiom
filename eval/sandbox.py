"""Linux-only judge boundary for untrusted scalar programs.

The parent passes examples on stdin and keeps expected outputs outside.
Failure to create the requested isolation never falls back to local execution.
"""

import ctypes
import json
import os
import platform
import shutil
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

# Only calls needed for the loader, CPython, Rust's single-threaded startup and pipes.
# No sockets, process creation, privilege changes, namespace or mount operations.
SYSCALLS = [
    "read",
    "write",
    "close",
    "exit",
    "exit_group",
    "execve",
    "access",
    "openat",
    "newfstatat",
    "stat",
    "fstat",
    "lstat",
    "statx",
    "readlink",
    "readlinkat",
    "getdents64",
    "lseek",
    "pread64",
    "getcwd",
    "brk",
    "mmap",
    "mprotect",
    "munmap",
    "mremap",
    "madvise",
    "futex",
    "rt_sigaction",
    "rt_sigprocmask",
    "rt_sigreturn",
    "sigaltstack",
    "arch_prctl",
    "set_tid_address",
    "set_robust_list",
    "rseq",
    "prlimit64",
    "getrandom",
    "getpid",
    "gettid",
    "getuid",
    "geteuid",
    "getgid",
    "getegid",
    "clock_gettime",
    "gettimeofday",
    "time",
    "sched_getaffinity",
    "fcntl",
    "ioctl",
    "dup",
    "dup2",
    "dup3",
    "writev",
    "readv",
    "getppid",
    "uname",
    "sysinfo",
    "poll",
    "ppoll",
    "wait4",
    "waitid",
]
LIMIT = 2 << 20


class Unavailable(RuntimeError):
    pass


def policy(stream):
    try:
        lib = ctypes.CDLL("libseccomp.so.2")
    except OSError as e:
        raise Unavailable("libseccomp.so.2 is required") from e
    ptr = ctypes.c_void_p
    lib.seccomp_init.restype = ptr
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ptr, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_export_bpf.argtypes = [ptr, ctypes.c_int]
    lib.seccomp_release.argtypes = [ptr]
    ctx = lib.seccomp_init(0x00050001)  # SCMP_ACT_ERRNO(EPERM)
    if not ctx:
        raise Unavailable("seccomp init failed")
    try:
        for name in SYSCALLS:
            syscall = lib.seccomp_syscall_resolve_name(name.encode())
            if syscall < 0 or lib.seccomp_rule_add(ctx, 0x7FFF0000, syscall, 0) != 0:
                raise Unavailable(f"cannot allow {name}")
        if lib.seccomp_export_bpf(ctx, stream.fileno()) != 0:
            raise Unavailable("cannot create syscall filter")
        stream.seek(0)
    finally:
        lib.seccomp_release(ctx)


@dataclass
class Execution:
    status: str
    exit: int | None
    stdout: bytes
    stderr: bytes
    elapsed: float


def execute(candidate: Path, language: str, data: bytes, *, wall=3.0, memory_mib=256, argv=()):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise Unavailable("run in x86-64 Linux with unprivileged user namespaces")
    tool = os.environ.get("BWRAP") or shutil.which("bwrap")
    if not tool or not Path(tool).is_file() or not shutil.which("prlimit"):
        raise Unavailable("bubblewrap and prlimit are required")
    if not (0.05 <= wall <= 60) or len(data) > LIMIT or not (32 <= memory_mib <= 1024):
        raise ValueError("outside judge limits")
    candidate = candidate.resolve(strict=True)
    if not candidate.is_file() or candidate.stat().st_size > 64 << 20:
        raise ValueError("expected one candidate file")
    mounts = [
        "--ro-bind",
        "/lib/x86_64-linux-gnu",
        "/lib/x86_64-linux-gnu",
        "--ro-bind",
        "/lib64/ld-linux-x86-64.so.2",
        "/lib64/ld-linux-x86-64.so.2",
    ]
    if language == "python":
        python = Path("/usr/bin/python3").resolve(strict=True)
        stdlib = Path("/usr/lib") / python.name
        mounts += ["--ro-bind", str(python), str(python), "--ro-bind", str(stdlib), str(stdlib)]
        run = [str(python), "-I", "-S", "-B", "/candidate"]
    elif language == "native":
        run = ["/candidate"]
    else:
        raise ValueError("unsupported candidate")
    started = time.perf_counter()
    with (
        tempfile.TemporaryFile() as filt,
        tempfile.TemporaryFile() as out,
        tempfile.TemporaryFile() as err,
        tempfile.TemporaryFile() as report,
    ):
        policy(filt)
        args = [
            "prlimit",
            f"--as={memory_mib << 20}",
            f"--fsize={LIMIT}",
            "--nofile=64",
            "--core=0",
            f"--cpu={int(wall) + 1}",
            "--",
            tool,
            "--unshare-all",
            "--unshare-user",
            "--disable-userns",
            "--clearenv",
            "--die-with-parent",
            "--new-session",
            "--cap-drop",
            "ALL",
            "--hostname",
            "axiom",
            "--json-status-fd",
            str(report.fileno()),
            *mounts,
            "--ro-bind",
            str(candidate),
            "/candidate",
            "--remount-ro",
            "/",
            "--seccomp",
            str(filt.fileno()),
            "--",
            *run,
            *argv,
        ]
        try:
            proc = subprocess.run(
                args,
                input=data,
                stdout=out,
                stderr=err,
                pass_fds=(filt.fileno(), report.fileno()),
                timeout=wall,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
            )
        except subprocess.TimeoutExpired:
            return Execution("timeout", None, b"", b"", time.perf_counter() - started)
        out.seek(0)
        err.seek(0)
        output = out.read(LIMIT)
        diagnostics = err.read(4096)
        report.seek(0)
        states = [json.loads(line) for line in report]
        if (
            len(states) < 2
            or "net-namespace" not in states[0]
            or "pid-namespace" not in states[0]
            or "exit-code" not in states[-1]
        ):
            raise Unavailable(diagnostics.decode(errors="replace")[:300])
        if len(output) >= LIMIT or proc.returncode in (-signal.SIGXFSZ, 128 + signal.SIGXFSZ):
            status = "output_limit"
        elif proc.returncode != 0:
            status = "crash"
        else:
            status = "ok"
        return Execution(
            status, proc.returncode, output, diagnostics, time.perf_counter() - started
        )
