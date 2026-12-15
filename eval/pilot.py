"""Frozen, zero-paid-call development study. Generate on the GPU host, grade on Linux."""

import argparse
import datetime as dt
import json
import math
import os
import platform
import random
import subprocess
import tempfile
import time
from pathlib import Path

from axiom.core import Fault, digest
from axiom.grammar import gbnf
from axiom.native import build
from axiom.projection import exact, infix
from axiom.verify import verify

from .conventional import compile_rust, python_source, rust_source, unfence
from .judge import encode
from .local import CONFIG, MODEL_ID, MODEL_SHA, sha, worker
from .pilot_tasks import GRADERS, catalog, definition, vectors
from .projections import FAMILIAR, PREFIX
from .sandbox import Unavailable, execute

ARMS = ["math", "python", "rust", "prefix", "grammar"]
VIEWS = {"math": ["math", "checked", "strict", "same-python"]}
SEED = 20261215
LIMIT = 192
INSTRUCTIONS = {
    "math": FAMILIAR,
    "python": "Write just the body of this Python 3 function, including return. No def line, markdown or explanation. No side effects or imports. Inputs and outputs typed int are unsigned 32-bit values. Use ordinary Python arithmetic internally.",
    "rust": "Write only the inside of this Rust 2021 function, without the fn declaration or outer braces. No markdown or explanation. Use safe standard Rust, no I/O. All arithmetic is checked including intermediate values. The last expression returns the value.",
    "prefix": "Complete the function in Axiom. Output only the single prefix expression replacing ?. No markdown or explanation. Checked arithmetic. if is lazy. "
    + PREFIX,
}
INSTRUCTIONS["grammar"] = INSTRUCTIONS["prefix"]


def timestamp():
    return dt.datetime.now(dt.UTC).isoformat()


def generate_request(task, arm):
    name, _, signature, requirement, old = task
    d = definition(task)
    if old:
        requirement += "\nPrevious behavior (Python-style pseudocode): " + old
    if arm == "rust":
        sig = f"fn {name}(" + ", ".join(f"{n}: {t}" for n, t in d.params) + ") -> " + d.ret
    elif arm == "python":
        mapping = {"u32": "int", "bool": "bool"}
        sig = (
            f"def {name}("
            + ", ".join(f"{n}: {mapping[t]}" for n, t in d.params)
            + ") -> "
            + mapping[d.ret]
            + ":"
        )
    elif arm == "math":
        sig = name + " " + signature
    else:
        sig = d.source()
    messages = [
        {"role": "system", "content": INSTRUCTIONS[arm]},
        {"role": "user", "content": requirement + "\n" + sig},
    ]
    return {"messages": messages, "grammar": gbnf(d) if arm == "grammar" else None}


def make_plan():
    tasks = catalog()
    rng = random.Random(SEED)
    rng.shuffle(tasks)
    rows = []
    for i, task in enumerate(tasks):
        j = i % len(ARMS)
        for arm in ARMS[j:] + ARMS[:j]:
            prompt = generate_request(task, arm)
            rows.append(
                {
                    "task": task[0],
                    "family": task[1],
                    "arm": arm,
                    "seed": SEED,
                    "task_id": digest("task", task),
                    "prompt_id": digest("request", prompt),
                    "id": digest("cell", [task, arm, SEED, prompt, LIMIT, MODEL_SHA]),
                }
            )
    return rows


def sources():
    paths = [
        "eval/pilot.py",
        "eval/pilot.json",
        "eval/pilot_tasks.py",
        "eval/conventional.py",
        "eval/local.py",
        "eval/sandbox.py",
        "eval/tasks.py",
        "eval/judge.py",
        "eval/projections.py",
    ]
    return {
        str(p).replace(os.sep, "/"): sha(p)
        for p in [*map(Path, paths), *sorted(Path("axiom").glob("*.py")), Path("axiom/driver.c")]
    }


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def manifest(server):
    return {
        "version": 1,
        "started": timestamp(),
        "model": MODEL_ID,
        "weights": MODEL_SHA,
        "seed": SEED,
        "max_tokens": LIMIT,
        "timeout": 60,
        "temperature": 0,
        "paid_cap": 0,
        "config": CONFIG,
        "platform": platform.platform(),
        "server": sha(server),
        "server_libs": {p.name: sha(p) for p in sorted(Path(server).parent.glob("*.dll"))},
        "sources": sources(),
        "order": make_plan(),
        "views": VIEWS,
    }


