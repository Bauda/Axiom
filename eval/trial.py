"""Plan, issue, resume and independently score the zero-paid public change trial."""

import argparse
import csv
import json
import math
import os
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

from axiom import VERSION
from axiom.core import digest

from .change_judge import grade_one
from .change_protocol import LIMIT, SEED, STUDY, TIMEOUT, VIEWS, request
from .changes import CASES, prepared
from .ledger import claim, get, put, writer
from .local import CONFIG, MODEL_ID, MODEL_SHA, sha, worker
from .metrics import board_samples, peak_rss
from .pilot import timestamp

ADMISSION = Path("research/007-admission.csv")
DEADLINE = 90
TASKS = {t.name: t for t in CASES}


def schedule():
    tasks = list(CASES)
    random.Random(SEED).shuffle(tasks)
    rows = []
    for i, t in enumerate(tasks):
        arms = list(VIEWS)
        j = i % len(arms)
        for arm in arms[j:] + arms[:j]:
            row = {
                "task": t.name,
                "family": t.family,
                "arm": arm,
                "seed": SEED,
                "task_id": digest("task", t.public),
                "prompt_id": digest("messages", request(t, arm)),
            }
            row["id"] = digest("job", [STUDY, row, MODEL_SHA, LIMIT])
            rows.append(row)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate change task")
    return rows


def sources():
    files = [
        *Path("axiom").glob("*.py"),
        Path("axiom/driver.c"),
        *Path("eval").glob("*.py"),
        ADMISSION,
    ]
    return {f.as_posix(): sha(f) for f in sorted(files)}


def plan():
    rows = schedule()
    return {
        "study": STUDY,
        "model": MODEL_ID,
        "tasks": len(TASKS),
        "views": VIEWS,
        "calls": len(rows),
        "repeats": 1,
        "seed": SEED,
        "id": digest("order", rows),
        "max_tokens_each": LIMIT,
        "max_output_tokens": LIMIT * len(rows),
        "request_deadline_s": TIMEOUT,
        "combined_deadline_s": DEADLINE,
        "input_token_estimate": math.ceil(
            sum(len(json.dumps(request(t, a))) for t in CASES for a in VIEWS) / 3
        ),
        "estimated_s": len(rows) * 60 / 50,
        "storage_mib_estimate": 32,
        "basis": "three input characters per token and 60 generated at 50 tokens/s per request, grading excluded",
        "paid_cap": 0,
        "energy_kwh": None,
        "exclusions": ["hosted calls", "locked tasks", "replication"],
    }


def configuration(server):
    return {
        "kind": "empirical",
        "study": STUDY,
        "plan": plan(),
        "order": schedule(),
        "sources": sources(),
        "weights": MODEL_SHA,
        "server": sha(server),
        "libraries": {p.name: sha(p) for p in sorted(server.resolve().parent.glob("*.dll"))},
        "config": CONFIG,
        "temperature": 0,
        "cache_prompt": False,
        "thinking": False,
        "host": platform.platform(),
        "python": platform.python_version(),
        "compiler": VERSION,
    }


def manifest(root):
    m = get(root / "manifest.json", "manifest")
    if (
        m["kind"] != "empirical"
        or m["study"] != STUDY
        or m["sources"] != sources()
        or m["order"] != schedule()
        or m["plan"] != plan()
        or m["weights"] != MODEL_SHA
    ):
        raise ValueError("ineligible or changed study")
    return m


def attempt(root, row):
    r = get(root / "attempts" / (row["id"] + ".json"), "attempt")
    if (
        r.get("kind") != "empirical"
        or r.get("job") != row
        or digest("messages", r["messages"]) != row["prompt_id"]
    ):
        raise ValueError("foreign answer")
    if get(root / "claims" / row["id"], "started")["job"] != row:
        raise ValueError("foreign claim")
    return r


def record(client, row, session):
    messages = request(TASKS[row["task"]], row["arm"])
    if digest("messages", messages) != row["prompt_id"]:
        raise ValueError("prompt changed")
    start = time.monotonic()
    fields = {
        "kind": "empirical",
        "job": row,
        "session": session,
        "messages": messages,
        "started": timestamp(),
        "wall_kwh": None,
        "cost": None,
        "billed_calls": 0,
        "tools": [],
    }
    if client is None:
        fields.update(stage="interrupted", reason="interrupted")
    else:
        try:
            reply = client.chat(messages, seed=SEED, limit=LIMIT, timeout=TIMEOUT)
            fields.update(stage="generated", reply=reply)
            if time.monotonic() - start > TIMEOUT:
                fields.update(stage="deadline", reason="timeout")
        except TimeoutError:
            fields.update(stage="deadline", reason="timeout")
        except (OSError, ValueError, KeyError) as e:
            fields.update(stage="infrastructure", reason=type(e).__name__)
    fields.update(
        elapsed=time.monotonic() - start if client else None,
        ended=timestamp(),
        server_peak_bytes=peak_rss(client.pid) if client else None,
    )
    return fields


