"""Capture live interactive attempts. No grading imports in the inference process."""

import argparse
import json
import platform
import time
from pathlib import Path

from axiom.core import digest

from .. import sampling
from ..ledger import claim, get, put, writer
from ..local import sha, worker
from ..metrics import board_samples, peak_rss
from ..pilot import timestamp
from .dialogue import ASSISTED, DEADLINE, REQUEST_TIMEOUT, Dialogue
from .feedback import bridge
from .study import inventory, plan, require_version, schedule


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


def perform(root, job, task, menu, client, tool, session):
    """Claim the entire interaction before the first turn and log responses as they arrive."""
    if not claim(root / "claims" / job["id"], job):
        raise ValueError("claimed attempt")
    started = time.monotonic()
    prep = menu["seconds"] if job["arm"] in ASSISTED else 0
    dialogue = Dialogue(task, job["arm"], menu)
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
        remaining = DEADLINE - prep - (time.monotonic() - started)
        if remaining <= 0:
            final = dict(type="final", stage="deadline", edit=None, selected=None)
            break
        if action["type"] == "model":
            answer = model_action(
                client, action, job["seed"] + dialogue.turns, min(remaining, REQUEST_TIMEOUT)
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
        deadline=prep + elapsed > DEADLINE,
        final=final,
        calls=dialogue.turns,
        edits=dialogue.edits,
        questions=dialogue.questions,
        ended=timestamp(),
        server_peak_bytes=peak_rss(client.pid),
    )


def configuration(server, feedback):
    return dict(
        kind="empirical",
        plan=plan(),
        server=sha(server),
        platform=platform.platform(),
        python=platform.python_version(),
        feedback=feedback,
        libraries={p.name: sha(p) for p in sorted(server.resolve().parent.glob("*.dll"))},
    )


def capture(args):
    require_version()
    tasks, menus = inventory()
    jobs = schedule(tasks, menus)
    root = args.trial
    start = time.monotonic()
    with bridge(args.feedback) as tool:
        setup = time.monotonic() - start
        m = configuration(args.server, tool.hello)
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
                            root, job, tasks[key], menus[key], client, tool, directory.name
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


def sealed(root):
    """Return attempts in the frozen order only after all of them verify."""
    require_version()
    tasks, menus = inventory()
    m = get(root / "manifest.json", "manifest")
    if m["kind"] != "empirical" or m["plan"] != plan():
        raise ValueError("changed source or experiment")
    result = []
    for job in schedule(tasks, menus):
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
        d = Dialogue(tasks[key], job["arm"], menus[key])
        events = []
        last = 0
        for i, seal in enumerate(record["events"]):
            e = get(root / "events" / token / (str(i) + ".json"), "interaction")
            if (
                digest("ledger/interaction", e) != seal
                or not last <= e["elapsed"] <= record["elapsed"]
            ):
                raise ValueError("interaction history")
            if e["request"]["type"] == "model" and e["result"]["seed"] != job["seed"] + d.turns:
                raise ValueError("sampling seed")
            d.advance(e["request"], e["result"])
            events.append(e)
            last = e["elapsed"]
        final = d.next()
        if record["deadline"] and final["type"] != "final":
            final = dict(type="final", stage="deadline", edit=None, selected=None)
        prep = menus[key]["seconds"] if job["arm"] in ASSISTED else 0
        if (
            record["final"] != final
            or final["type"] != "final"
            or (record["calls"], record["edits"], record["questions"])
            != (d.turns, d.edits, d.questions)
            or prep != record["prepare"]
            or (record["elapsed"] + prep > DEADLINE) != record["deadline"]
        ):
            raise ValueError("inconsistent decision")
        result.append((record, events))
    return result


def main():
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
        print(json.dumps(plan(), indent=2))
    else:
        capture(args)


if __name__ == "__main__":
    main()
