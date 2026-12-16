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

from . import change_protocol as changes
from .change_judge import grade_one
from .changes import CASES, prepared
from .ledger import claim, get, put, writer
from .local import MODEL_ID, MODEL_SHA, sha, worker
from .metrics import board_samples, peak_rss
from .pilot import timestamp

ADMISSION = Path("research/007-admission.csv")
DEADLINE = 90
TASKS = {t.name: t for t in CASES}


def inventory(study):
    tasks = getattr(study, "CASES", CASES)
    lookup = {t.name: t for t in tasks}
    if not tasks or len(lookup) != len(tasks):
        raise ValueError("invalid inventory")
    return lookup


def admission(study):
    return getattr(study, "ADMISSION", ADMISSION)


def seeds(study):
    return getattr(study, "SEEDS", (study.SEED,))


def schedule(study=changes):
    rows = [r for seed in seeds(study) for r in single_round(study, seed)]
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate or empty schedule")
    return rows


def single_round(study, seed):
    tasks = list(inventory(study).values())
    random.Random(seed).shuffle(tasks)
    rows = []
    for i, t in enumerate(tasks):
        arms = list(study.VIEWS)
        j = i % len(arms)
        for arm in arms[j:] + arms[:j]:
            row = {
                "task": t.name,
                "family": t.family,
                "arm": arm,
                "seed": seed,
                "task_id": digest("task", t.public),
                "prompt_id": digest("messages", study.request(t, arm)),
            }
            grammar = study.grammar(t, arm)
            if grammar is not None:
                row["grammar_id"] = digest("gbnf", grammar)
            row["id"] = digest("job", [study.STUDY, row, MODEL_SHA, study.limit(arm)])
            rows.append(row)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate change task")
    return rows


def sources(study=changes):
    files = [
        *Path("axiom").glob("*.py"),
        Path("axiom/driver.c"),
        *Path("eval").glob("*.py"),
        admission(study),
        *getattr(study, "EXTRA_SOURCES", ()),
    ]
    return {f.as_posix(): sha(f) for f in sorted(files)}


def plan(study=changes):
    rows = schedule(study)
    return {
        "study": study.STUDY,
        "model": MODEL_ID,
        "tasks": len(inventory(study)),
        "views": study.VIEWS,
        "calls": len(rows),
        "repeats": len(seeds(study)),
        **({"seeds": list(seeds(study))} if hasattr(study, "SEEDS") else {}),
        "seed": study.SEED,
        "id": digest("order", rows),
        "max_tokens_each": {arm: study.limit(arm) for arm in study.VIEWS},
        "max_output_tokens": sum(study.limit(r["arm"]) for r in rows),
        "request_deadline_s": study.TIMEOUT,
        "combined_deadline_s": DEADLINE,
        "input_token_estimate": math.ceil(
            len(seeds(study))
            * sum(
                len(json.dumps(study.request(t, a)))
                for t in inventory(study).values()
                for a in study.VIEWS
            )
            / 3
        ),
        "estimated_s": sum(study.estimate(r["arm"]) for r in rows) / 50,
        "storage_mib_estimate": 32 * len(seeds(study)),
        "basis": "three input characters per token and 60 answer tokens plus any reasoning allowance, at 50 tokens/s, grading excluded",
        "paid_cap": 0,
        "energy_kwh": None,
        "exclusions": ["hosted calls", "locked tasks", "replication"],
    }


def configuration(server, study=changes):
    if hasattr(study, "require_compiler"):
        study.require_compiler(VERSION)
    return {
        "kind": "empirical",
        "study": study.STUDY,
        "plan": plan(study),
        "order": schedule(study),
        "sources": sources(study),
        "weights": MODEL_SHA,
        "server": sha(server),
        "libraries": {p.name: sha(p) for p in sorted(server.resolve().parent.glob("*.dll"))},
        "config": study.CONFIG,
        "settings": study.SETTINGS,
        "host": platform.platform(),
        "python": platform.python_version(),
        "compiler": VERSION,
    }