def capture(args):
    root = args.trial
    m = configuration(args.server)
    if args.cmd == "run":
        root.mkdir(parents=True, exist_ok=False)
        put(root / "manifest.json", "manifest", m)
    elif m != manifest(root):
        raise ValueError("attempt environment changed")
    with writer(root):
        pending = []
        for row in m["order"]:
            path = root / "attempts" / (row["id"] + ".json")
            if path.exists():
                attempt(root, row)
            elif (root / "claims" / row["id"]).exists():
                # Never reissue a claimed request, including an unacknowledged one.
                put(path, "attempt", record(None, row, None))
            else:
                pending.append((row, path))
        if not pending:
            print("No unclaimed requests.")
            return
        session = root / ("session-" + str(time.time_ns()))
        session.mkdir()
        start = time.monotonic()
        with (
            board_samples(session / "board.csv"),
            worker(args.server, args.model, session / "worker.log") as client,
        ):
            warm = client.chat(
                [{"role": "user", "content": "Reply with the digit 1."}], limit=4, timeout=240
            )
            props = client.request("props")
            put(
                session / "start.json",
                "startup",
                {
                    "at": timestamp(),
                    "seconds": time.monotonic() - start,
                    "greeting": warm,
                    "template": props.get("chat_template"),
                    "build": props.get("build_info"),
                },
            )
            for i, (row, path) in enumerate(pending, 1):
                if not claim(root / "claims" / row["id"], row):
                    raise ValueError("duplicate claim")
                answer = record(client, row, session.name)
                put(path, "attempt", answer)
                print(i, len(pending), row["task"], row["arm"], answer["stage"], flush=True)
            put(
                session / "end.json",
                "session",
                {
                    "at": timestamp(),
                    "seconds": time.monotonic() - start,
                    "server_peak_bytes": peak_rss(client.pid),
                    "requests": len(pending),
                },
            )


def verdict(root, row, view, a):
    r = get(root / "grades" / (row["id"] + "-" + view + ".json"), "verdict")
    if (
        r.get("job") != row
        or r.get("view") != view
        or r.get("kind") != "empirical"
        or r.get("attempt_id") != digest("attempt", a)
    ):
        raise ValueError("foreign grade")
    return r


def grade_environment():
    versions = {}
    for name, args in {
        "rustc": ["rustc", "-vV"],
        "cc": ["cc", "--version"],
        "ld": ["ld", "--version"],
        "bubblewrap": [os.environ.get("BWRAP", "bwrap"), "--version"],
    }.items():
        versions[name] = subprocess.check_output(args, text=True, timeout=10).strip()
    if not versions["rustc"].startswith("rustc 1.90.0 "):
        raise ValueError("expected Rust 1.90.0")
    from axiom.native import llvm
    from axiom.verify import z

    return {
        "host": platform.platform(),
        "python": platform.python_version(),
        "tools": versions,
        "llvm": list(llvm.llvm_version_info),
        "solver": z.get_version_string(),
    }


def score(root):
    if sys.platform != "linux":
        raise RuntimeError("run in the Linux judge environment")
    m = manifest(root)
    with writer(root):
        env = grade_environment()
        if (root / "judge.json").exists():
            if env != get(root / "judge.json", "judge"):
                raise ValueError("judge changed")
        else:
            put(root / "judge.json", "judge", env)
        with ADMISSION.open() as f:
            approved = {r["task"]: r for r in csv.DictReader(f)}
        if set(approved) != set(TASKS):
            raise ValueError("unapproved task")
        # No grading before the full set of final answers has been sealed.
        for cell in m["order"]:
            attempt(root, cell)
        active = None
        for i, row in enumerate(m["order"], 1):
            t = TASKS[row["task"]]
            if active != t.name:
                active = t.name
                data = prepared(t)
                if (
                    approved[active]["oracle"] != digest("change-oracle", list(data[1:]))
                    or approved[active]["prior"] != t.base().identity
                ):
                    raise ValueError("reference mismatch")
            a = attempt(root, row)
            for view in VIEWS[row["arm"]]:
                path = root / "grades" / (row["id"] + "-" + view + ".json")
                if path.exists():
                    verdict(root, row, view, a)
                    continue
                start = time.monotonic()
                if a["stage"] in ("interrupted", "deadline"):
                    g = {"outcome": a["reason"]}
                else:
                    try:
                        g = grade_one(t, view, a, data)
                    except subprocess.TimeoutExpired:
                        g = {"outcome": "timeout"}
                duration = time.monotonic() - start
                if a["elapsed"] is not None and duration + a["elapsed"] > DEADLINE:
                    g["before_deadline_check"] = g["outcome"]
                    g["outcome"] = "timeout"
                put(
                    path,
                    "verdict",
                    {
                        "job": row,
                        "view": view,
                        "attempt_id": digest("attempt", a),
                        "kind": "empirical",
                        "judge_id": digest("judge", env),
                        "ended": timestamp(),
                        "grade_s": duration,
                        **g,
                    },
                )
            print(i, len(m["order"]), flush=True)


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="cmd", required=True)
    subs.add_parser("plan")
    for action in ("run", "resume"):
        run = subs.add_parser(action)
        run.add_argument("server", type=Path)
        run.add_argument("model", type=Path)
        run.add_argument("trial", type=Path)
    subs.add_parser("score").add_argument("trial", type=Path)
    export = subs.add_parser("report")
    export.add_argument("trial", type=Path)
    export.add_argument("csv", type=Path)
    subs.add_parser("compare").add_argument("csv", type=Path)
    args = parser.parse_args()
    if args.cmd == "plan":
        print(json.dumps(plan(), indent=2))
    elif args.cmd in ("run", "resume"):
        capture(args)
    elif args.cmd == "score":
        score(args.trial)
    else:
        from .comparison import compare, export_csv

        if args.cmd == "report":
            export_csv(args.trial, args.csv)
        print(json.dumps(compare(args.csv), indent=2))


if __name__ == "__main__":
    main()
