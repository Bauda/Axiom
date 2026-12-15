"""Scripted schema changes. Each addition has an explicit legacy value."""

import argparse
import io
import json
import subprocess
import tempfile
from pathlib import Path

from axiom.durable import run
from axiom.flow import STDIO, parse_flow, read_toml, resolve
from axiom.flow_native import build_flow
from axiom.flow_relation import Adapter, compare_flows
from axiom.flow_runtime import Machine, frames, rejected
from axiom.journal import initialize, locked, replay
from axiom.migrate import migrate
from axiom.revision import write_new

from .applications import APPS
from .verify_apps import histories, source

FIELDS = {"totals": "paused", "kv": "metadata_only", "alerts": "dry_run"}


def evolve(app):
    doc = read_toml(source(app))
    field = FIELDS[app]
    doc["schema"] = 2
    doc["input"] += " " + field + ":bool"
    doc["sample"].insert(len(doc["input"].split()) - 1, False)
    rules = doc["rule"]
    if app == "totals":
        doc["let"][0] = doc["let"][0].replace("= amount", "= not paused and amount")
        doc["ensures"] = doc["ensures"].replace("out_code == 1", "out_code == (2 if paused else 1)")
        rules[-1]["emit"][0] = "2 if paused else 1"
    if app == "kv":
        doc["requires"] = [doc["requires"], "not metadata_only or op == 0"]
        doc["ensures"] = [
            doc["ensures"].replace("data if op == 0", "data if not metadata_only and op == 0"),
            "out_expires_at == (deadline if op == 0 and out_code == 0 else 0)",
        ]
        doc["output"] += " expires_at:u32"
        for r in rules:
            if r["name"] == "get":
                r["emit"][2] = "data if present and not metadata_only else 0"
                r["emit"].append("deadline if present else 0")
            else:
                r["emit"].append("0")
    if app == "alerts":
        doc["requires"] = [doc["requires"], "not dry_run or op == 2"]
        doc["output"] += " would_enqueue:bool"
        doc["ensures"] = [
            doc["ensures"],
            "out_would_enqueue == (dry_run and out_code == 0)",
            "not dry_run or (new_ticket == ticket and new_phase == phase and new_expiry == expiry and new_ready == ready and new_tries == tries)",
        ]
        for r in rules:
            r["emit"].append("False")
        i = next(i for i, r in enumerate(rules) if r["name"] == "enqueue")
        rules.insert(
            i,
            dict(
                name="probe",
                when="dry_run and selected and until > now",
                set={"clock": "now"},
                emit=["0", "epoch", "0", "0", "True"],
            ),
        )
    return resolve(doc)


FEATURES = {
    "totals": (
        b"2\t1\t4\t1\ttext\n2\t1\t5\t0\tz\n",
        b"2\t0\t0\t0\t4\n0\t5\t1\t5\t1\n",
    ),
    "kv": (
        b"2\t1\t4\t1\t42\t0\t1\t70\t0\n2\t0\t4\t0\t0\t0\t5\t0\t1\n2\t0\t4\t0\t0\t0\t5\t0\t0\n",
        b"0\t1\t0\t0\n0\t1\t0\t70\n0\t1\t42\t70\n",
    ),
    "alerts": (
        b"2\t0\t4\t1\t0\t5\t1\t0\t3\t0\t0\n"
        b"2\t2\t4\t1\t0\t0\t1\t0\t4\t50\t1\n2\t2\t4\t1\t0\t0\t1\t0\t4\t50\t0\n",
        b"0\t1\t0\t0\t0\n0\t1\t0\t0\t1\n0\t1\t1\t0\t0\n",
    ),
}


def native_replay(app, adapter, data, reference):
    before, after = Machine(adapter.old), Machine(adapter.new)
    translated, answers = bytearray(), bytearray()
    for line, expected in zip(frames([data]), reference.splitlines(keepends=True), strict=True):
        result = before.reply(line) if line is not None else rejected(10)
        if result != expected:
            raise RuntimeError("legacy answer")
        if result.startswith(b"!"):
            continue
        mapped = adapter.translate(line)
        answer = after.apply(mapped)
        if b"\t".join(adapter.project(answer[:-1].split(b"\t"))) + b"\n" != result:
            raise RuntimeError("translated answer")
        translated.extend(mapped + b"\n")
        answers.extend(answer)
    if before.snapshot() != after.snapshot():
        raise RuntimeError("translated rows")
    with tempfile.TemporaryDirectory() as folder:
        binary = Path(folder) / "evolved.exe"
        build_flow(adapter.new, binary)
        for payload, want in ((translated, answers), FEATURES[app]):
            got = subprocess.run(
                [binary, "--stdio"],
                input=bytes(payload),
                capture_output=True,
                timeout=30,
                check=True,
            )
            if got.stdout != want:
                raise RuntimeError("native answer")
    return answers.count(b"\n")


def examples(app, n):
    old = parse_flow(source(app))
    new = evolve(app)
    adapted = Adapter(old, new, ((FIELDS[app], False),))
    report = compare_flows(adapted)
    if report["status"] != "proved":
        raise RuntimeError(report)
    mismatch = compare_flows(Adapter(old, new, ((FIELDS[app], True),)))
    if mismatch.get("code") != "behavior_change" or not mismatch["replayed"]:
        raise RuntimeError(mismatch)
    data, reference = histories(app, n, 52631)
    checked = native_replay(app, adapted, data, reference)
    if app != "totals":
        with tempfile.TemporaryDirectory() as work:
            initial = Path(work) / "old.axl"
            out = Path(work) / "new.axl"
            initialize(old, initial)
            answer = io.BytesIO()
            run(old, initial, {STDIO[0]: io.BytesIO(data), STDIO[1]: answer})
            if answer.getvalue() != reference:
                raise RuntimeError("legacy behavior")
            first = initial.read_bytes()
            result = migrate(adapted, initial, out)
            if initial.read_bytes() != first:
                raise RuntimeError("old file changed")
            with locked(out) as journal:
                tip, _ = replay(journal, new, Machine(new).reply, result["tip"])
            if checked != tip.count:
                raise RuntimeError("missing migrated records")
    return {
        "before": old.identity,
        "after": new.identity,
        "default": FIELDS[app] + "=false",
        "compatible": report["status"],
        "wrong_default": mismatch["status"],
        "valid_frames": checked,
        "new_feature_frames": FEATURES[app][1].count(b"\n"),
        "native_mismatches": 0,
        "records": reference.count(b"\n"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", choices=APPS)
    parser.add_argument("-o", type=Path)
    parser.add_argument("--random", type=int, default=128)
    args = parser.parse_args()
    if args.write:
        if not args.o:
            parser.error("--write requires -o NEW_PATH")
        write_new(args.o, evolve(args.write).source().encode("utf-8"))
    elif args.o or not 0 <= args.random <= 20000:
        parser.error("choose --random 0..20000 or --write APP -o NEW_PATH")
    else:
        print(json.dumps({a: examples(a, args.random) for a in APPS}, indent=2))


if __name__ == "__main__":
    main()
