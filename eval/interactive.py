"""Capture live interactive attempts. No grading imports in the inference process."""

import argparse
import json
import math
import platform
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from axiom.core import digest

from . import sampling
from .ledger import claim, get, put, writer
from .local import sha, worker
from .metrics import board_samples, peak_rss
from .pilot import timestamp


@dataclass(frozen=True)
class Experiment:
    dialogue: Callable
    preparation: Callable
    inventory: Callable
    schedule: Callable
    plan: Callable
    require_version: Callable
    bridge: Callable
    deadline: int
    request_timeout: int


def model_action(client, request, seed, timeout):
    reply = sampling.complete(
        client,
        request["messages"],
        request["profile"],
        seed=seed,
        grammar=request["grammar"],
        timeout=timeout,
    )
    text = reply["output"]
    visible = 0
    if text:
        tokens = client.request(
            "tokenize", dict(content=text, add_special=False, parse_special=False), timeout=10
        )
        visible = len(tokens["tokens"])
    return {**reply, "visible_tokens": visible, "seed": seed}


def perform(study, root, job, task, menu, client, tool, session):
    """Claim the entire interaction before the first turn and log responses as they arrive."""
    if not claim(root / "claims" / job["id"], job):
        raise ValueError("claimed attempt")
    started = time.monotonic()
    prep = study.preparation(menu, job["arm"])
    dialogue = study.dialogue(task, job["arm"], menu)
    base = dict(
        kind="empirical",
        job=job,
        session=session,
        started=timestamp(),
        prepare=prep,
        money=None,
        wall_kwh=None,
        paid_calls=0,
    )
    events = []
    while True:
        action = dialogue.next()
        if action["type"] == "final":
            final = action
            break
        remaining = study.deadline - prep - (time.monotonic() - started)
        if remaining <= 0:
            final = dict(type="final", stage="deadline", edit=None, selected=None)
            break
        if action["type"] == "model":
            answer = model_action(
                client, action, job["seed"] + dialogue.turns, min(remaining, study.request_timeout)
            )
        else:
            answer = tool(task, action["lang"], action["text"])
        elapsed = time.monotonic() - started
        event = dict(request=action, result=answer, elapsed=elapsed)
        path = root / "events" / job["id"] / (str(len(events)) + ".json")
        seal = put(path, "interaction", event)
        events.append(seal)
        dialogue.advance(action, answer)
    elapsed = time.monotonic() - started
    return dict(
        **base,
        events=events,
        elapsed=elapsed,
        deadline=prep + elapsed > study.deadline,
        final=final,
        calls=dialogue.turns,
        edits=dialogue.edits,
        questions=dialogue.questions,
        ended=timestamp(),
        server_peak_bytes=peak_rss(client.pid),
    )


def configuration(study, server, feedback):
    return dict(
        kind="empirical",
        plan=study.plan(),
        server=sha(server),
        platform=platform.platform(),
        python=platform.python_version(),
        feedback=feedback,
        libraries={p.name: sha(p) for p in sorted(server.resolve().parent.glob("*.dll"))},
    )


