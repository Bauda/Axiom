"""Measure real typed edits, solver work and durable publication on a scalar store."""

import argparse
import csv
import json
import math
import os
import random
import statistics
import tempfile
import time
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.parse import parse
from axiom.session import Session
from axiom.store import Store
from axiom.verify import z

FIXTURE = 10000
SEED = 101039


def pin(core):
    if core < 0:
        raise ValueError("invalid CPU")
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {core})
        if os.sched_getaffinity(0) != {core}:
            raise OSError("affinity")
    elif os.name == "nt":
        import ctypes
        from ctypes import wintypes

        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.GetCurrentProcess.restype = wintypes.HANDLE
        process = api.GetCurrentProcess()
        mask = ctypes.c_size_t
        if core >= ctypes.sizeof(mask) * 8:
            raise ValueError("processor group")
        api.SetProcessAffinityMask.argtypes = (wintypes.HANDLE, mask)
        api.GetProcessAffinityMask.argtypes = (
            wintypes.HANDLE,
            ctypes.POINTER(mask),
            ctypes.POINTER(mask),
        )
        actual, system = mask(), mask()
        if (
            not api.SetProcessAffinityMask(process, 1 << core)
            or not api.GetProcessAffinityMask(process, ctypes.byref(actual), ctypes.byref(system))
            or actual.value != 1 << core
        ):
            raise OSError("affinity")
    else:
        raise RuntimeError("single logical processor required")


def name(i):
    return f"policy.limit_{i}"


def unit(i):
    return parse(f"def limit_{i} x:u32 -> u32 effects pure post le result x body min x {i + 1}")


def now():
    return time.perf_counter_ns()


def ms(start, end):
    return (end - start) / 1e6


def step(db, i, bound, stage):
    binding = name(i)
    text = f"if gt x {bound} {bound} x"
    t0 = now()
    client = Session(db, edit=[binding])
    begin = client.request({"op": "begin"})
    ref = begin["bindings"][0]["ref"]
    t1 = now()
    change = client.request({"op": "patch", "ref": ref, "mode": "prefix", "text": text})
    if change.get("status") != "typed" or not change["changed"]:
        raise RuntimeError(change)
    check = client.request({"op": "check", "ref": change["ref"]})
    t2 = now()
    if check.get("status") != "typed" or check["holes"]:
        raise RuntimeError(check)
    proof = client.request({"op": "verify", "ref": change["ref"]})
    t3 = now()
    result = client.request({"op": "commit" if proof["status"] == "proved" else "abort"})
    t4 = now()
    if result.get("status") not in ("committed", "aborted"):
        raise RuntimeError(result)
    if result["status"] == "committed":
        if result["changed"] != [binding] or result["revision"] != begin["base"] + 1:
            raise RuntimeError("partial publication")
        actual = db.read(db.head(), binding)
        if actual != unit(i).put(text):
            raise RuntimeError("snapshot drift")
    return dict(
        sample=stage,
        unit=i,
        bound=bound,
        status=proof["status"],
        code=proof.get("code", ""),
        open_ms=ms(t0, t1),
        edit_ms=ms(t1, t2),
        check_ms=ms(t0, t2),
        verify_ms=ms(t2, t3),
        publish_ms=ms(t3, t4),
        total_ms=ms(t0, t4),
        calls=proof.get("solver_calls", 0),
    )


def run(work, *, size, samples, warmups, seed):
    if not (samples >= 1 and warmups >= 0 and samples + warmups < size):
        raise ValueError("need distinct bindings for first, warmup and timed edits")
    rng = random.Random(seed)
    ids = rng.sample(range(size), samples + warmups + 1)
    start = now()
    units = {name(i): unit(i) for i in range(size)}
    if len({d.identity for d in units.values()}) != size:
        raise RuntimeError("duplicate identity")
    path = work / "bench.axdb"
    with Store(path, create=True) as db:
        setup = now()
        base = db.publish(db.head(), units, create=True)
        end = now()
        print(f"bulk published in {ms(setup, end) / 1000:.3f}s", flush=True)
        rows = []
        for j, i in enumerate(ids):
            bound = size + 1 + j
            row = step(db, i, bound, "first" if j == 0 else "warmup" if j <= warmups else "timed")
            rows.append(row)
            if row["status"] == "proved":
                units[name(i)] = units[name(i)].put(f"if gt x {bound} {bound} x")
        head = db.head()
        if head.revision != base.revision + sum(r["status"] == "proved" for r in rows):
            raise RuntimeError("wrong revision count")
    before = now()
    with Store(path) as db:
        if db.head() != head:
            raise RuntimeError("reopen")
        audit = db.audit(expected=head.tip, reprove=False)
        after = now()
        if audit["unreachable"] or audit["bindings"] != size:
            raise RuntimeError("unexpected garbage")
        # Independent reconstruction. Compare every projection and content hash.
        restored = {n: db.definition(k) for n, k in db.entries(head).items()}
        if restored != units:
            raise RuntimeError("incremental differs from reconstruction")
    return rows, dict(
        compiler=VERSION,
        solver=z.get_version_string(),
        definitions=size,
        seed=seed,
        samples=samples,
        warmups=warmups,
        initial=base.root,
        final=head.root,
        events=audit["events"],
        bytes=path.stat().st_size,
        setup_s=ms(start, setup) / 1000,
        bulk_s=ms(setup, end) / 1000,
        audit_s=ms(before, after) / 1000,
        reconstruct_s=ms(after, now()) / 1000,
        schedule=digest("edit-order", ids),
        os=os.name,
    )


def distribution(series):
    xs = sorted(series)
    return dict(p50=statistics.median(xs), p95=xs[math.ceil(0.95 * len(xs)) - 1], maximum=max(xs))


def report(path):
    info = json.loads((path / "fixture.json").read_bytes())
    with (path / "latency.csv").open(newline="", encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    measured = [r for r in rows if r["sample"] == "timed"]
    if (
        len(measured) != info["samples"]
        or digest("edit-order", [int(row["unit"]) for row in rows]) != info["schedule"]
    ):
        raise ValueError("unexpected sample")
    failures = [r for r in rows if r["status"] != "proved"]
    names = ("open_ms", "edit_ms", "check_ms", "verify_ms", "publish_ms", "total_ms")
    return dict(
        fixture=info,
        first=rows[0],
        failures=len(failures),
        timeouts=sum(r["code"] == "timeout" for r in failures),
        warm={name: distribution([float(r[name]) for r in measured]) for name in names},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--core", type=int, default=4)
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--warmups", type=int, default=12)
    args = parser.parse_args()
    if not args.report:
        pin(args.core)
        args.out.mkdir(parents=True, exist_ok=False)
        with tempfile.TemporaryDirectory() as work:
            rows, info = run(
                Path(work), size=FIXTURE, samples=args.samples, warmups=args.warmups, seed=SEED
            )
        info["core"] = args.core
        (args.out / "fixture.json").write_text(
            json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="ascii", newline="\n"
        )
        with (args.out / "latency.csv").open("x", newline="", encoding="ascii") as f:
            w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(report(args.out), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