def capture(args):
    trial = args.trial
    info = manifest(args.server)
    if args.cmd == "run":
        trial.mkdir(parents=True, exist_ok=False)
        save(trial / "manifest.json", info)
        (trial / "answers").mkdir()
    else:
        original = read(trial / "manifest.json")
        info["started"] = original["started"]
        if info != original:
            raise ValueError("configuration or sources changed")
    tasks = {t[0]: t for t in catalog()}
    pending = [r for r in info["order"] if not (trial / "answers" / (r["id"] + ".json")).exists()]
    if not pending:
        return
    session = trial / ("session-" + str(time.time_ns()))
    session.mkdir()
    start = time.monotonic()
    with worker(args.server, args.model, session / "worker.log") as client:
        warm = client.chat(
            [{"role": "user", "content": "Reply with the digit 1."}], limit=4, timeout=240
        )
        props = client.request("props")
        save(
            session / "startup.json",
            {
                "seconds": time.monotonic() - start,
                "greeting": warm,
                "template": props.get("chat_template"),
                "build": props.get("build_info"),
            },
        )
        for i, row in enumerate(pending, 1):
            target = trial / "answers" / (row["id"] + ".json")
            request = generate_request(tasks[row["task"]], row["arm"])
            if digest("request", request) != row["prompt_id"]:
                raise ValueError("stale prompt")
            save(target.with_suffix(".started"), {"when": timestamp(), "session": session.name})
            before = time.monotonic()
            try:
                reply = client.chat(**request, seed=SEED, limit=LIMIT, timeout=60)
                record = {"stage": "generated", "reply": reply}
            except (OSError, ValueError, KeyError) as e:
                record = {"stage": "infrastructure", "reason": type(e).__name__}
            save(
                target,
                {
                    **row,
                    **record,
                    "ended": timestamp(),
                    "elapsed": time.monotonic() - before,
                    "request": request,
                    "answer_id": digest("answer", record),
                },
            )
            print(i, len(pending), row["task"], row["arm"], record["stage"], flush=True)


def axiom_candidate(d, arm, text, path):
    if arm in ("math", "strict"):
        if arm == "strict" and text.split()[:1] == ["return"]:
            raise Fault("syntax")
        candidate, proof = exact(d, text)
    elif arm == "checked":
        candidate = infix(d, text)
        proof = {"contract": verify(candidate)}
    else:
        candidate = d.put(text)
        proof = {"contract": verify(candidate)}
    if proof["contract"]["status"] != "proved":
        raise Fault("unverified", detail=proof["contract"])
    obj = build(candidate, path)
    return {"evidence": proof, "object": obj["object"]["id"]}