def capture(study, args):
    study.require_version()
    tasks, menus = study.inventory()
    jobs = study.schedule(tasks, menus)
    root = args.trial
    start = time.monotonic()
    with study.bridge(args.feedback) as tool:
        setup = time.monotonic() - start
        m = configuration(study, args.server, tool.hello)
        if args.action == "run":
            root.mkdir(parents=True, exist_ok=False)
            put(root / "manifest.json", "manifest", m)
        if m != get(root / "manifest.json", "manifest"):
            raise ValueError("changed configuration")
        with writer(root):
            pending = []
            for job in jobs:
                path = root / "attempts" / (job["id"] + ".json")
                if path.exists():
                    if get(path, "attempt")["job"] != job:
                        raise ValueError("foreign attempt")
                elif (root / "claims" / job["id"]).exists():
                    raise RuntimeError("interruption after claim. Incomplete trial. Do not retry.")
                else:
                    pending.append((job, path))
            if not pending:
                return
            directory = root / ("session-" + str(time.time_ns()))
            directory.mkdir()
            start = time.monotonic()
            with (
                board_samples(directory / "board.csv"),
                worker(
                    args.server, args.model, directory / "worker.log", config=sampling.config()
                ) as client,
            ):
                greeting = client.chat(
                    [{"role": "user", "content": "Reply with the digit 1."}], limit=4, timeout=240
                )
                props = client.request("props")
                put(
                    directory / "start.json",
                    "startup",
                    dict(
                        at=timestamp(),
                        seconds=time.monotonic() - start,
                        greeting=greeting,
                        template=props.get("chat_template"),
                        build=props.get("build_info"),
                        feedback_seconds=setup,
                    ),
                )
                calls = attempts = 0
                try:
                    for i, (job, path) in enumerate(pending, 1):
                        key = job["task"]
                        record = perform(
                            study, root, job, tasks[key], menus[key], client, tool, directory.name
                        )
                        put(path, "attempt", record)
                        calls += record["calls"]
                        attempts += 1
                        print(i, len(pending), key, job["arm"], "sealed", flush=True)
                finally:
                    put(
                        directory / "end.json",
                        "session",
                        dict(
                            at=timestamp(),
                            seconds=time.monotonic() - start,
                            server_peak_bytes=peak_rss(client.pid),
                            requests=calls,
                            attempts=attempts,
                        ),
                    )


def validate_call(reply, seed):
    """Check charge integrity before opening any grading data. Empty answers are eligible."""
    u = reply["usage"]
    prompt = u["prompt_tokens"]
    generated = u["completion_tokens"]
    cached = u["prompt_tokens_details"]["cached_tokens"]
    if (
        reply["seed"] != seed
        or type(reply["output"]) is not str
        or type(reply["reasoning_present"]) is not bool
        or any(
            type(n) is not int or n < 0
            for n in (prompt, generated, cached, reply["visible_tokens"])
        )
        or not prompt
        or cached != 0
        or u.get("total_tokens", prompt + generated) != prompt + generated
        or not math.isfinite(reply["seconds"])
        or reply["seconds"] < 0
    ):
        raise ValueError("sampling or usage record")


def sealed(study, root):
    """Return attempts in the frozen order only after all of them verify."""
    study.require_version()
    tasks, menus = study.inventory()
    m = get(root / "manifest.json", "manifest")
    if m["kind"] != "empirical" or m["plan"] != study.plan():
        raise ValueError("changed source or experiment")
    result = []
    for job in study.schedule(tasks, menus):
        token = job["id"]
        record = get(root / "attempts" / (token + ".json"), "attempt")
        if (
            record["kind"] != "empirical"
            or record["job"] != job
            or record["paid_calls"] != 0
            or get(root / "claims" / token, "started")["job"] != job
        ):
            raise ValueError("attempt identity")
        key = job["task"]
        d = study.dialogue(tasks[key], job["arm"], menus[key])
        events = []
        last = 0
        for i, seal in enumerate(record["events"]):
            e = get(root / "events" / token / (str(i) + ".json"), "interaction")
            if (
                digest("ledger/interaction", e) != seal
                or not last <= e["elapsed"] <= record["elapsed"]
            ):
                raise ValueError("interaction history")
            if e["request"]["type"] == "model":
                validate_call(e["result"], job["seed"] + d.turns)
            d.advance(e["request"], e["result"])
            events.append(e)
            last = e["elapsed"]
        final = d.next()
        if record["deadline"] and final["type"] != "final":
            final = dict(type="final", stage="deadline", edit=None, selected=None)
        prep = study.preparation(menus[key], job["arm"])
        if (
            record["final"] != final
            or final["type"] != "final"
            or (record["calls"], record["edits"], record["questions"])
            != (d.turns, d.edits, d.questions)
            or prep != record["prepare"]
            or (record["elapsed"] + prep > study.deadline) != record["deadline"]
        ):
            raise ValueError("inconsistent decision")
        result.append((record, events))
    return result


def main(study):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("plan")
    for action in ("run", "resume"):
        sub = actions.add_parser(action)
        sub.add_argument("server", type=Path)
        sub.add_argument("model", type=Path)
        sub.add_argument("trial", type=Path)
        sub.add_argument("--feedback", type=Path)
    args = parser.parse_args()
    if args.action == "plan":
        print(json.dumps(study.plan(), indent=2))
    else:
        capture(study, args)
