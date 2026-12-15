"""One interface-preserving change with a different linked body at every root."""

import argparse
import csv
import json
import os
import random
import tempfile
from pathlib import Path

from axiom import VERSION
from axiom.core import digest
from axiom.modular import Engine
from axiom.modules import execute, resolve
from axiom.revision import MAX_CHANGES, Editor
from axiom.session import decode, encoded
from axiom.verify import z

from .incremental import FIXTURE, distribution, ms, now, pin

SEED = 101041
TARGET = "common.cap"


def key(i):
    return f"policy.quote_{i}"


def common(bound):
    return (
        f"def cap x:u32 -> u32\neffects pure\npre true\npost le result 200000\nbody min x {bound}\n"
    )


def fixture(size):
    if not 2 <= size <= FIXTURE:
        raise ValueError("fixture size")
    return {
        "format": 1,
        "entry": key(size - 1),
        "bindings": {
            TARGET: common(100),
            **{
                key(i): {
                    "signature": f"def quote_{i} x:u32 -> u32 effects pure post le result {200000 + i}",
                    "let": [["base", TARGET, "x"]],
                    "body": f"add base {i}",
                }
                for i in range(1, size)
            },
        },
    }


def schedule(samples, warmups, seed):
    if samples < 1 or warmups < 0 or samples + warmups + 1 > MAX_CHANGES:
        raise ValueError("edit count")
    r = random.Random(seed)
    values = r.sample(range(1000, 190000), samples + warmups + 1)
    jobs = []
    for i, bound in enumerate(values):
        phase = "first" if i == 0 else "warmup" if i <= warmups else "timed"
        pair = i == 0 or i == warmups or (i > warmups and (i - warmups) % 10 == 0)
        order = r.choice(("full-first", "edit-first")) if pair else "edit"
        jobs.append((phase, bound, order))
    return jobs


def full(doc, engine):
    t0 = now()
    graph = resolve(doc)
    t1 = now()
    proof = engine.verify(graph)
    t2 = now()
    if (
        proof["status"] != "proved"
        or proof["checked"] != 1
        or proof["reused"] != len(graph.units) - 1
    ):
        raise RuntimeError(("full verification", proof.get("code")))
    return (
        graph,
        proof["key"],
        dict(full_check_link_ms=ms(t0, t1), full_proof_ms=ms(t1, t2), full_ms=ms(t0, t2)),
    )


def edit(editor, bound):
    request = encoded(dict(op="edit", base=editor.revision, body=f"min x {bound}")).encode()
    t0 = now()
    reply = editor.request(decode(request))
    encoded(reply)
    t1 = now()
    fields = ("check_ms", "link_ms", "proof_ms", "checked", "reused", "solver_calls", "relinked")
    return reply, dict(total_ms=ms(t0, t1), **{k: reply[k] for k in fields})


