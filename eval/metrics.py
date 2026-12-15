"""Session-scoped resource observations. Missing meters stay null."""

import contextlib
import ctypes
import os
import shutil
import subprocess
from pathlib import Path


def peak_rss(pid):
    """High-water mark for one process since start, not a per-request allocation."""
    try:
        if os.name != "nt":
            for line in Path(f"/proc/{pid}/status").read_text().splitlines():
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) * 1024
            return None
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = (
                ("cb", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                ("peak", ctypes.c_size_t),
                ("rest", ctypes.c_size_t * 7),
            )

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        open_process = kernel.OpenProcess
        open_process.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        open_process.restype = wintypes.HANDLE
        close = kernel.CloseHandle
        close.argtypes = [wintypes.HANDLE]
        query = kernel.K32GetProcessMemoryInfo
        query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        handle = open_process(0x1000 | 0x10, False, pid)
        if not handle:
            return None
        try:
            values = Counters()
            values.cb = ctypes.sizeof(values)
            return values.peak if query(handle, ctypes.byref(values), values.cb) else None
        finally:
            close(handle)
    except (OSError, ValueError, AttributeError):
        return None


@contextlib.contextmanager
def board_samples(path):
    """Optional total board readings. Never infer wall energy from these."""
    tool = shutil.which("nvidia-smi")
    if tool is None:
        yield
        return
    with path.open("xb") as out:
        try:
            proc = subprocess.Popen(
                [
                    tool,
                    "--query-gpu=timestamp,index,power.draw,memory.used,utilization.gpu",
                    "--format=csv,noheader,nounits",
                    "--loop-ms=500",
                ],
                stdout=out,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError:
            yield
            return
        try:
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