def manifest(root, study=changes):
    m = get(root / "manifest.json", "manifest")
    if (
        m["kind"] != "empirical"
        or m["study"] != study.STUDY
        or m["sources"] != sources(study)
        or m["order"] != schedule(study)
        or m["plan"] != plan(study)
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


def record(client, row, session, study=changes):
    task = inventory(study)[row["task"]]
    messages = study.request(task, row["arm"])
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
    if hasattr(study, "assistance"):
        fields.update(study.assistance(task, row["arm"]))
    if client is None:
        fields.update(stage="interrupted", reason="interrupted")
    else:
        try:
            kw = {"seed": row["seed"]} if hasattr(study, "SEEDS") else {}
            reply = study.generate(client, messages, task, row["arm"], **kw)
            fields.update(stage="generated", reply=reply)
            if time.monotonic() - start > study.TIMEOUT:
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


def capture(args, study=changes):
    root = args.trial
    m = configuration(args.server, study)
    if args.cmd == "run":
        root.mkdir(parents=True, exist_ok=False)
        put(root / "manifest.json", "manifest", m)
    elif m != manifest(root, study):
        raise ValueError("attempt environment changed")
    with writer(root):
        pending = []
        for row in m["order"]:
            path = root / "attempts" / (row["id"] + ".json")
            if path.exists():
                attempt(root, row)
            elif (root / "claims" / row["id"]).exists():
                # Never reissue a claimed request, including an unacknowledged one.
                put(path, "attempt", record(None, row, None, study))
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
            worker(args.server, args.model, session / "worker.log", config=study.CONFIG) as client,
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
                answer = record(client, row, session.name, study)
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


def score(root, study=changes):
    if hasattr(study, "require_compiler"):
        study.require_compiler(VERSION)
    if sys.platform != "linux":
        raise RuntimeError("run in the Linux judge environment")
    m = manifest(root, study)
    with writer(root):
        env = grade_environment()
        if hasattr(study, "external_tools"):
            env["tools"].update(study.external_tools())
        decisions = (
            study.preselected(root, m["order"], env) if hasattr(study, "preselected") else None
        )
        if (root / "judge.json").exists():
            if env != get(root / "judge.json", "judge"):
                raise ValueError("judge changed")
        else:
            put(root / "judge.json", "judge", env)
        tasks = inventory(study)
        with admission(study).open() as f:
            approved = {r["task"]: r for r in csv.DictReader(f)}
        if set(approved) != set(tasks):
            raise ValueError("unapproved task")
        # No grading before the full set of final answers has been sealed.
        for cell in m["order"]:
            attempt(root, cell)
        grade = getattr(study, "grade_one", grade_one)
        active = None
        for i, row in enumerate(m["order"], 1):
            t = tasks[row["task"]]
            if active != t.name:
                active = t.name
                if hasattr(study, "prepare_grade"):
                    data = study.prepare_grade(t, approved[active])
                else:
                    data = prepared(t)
                    if (
                        approved[active]["oracle"] != digest("change-oracle", list(data[1:]))
                        or approved[active]["prior"] != t.base().identity
                    ):
                        raise ValueError("reference mismatch")
            a = attempt(root, row)
            for view in study.VIEWS[row["arm"]]:
                path = root / "grades" / (row["id"] + "-" + view + ".json")
                if path.exists():
                    verdict(root, row, view, a)
                    continue
                start = time.monotonic()
                if a["stage"] in ("interrupted", "deadline"):
                    g = {"outcome": a["reason"]}
                else:
                    try:
                        if decisions is None:
                            g = grade(t, view, a, data)
                        else:
                            g = grade(t, view, a, data, decisions[row["id"]])
                    except subprocess.TimeoutExpired:
                        g = {"outcome": "timeout"}
                duration = time.monotonic() - start
                if decisions is not None:
                    g.update(study.choice_cost(view, decisions[row["id"]]))
                prep_s = g.get("prep_ms", a.get("prep_ms", 0)) / 1000
                if a["elapsed"] is not None and duration + a["elapsed"] + prep_s > DEADLINE:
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
    parser.add_argument(
        "--study",
        choices=("changes", "decoding", "reapply", "policy", "review", "language"),
        default="changes",
    )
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
    study = changes
    if args.study == "decoding":
        from . import decoding as study
    if args.study == "reapply":
        from . import reapply as study
    if args.study == "policy":
        from .policies import study
    if args.study == "review":
        from .review import study
    if args.study == "language":
        from .marv import study
    if args.cmd == "plan":
        print(json.dumps(plan(study), indent=2))
    elif args.cmd in ("run", "resume"):
        capture(args, study)
    elif args.cmd == "score":
        score(args.trial, study)
    else:
        from .comparison import compare, export_csv

        if args.cmd == "report":
            export_csv(args.trial, args.csv, study)
        print(json.dumps(compare(args.csv, study), indent=2))


if __name__ == "__main__":
    main()