def run(work, *, size, samples, warmups, seed):
    jobs = schedule(samples, warmups, seed)
    doc = fixture(size)
    output = work / "saved.axm"
    t0 = now()
    editor = Editor(doc, TARGET, output)
    t1 = now()
    initial = editor.request({"op": "head"})
    if (
        initial["fanout"] != size - 1
        or len({u.identity for u in editor.module.units.values()}) != size
    ):
        raise RuntimeError("expected unique bodies and full invalidation")
    print(f"editor ready in {ms(t0, t1) / 1000:.3f}s", flush=True)
    t2 = now()
    control = Engine()
    baseline = control.verify(resolve(doc))
    t3 = now()
    if baseline.get("key") != initial["proof"] or baseline["checked"] != size:
        raise RuntimeError("inconsistent start")
    print(f"full baseline ready in {ms(t2, t3) / 1000:.3f}s", flush=True)
    rows = []
    latest = 100
    for phase, bound, order in jobs:
        prev = editor.module
        doc["bindings"][TARGET] = common(bound)
        times = dict(full_check_link_ms="", full_proof_ms="", full_ms="")
        if order == "full-first":
            other, proof, times = full(doc, control)
        reply, statistics = edit(editor, bound)
        if order == "edit-first":
            other, proof, times = full(doc, control)
        if reply["status"] == "proved":
            if (reply["checked"], reply["reused"], reply["relinked"]) != (1, size - 1, size):
                raise RuntimeError("unexpected invalidation")
            if any(prev.linked[name] == editor.module.linked[name] for name in prev.order):
                raise RuntimeError("missed caller")
            if order != "edit" and (editor.module != other or reply["proof"] != proof):
                raise RuntimeError("clean mismatch")
            latest = bound
        elif editor.module != prev:
            raise RuntimeError("failed edit changed the snapshot")
        rows.append(
            dict(
                sample=phase,
                bound=bound,
                order=order,
                status=reply["status"],
                code=reply.get("code", ""),
                snapshot=editor.module.snapshot,
                **statistics,
                **times,
            )
        )
    print("edits done, verifying export", flush=True)
    t4 = now()
    saved = editor.request(dict(op="save", base=editor.revision))
    t5 = now()
    if saved["status"] != "saved":
        raise RuntimeError(("clean save", saved.get("code")))
    restored = resolve(json.loads(output.read_bytes()))
    if restored != editor.module or saved["snapshot"] != rows[-1]["snapshot"]:
        raise RuntimeError("reopen")
    for i in range(1, size):
        for x in (0, latest - 1, latest, 2**32 - 1):
            if execute(restored, (x,), key(i)) != min(x, latest) + i:
                raise RuntimeError("wrong result")
    return rows, dict(
        compiler=VERSION,
        solver=z.get_version_string(),
        os=os.name,
        definitions=size,
        samples=samples,
        warmups=warmups,
        seed=seed,
        initial=initial["snapshot"],
        final=saved["snapshot"],
        bytes=saved["bytes"],
        revisions=editor.revision,
        output_checks=4 * (size - 1),
        open_s=ms(t0, t1) / 1000,
        control_open_s=ms(t2, t3) / 1000,
        save_s=ms(t4, t5) / 1000,
        schedule=digest("fanout-order", jobs),
    )


def report(path):
    info = json.loads((path / "fixture.json").read_bytes())
    with (path / "latency.csv").open(newline="", encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    jobs = schedule(info["samples"], info["warmups"], info["seed"])
    if (
        [(r["sample"], int(r["bound"]), r["order"]) for r in rows] != jobs
        or digest("fanout-order", jobs) != info["schedule"]
        or rows[-1]["snapshot"] != info["final"]
        or any((r["order"] == "edit") != (r["full_ms"] == "") for r in rows)
    ):
        raise ValueError("invalid schedule")
    measured = [r for r in rows if r["sample"] == "timed"]
    paired = [r for r in measured if r["order"] != "edit"]
    failures = [r for r in rows if r["status"] != "proved"]
    n = info["definitions"]
    if info["revisions"] + len(failures) != len(rows) or any(
        (int(r["checked"]), int(r["reused"]), int(r["relinked"])) != (1, n - 1, n)
        for r in rows
        if r["status"] == "proved"
    ):
        raise ValueError("invalidation")
    return dict(
        fixture=info,
        failures=len(failures),
        timeouts=sum(r["code"] == "timeout" for r in failures),
        warm={
            k: distribution([float(r[k]) for r in measured])
            for k in ("check_ms", "link_ms", "proof_ms", "total_ms")
        },
        controls=len(paired),
        paired={
            k: distribution([float(r[k]) for r in paired])
            for k in ("full_check_link_ms", "full_proof_ms", "full_ms", "total_ms")
        }
        if paired
        else {},
    )


def write(out, rows, info):
    (out / "fixture.json").write_text(
        json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="ascii", newline="\n"
    )
    with (out / "latency.csv").open("x", newline="", encoding="ascii") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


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
        write(args.out, rows, dict(core=args.core, **info))
    print(json.dumps(report(args.out), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