def grade_one(task, row, view):
    if row["stage"] != "generated":
        return {"outcome": "infrastructure", "reason": row["reason"]}
    answer = row["reply"]
    if answer["stop"] == "length":
        return {"outcome": "truncated"}
    body = unfence(answer["output"])
    if not body:
        return {"outcome": "empty"}
    d = definition(task)
    info = {}
    with tempfile.TemporaryDirectory() as work:
        candidate = Path(work) / "candidate"
        language = "native"
        start = time.monotonic()
        if view in ("python", "same-python"):
            if view == "same-python" and body.split()[:1] != ["return"]:
                body = "return " + body
            candidate.write_text(python_source(d, body))
            language = "python"
        elif view == "rust":
            err = compile_rust(rust_source(d, body), candidate)
            if err:
                return {"outcome": "compile_error", "diagnostic": err}
        else:
            try:
                info = axiom_candidate(d, view, body, candidate)
            except Fault as e:
                detail = e.info.get("detail", {})
                if e.code in (
                    "link_error",
                    "backend_missing",
                    "linker_missing",
                    "object_format",
                ) or detail.get("code") in ("solver_missing", "solver_error"):
                    raise Unavailable(e.code) from e
                return {"outcome": e.code, "detail": e.json()}
        build_s = time.monotonic() - start
        values = vectors(task)
        expected = [str(GRADERS[task[0]](*x)).lower().encode() for x in values]
        raw = encode(values)
        io = execute(
            candidate, language, raw, wall=3, argv=("--batch",) if language == "native" else ()
        )
        outcome = io.status
        if outcome == "ok":
            outcome = "pass" if io.stdout.splitlines() == expected else "wrong"
        return {
            "outcome": outcome,
            "candidate": sha(candidate),
            "build_s": build_s,
            "run_s": io.elapsed,
            "cases": len(values),
            "input_bytes": len(raw),
            "output_bytes": len(io.stdout),
            "exit": io.exit,
            "stderr": io.stderr.decode(errors="replace")[:512],
            **info,
        }


def grade(trial):
    info = read(trial / "manifest.json")
    if info["sources"] != sources() or info["order"] != make_plan():
        raise ValueError("pilot inputs changed")
    tasks = {t[0]: t for t in catalog()}
    results = trial / "grades"
    results.mkdir(exist_ok=True)
    for i, cell in enumerate(info["order"], 1):
        row = read(trial / "answers" / (cell["id"] + ".json"))
        if (
            any(row[k] != v for k, v in cell.items())
            or digest("request", row["request"]) != cell["prompt_id"]
        ):
            raise ValueError("attempt identity mismatch")
        if (
            digest("answer", {k: row[k] for k in ("stage", "reply", "reason") if k in row})
            != row["answer_id"]
        ):
            raise ValueError("attempt content mismatch")
        for arm in VIEWS.get(row["arm"], [row["arm"]]):
            file = results / (row["id"] + "-" + arm + ".json")
            if file.exists():
                continue
            begin = time.monotonic()
            try:
                verdict = grade_one(tasks[row["task"]], row, arm)
            except subprocess.TimeoutExpired:
                verdict = {"outcome": "timeout"}
            save(
                file,
                {
                    **cell,
                    "view": arm,
                    "answer_id": row["answer_id"],
                    **verdict,
                    "ended": timestamp(),
                    "grade_s": time.monotonic() - begin,
                },
            )
        print(i, len(info["order"]), flush=True)


def plan():
    rows = make_plan()
    char_count = sum(
        len(json.dumps(generate_request(t, a)["messages"])) for a in ARMS for t in catalog()
    )
    return {
        "tasks": len(catalog()),
        "arms": ARMS,
        "views": VIEWS,
        "calls": len(rows),
        "repeats": 1,
        "seed": SEED,
        "max_output_tokens": len(rows) * LIMIT,
        "input_token_estimate": math.ceil(char_count / 3),
        "estimate_basis": "three characters per input token, 40 generated tokens per call, 50 tokens/s",
        "model_seconds_estimate": round(40 * len(rows) / 50),
        "request_deadline_s": 60,
        "storage_mib_estimate": 16,
        "paid_cap": 0,
        "exclusions": ["frontier", "locked study"],
        "id": digest("order", rows),
    }


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="cmd", required=True)
    subs.add_parser("plan")
    for action in ("run", "resume"):
        run = subs.add_parser(action)
        run.add_argument("server", type=Path)
        run.add_argument("model", type=Path)
        run.add_argument("trial", type=Path)
    subs.add_parser("grade").add_argument("trial", type=Path)
    args = parser.parse_args()
    if args.cmd == "plan":
        print(json.dumps(plan()))
    elif args.cmd == "grade":
        grade(args.trial)
    else:
        capture(args)


if __name__ == "__main__":
    main()
