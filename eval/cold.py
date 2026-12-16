"""Fresh conversations over a real installed Axiom process. No model access to the host."""

import argparse
import csv
import json
import random
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from axiom.core import Fault, digest
from axiom.session import MAX_REPLY, decode, encoded

from .installed import Installation, begin, reopen, seed
from .ledger import claim, get, put, writer
from .local import CONFIG, MODEL_SHA, sha, worker
from .metrics import board_samples, peak_rss
from .onboarding import LESSONS, READ_NAME, READ_SOURCE, Lesson
from .pilot import timestamp

ARMS = ("help", "lookup", "packet")
VERSION = "0.1.0.dev2"
OLD = "0.1.0.dev1"
SEED = 91039
CONFIGURATION = [*CONFIG, "--no-cache-prompt"]
SYSTEM = (
    "Operate the installed Axiom tool. Reply with exactly one JSON request object per turn. "
    "Never send Markdown or explanation. You have 12 turns. An owner opened a transaction "
    "and staged an incorrect draft. Inspect the target definition and verify the broken draft "
    "to see its error. Repair it to meet the request. Verify the repaired definition, then commit. "
    "A successful commit ends this session. Use only this local tool. "
)
BUDGET = 90
TURNS = 12
LIMIT = 192
STUDY = "cold-009"


@dataclass(frozen=True)
class Design:
    study: str = STUDY
    version: str = VERSION
    seed: int = SEED
    arms: tuple[str, ...] = ARMS
    lessons: tuple[Lesson, ...] = tuple(LESSONS)
    fresh: frozenset[str] = frozenset()

    def __post_init__(self):
        names = {t.name for t in self.lessons}
        if len(names) != len(self.lessons) or not self.fresh.issubset(names):
            raise ValueError("ambiguous inventory")

    def case(self, name):
        return next(t for t in self.lessons if t.name == name)


BASELINE = Design()


def jobs(design=BASELINE):
    tasks = list(design.lessons)
    random.Random(design.seed).shuffle(tasks)
    rows = []
    for i, lesson in enumerate(tasks):
        rotation = i % len(design.arms)
        for arm in design.arms[rotation:] + design.arms[:rotation]:
            rows.append(
                dict(
                    task=lesson.name,
                    arm=arm,
                    upgrade=lesson.upgrade,
                    id=digest("cold-cell", [design.study, lesson.public, arm, design.seed]),
                )
            )
    return rows


def plan(design=BASELINE):
    return dict(
        study=design.study,
        cells=len(jobs(design)),
        arms=list(design.arms),
        max_calls=len(jobs(design)) * TURNS,
        max_input_tokens=len(jobs(design)) * TURNS * (8192 - LIMIT),
        max_output_tokens=len(jobs(design)) * TURNS * LIMIT,
        seconds_per_cell=BUDGET,
        turns=TURNS,
        order=digest("cold-order", jobs(design)),
        paid_cap=0,
        assumptions="One conversation per task and arm. Fresh state, shared warm worker, no prompt cache. Native grading separate.",
    )


def identity(current, previous, server, design=BASELINE):
    doc = current.call("docs", "check")
    if doc["version"] != design.version or previous.call("version")["version"] != OLD:
        raise ValueError("unexpected installed version")
    if doc != json.loads(Path("docs/agent/coverage.json").read_bytes()):
        raise ValueError("wrong installed reference")
    return dict(
        plan=plan(design),
        jobs=jobs(design),
        config=CONFIGURATION,
        installed=doc,
        previous=OLD,
        server=sha(server),
        model=MODEL_SHA,
        sources={p.name: sha(p) for p in sorted(Path("eval").glob("*.py"))},
        libraries={p.name: sha(p) for p in sorted(server.parent.glob("*.dll"))},
    )


def tokens(client, text, special=False):
    return len(
        client.request("tokenize", dict(content=text, add_special=False, parse_special=special))[
            "tokens"
        ]
    )


def prompt_size(client, messages):
    data = client.request(
        "apply-template", dict(messages=messages, chat_template_kwargs={"enable_thinking": False})
    )
    return tokens(client, data["prompt"], True)


def installed_doc(ask, **args):
    """Retry a read once at the exact declared size. Never truncate the reference."""
    request = {"op": "docs", **args}
    reply = ask(request)
    if reply.get("code") == "context_overflow":
        size = reply.get("required_bytes")
        if type(size) is not int or not 4096 < size <= MAX_REPLY:
            raise ValueError("invalid bootstrap size")
        reply = ask({**request, "budget": size})
    if "code" in reply:
        raise ValueError("invalid bootstrap")
    return reply


def packet(ask, arm, upgrade):
    intro = [ask({"op": "hello"})]
    if arm != "help":
        intro.append(installed_doc(ask))
        if upgrade:
            intro.append(installed_doc(ask, action="changes", since=OLD))
    if arm == "packet":
        ids = ["session." + key for key in intro[0]["operations"]] + [
            "edit." + key for key in intro[0]["modes"]
        ]
        intro.extend(installed_doc(ask, action="get", query=key) for key in ids)
    if any("code" in item for item in intro):
        raise ValueError("invalid bootstrap")
    return encoded(intro)


def dialogue_start(lesson, arm, state, intro):
    availability = (
        'Additional lookups through {"op":"docs"} are available.'
        if arm != "help"
        else "Only minimal help is available. The docs operation is disabled."
    )
    migration = " Upgraded from " + OLD + " by the owner." if lesson.upgrade else ""
    return [
        {"role": "system", "content": SYSTEM + availability + "\nInstalled reference\n" + intro},
        {
            "role": "user",
            "content": lesson.binding
            + "\n"
            + lesson.request
            + migration
            + "\nOpen transaction\n"
            + encoded(state),
        },
    ]


def dispatch(ask, arm, reply):
    if reply.get("rejection"):
        return {}, dict(status="error", code=reply["rejection"])
    if reply["stop"] == "length":
        return {}, dict(status="error", code="truncated")
    try:
        req = decode(reply["output"].encode())
        if not isinstance(req, dict) or not isinstance(req.get("op"), str):
            raise Fault("request")
        if req.get("op") == "docs" and arm == "help":
            return req, dict(status="error", code="feature_disabled")
        # Reject non-finite numbers before forwarding a normalized single line.
        encoded(req)
    except (Fault, ValueError, TypeError, RecursionError):
        return {}, dict(status="error", code="request")
    return req, ask(req)


GOAL_ARMS = ("goal", "preview", "reminder", "review")
REMINDER = (
    "A proof only checks the written contract. Check the edit against every part of the request. "
    "If anything is wrong, use write to correct it before committing."
)


def guided_command(screen, arm, text):
    req = {"op": "guide", "ref": screen["ref"], "text": text}
    if arm in ("preview", "review") and screen["stage"] == "review" and text.strip() == "verify":
        req["preview"] = True
    return req


def review_transition(answer):
    return (
        answer.get("status") == "guiding"
        and answer.get("action") == "verify"
        and answer.get("stage") == "ready"
    )


def feedback(answer, arm, lesson, guided):
    result = answer["display"] if guided and "display" in answer else encoded(answer)
    if arm in GOAL_ARMS and answer.get("status") == "guiding":
        result += "\nRequested behavior\n" + lesson.request
        if arm in ("reminder", "review") and review_transition(answer):
            result += "\n" + REMINDER
    return result


def converse(client, ask, lesson, arm, state, clock, design=BASELINE):
    guided = arm in ("guide", "grammar", *GOAL_ARMS)
    if guided:
        ref = next(x["ref"] for x in state["bindings"] if x["name"] == lesson.binding)
        screen = ask({"op": "guide", "ref": ref})
        intro = screen["display"]
        if lesson.upgrade:
            migration = installed_doc(ask, action="changes", since=OLD)
            intro = encoded(migration) + "\n" + intro
        messages = [
            {
                "role": "system",
                "content": SYSTEM.replace("one JSON request object", "one listed command"),
            },
            {
                "role": "user",
                "content": lesson.binding
                + "\n"
                + lesson.request
                + (" Upgraded from " + OLD + " by the owner." if lesson.upgrade else "")
                + "\n"
                + intro,
            },
        ]
    else:
        intro = packet(ask, arm, lesson.upgrade)
        messages = dialogue_start(lesson, arm, state, intro)
    opening = messages.copy()
    initial = tokens(client, intro)
    events = []
    stop = "turn_limit"
    for turn in range(TURNS):
        size = prompt_size(client, messages)
        if size + LIMIT > 8192:
            stop = "context_limit"
            break
        seconds_left = BUDGET - (time.monotonic() - clock)
        if seconds_left < 0.1:
            stop = "deadline"
            break
        # A late response remains chargeable. Never send a late edit to the tool.
        grammar = screen["grammar"] if arm == "grammar" else None
        reply = client.chat(
            messages, seed=design.seed, limit=LIMIT, timeout=BUDGET + 15, grammar=grammar
        )
        usage = reply["usage"]
        if usage["prompt_tokens"] != size or usage["prompt_tokens_details"]["cached_tokens"] != 0:
            raise RuntimeError("prompt accounting mismatch")
        start = time.monotonic()
        if time.monotonic() - clock > BUDGET:
            req, answer = {}, dict(status="error", code="deadline")
        elif guided and not reply.get("rejection") and reply["stop"] != "length":
            req = guided_command(screen, arm, reply["output"])
            answer = ask(req)
            if answer.get("status") == "guiding":
                screen = answer
        else:
            req, answer = dispatch(ask, arm, reply)
        elapsed = time.monotonic() - start
        result = feedback(answer, arm, lesson, guided)
        events.append(
            dict(
                turn=turn + 1,
                prompt_id=digest("messages", messages),
                reply=reply,
                request=req,
                result=answer,
                tool_s=elapsed,
                grammar_bytes=len((grammar or "").encode()),
                tool_tokens=tokens(client, result),
            )
        )
        messages.extend(
            [{"role": "assistant", "content": reply["output"]}, {"role": "user", "content": result}]
        )
        if time.monotonic() - clock > BUDGET:
            stop = "deadline"
            break
        if guided and answer.get("status") == "aborted":
            stop = "aborted"
            break
        if answer.get("status") == "committed":
            stop = "committed"
            break
    return dict(
        opening=opening,
        initial_tokens=initial,
        events=events,
        stop=stop,
        seconds=time.monotonic() - clock,
    )


def capture(job, client, current, previous, design=BASELINE):
    lesson = design.case(job["task"])
    with tempfile.TemporaryDirectory() as work:
        clock = time.monotonic()
        db, head = seed(Path(work), lesson, current, previous, READ_NAME, READ_SOURCE)
        with current.session(db, edit=lesson.binding, read=READ_NAME) as do:
            state, failure = begin(do, lesson, head)
            setup_s = time.monotonic() - clock
            started = timestamp()
            conversation = converse(client, do, lesson, job["arm"], state, time.monotonic(), design)
        clock = time.monotonic()
        state_after = reopen(current, db, lesson, head, READ_NAME)
        return dict(
            job=job,
            kind="empirical",
            started=started,
            ended=timestamp(),
            setup_s=setup_s,
            reopen_s=time.monotonic() - clock,
            seed_failure=failure,
            initial=state,
            session=conversation,
            snapshot=state_after,
            peak_server_bytes=peak_rss(client.pid),
            paid_calls=0,
            cost=None,
            wall_kwh=None,
        )


def run(args, design=BASELINE):
    root = args.root
    current, previous = Installation(args.current), Installation(args.previous)
    m = identity(current, previous, args.server, design)
    if args.cmd == "run":
        root.mkdir(parents=True, exist_ok=False)
        put(root / "manifest.json", "cold-manifest", m)
    elif get(root / "manifest.json", "cold-manifest") != m:
        raise ValueError("different experiment")
    with writer(root):
        pending = []
        for job in m["jobs"]:
            path = root / "attempts" / (job["id"] + ".json")
            if path.exists():
                if get(path, "cold-cell")["job"] != job:
                    raise ValueError("foreign attempt")
            elif (root / "claims" / job["id"]).exists():
                raise RuntimeError("interrupted conversation, no retry")
            else:
                pending.append((job, path))
        if not pending:
            return
        work = root / ("session-" + str(time.time_ns()))
        work.mkdir()
        clock = time.monotonic()
        with (
            board_samples(work / "board.csv"),
            worker(args.server, args.model, work / "worker.log", config=CONFIGURATION) as client,
        ):
            client.chat(
                [{"role": "user", "content": "Reply with the digit 1."}], limit=4, timeout=240
            )
            props = client.request("props")
            put(
                work / "start.json",
                "cold-start",
                dict(
                    seconds=time.monotonic() - clock,
                    template=props["chat_template"],
                    build=props.get("build_info"),
                    start=timestamp(),
                ),
            )
            for i, (job, path) in enumerate(pending, 1):
                if not claim(root / "claims" / job["id"], job):
                    raise RuntimeError("duplicate attempt")
                try:
                    data = capture(job, client, current, previous, design)
                except (OSError, ValueError, RuntimeError, KeyError, TimeoutError) as error:
                    import traceback

                    trace = traceback.extract_tb(error.__traceback__)
                    data = dict(
                        job=job,
                        kind="infrastructure",
                        reason=type(error).__name__,
                        stage=[(Path(t.filename).name, t.lineno, t.name) for t in trace],
                    )
                put(path, "cold-cell", data)
                print(i, len(pending), job["task"], job["arm"], data["kind"], flush=True)
                if data["kind"] != "empirical":
                    raise RuntimeError("capture interrupted")
            put(
                work / "end.json",
                "cold-end",
                dict(seconds=time.monotonic() - clock, end=timestamp()),
            )


def indicators(data, design=BASELINE):
    lesson = design.case(data["job"]["task"])
    state = data["initial"]
    original = next(item["ref"] for item in state["bindings"] if item["name"] == lesson.binding)
    latest = original
    saw = identified = verified = changed = False
    errors = lookups = edits = guesses = prompt = generated = tools = stale = truncated = 0
    docs = data["session"]["initial_tokens"]
    requests_s = tools_s = 0.0
    events = data["session"]["events"]
    for e in events:
        q, r = e["request"], e["result"]
        op = q.get("op")
        target = q.get("ref") == latest and latest is not None
        if op == "guide" and "observation" in r:
            op = {"inspect": "context", "write": "patch"}.get(r["action"], r["action"])
            r = r["observation"]
        if op in ("docs", "hello"):
            lookups += 1
        if op in ("docs", "hello") or q.get("op") == "guide":
            docs += e["tool_tokens"]
        if op == "abort" and r.get("status") == "aborted":
            latest = None
            verified = changed = False
        if op == "begin" and r.get("status") == "editing":
            latest = next(item["ref"] for item in r["bindings"] if item["name"] == lesson.binding)
        if op in ("source", "context") and target and latest == original and not r.get("code"):
            saw = True
        if op == "verify" and target:
            if latest == original and r.get("code") == lesson.diagnostic:
                identified = True
            verified = changed and r.get("status") == "proved"
        if op == "patch":
            edits += 1
            if target and "ref" in r:
                latest = r["ref"]
                verified = False
                changed = r["changed"]
        if r.get("status") == "error":
            errors += 1
        guesses += int(
            r.get("code") in ("topic", "operation", "unbound", "unknown_binding", "edit_mode")
        )
        stale += int(r.get("code") == "stale_ref")
        truncated += int(e["reply"]["stop"] == "length")
        prompt += e["reply"]["usage"]["prompt_tokens"]
        generated += e["reply"]["usage"]["completion_tokens"]
        tools += e["tool_tokens"]
        requests_s += e["reply"]["seconds"]
        tools_s += e["tool_s"]
    snap = data["snapshot"]
    committed = snap["after"]["revision"] == snap["before"]["revision"] + 1
    return dict(
        inspected=saw,
        diagnosed=identified,
        verified=verified,
        committed=committed,
        turns=len(events),
        patches=edits,
        errors=errors,
        guesses=guesses,
        stale=stale,
        truncated=truncated,
        lookups=lookups,
        docs=docs,
        input=prompt,
        output=generated,
        tool_tokens=tools,
        model_s=round(requests_s, 4),
        tool_s=round(tools_s, 4),
        **({"grammar_bytes": sum(e["grammar_bytes"] for e in events)} if design.fresh else {}),
    )


def grade(data, design=BASELINE):
    if data.get("kind") != "empirical":
        raise ValueError("unscored fixture")
    from axiom.native import build
    from axiom.parse import parse

    from .change_judge import test

    lesson = design.case(data["job"]["task"])
    summary = indicators(data, design)
    outcome = data["session"]["stop"]
    source = data["snapshot"]["after"]["source"]
    d = parse(source)
    if d.interface != parse(lesson.source).interface or d.name != lesson.name:
        raise ValueError("interface changed")
    result = "unchanged"
    counts = 0
    if summary["committed"]:
        cases = lesson.domain()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "test"
            build(d, path)
            run = test(path, "native", cases, [lesson.oracle(*v) for v in cases])
            result = run["outcome"]
            counts = run["cases"]
    if outcome == "committed":
        if not summary["committed"]:
            raise ValueError("missing commit")
        outcome = result
        if result == "pass":
            for k in ("inspected", "diagnosed", "verified"):
                if not summary[k]:
                    outcome = "missing_" + k
                    break
    return dict(
        kind="empirical",
        study=design.study,
        **data["job"],
        outcome=outcome,
        native=result,
        inputs=counts,
        first=outcome == "pass" and summary["patches"] == 1,
        **summary,
        seconds=round(data["session"]["seconds"], 4),
        setup_s=round(data["setup_s"], 4),
        reopen_s=round(data["reopen_s"], 4),
    )


def observations(root, design=BASELINE):
    m = get(root / "manifest.json", "cold-manifest")
    if m["jobs"] != jobs(design) or m["sources"] != {
        p.name: sha(p) for p in sorted(Path("eval").glob("*.py"))
    }:
        raise ValueError("source changed")
    result = []
    for job in m["jobs"]:
        cell = get(root / "attempts" / (job["id"] + ".json"), "cold-cell")
        if (
            cell.get("kind") != "empirical"
            or cell["job"] != job
            or get(root / "claims" / job["id"], "started")["job"] != job
        ):
            raise ValueError("invalid cell")
        result.append(cell)
    return result


def score(args, design=BASELINE):
    with writer(args.root):
        for cell in observations(args.root, design):
            path = args.root / "grades" / (cell["job"]["id"] + ".json")
            if path.exists():
                if get(path, "cold-grade")["cell"] != digest("cell", cell):
                    raise ValueError("grade mismatch")
                continue
            clock = time.monotonic()
            result = grade(cell, design)
            result["grade_s"] = round(time.monotonic() - clock, 4)
            put(path, "cold-grade", dict(cell=digest("cell", cell), result=result))


def report(args, design=BASELINE):
    rows = []
    for cell in observations(args.root, design):
        g = get(args.root / "grades" / (cell["job"]["id"] + ".json"), "cold-grade")
        if g["cell"] != digest("cell", cell):
            raise ValueError("wrong grade")
        rows.append(g["result"])
    with args.out.open("x", encoding="ascii", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def compare(path, design=BASELINE):
    with path.open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    expected = {j["id"]: j for j in jobs(design)}
    for r in rows:
        job = expected.pop(r["id"], None)
        if (
            not job
            or r["study"] != design.study
            or r["kind"] != "empirical"
            or any(str(v) != r[k] for k, v in job.items())
        ):
            raise ValueError("ineligible row")
        if r["outcome"] == "pass" and (
            r["native"] != "pass"
            or int(r["inputs"]) != len(design.case(r["task"]).domain())
            or any(r[k] != "True" for k in ("inspected", "diagnosed", "verified", "committed"))
            or float(r["seconds"]) > BUDGET
        ):
            raise ValueError("invalid acceptance")
    if expected:
        raise ValueError("incomplete")
    if not design.fresh:
        return aggregate(rows, design)
    if len(design.fresh) == len(design.lessons):
        return {"fresh": aggregate(rows, design)}
    return {
        "fresh": aggregate([r for r in rows if r["task"] in design.fresh], design),
        "repeat": aggregate([r for r in rows if r["task"] not in design.fresh], design),
    }


def aggregate(rows, design):
    import statistics
    from collections import Counter

    result = {}
    for arm in design.arms:
        group = [r for r in rows if r["arm"] == arm]
        passed = sum(r["outcome"] == "pass" for r in group)
        times = [float(r["seconds"]) for r in group]
        total = sum(int(r["input"]) + int(r["output"]) for r in group)
        result[arm] = dict(
            passed=passed,
            outcomes=dict(Counter(r["outcome"] for r in group)),
            upgrades=sum(r["outcome"] == "pass" and r["upgrade"] == "True" for r in group),
            native=sum(r["native"] == "pass" for r in group),
            **{
                k: sum(r[k] == "True" for r in group)
                for k in ("inspected", "diagnosed", "verified", "committed", "first")
            },
            **{
                k: sum(int(r[k]) for r in group)
                for k in (
                    "turns",
                    "patches",
                    "errors",
                    "guesses",
                    "stale",
                    "truncated",
                    "lookups",
                    "docs",
                    "input",
                    "output",
                    "tool_tokens",
                )
            },
            **(
                {"grammar_bytes": sum(int(r["grammar_bytes"]) for r in group)}
                if design.fresh
                else {}
            ),
            seconds=round(sum(times), 4),
            median_s=statistics.median(times),
            max_s=max(times),
            seconds_per_pass=sum(times) / passed if passed else None,
            tokens_per_pass=total / passed if passed else None,
        )
    return result


def main(design=BASELINE):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="cmd", required=True)
    subs.add_parser("plan")
    subs.add_parser("admit")
    for mode in ("run", "resume"):
        run_cmd = subs.add_parser(mode)
        for k in ("server", "model", "current", "previous", "root"):
            run_cmd.add_argument(k, type=Path)
    subs.add_parser("score").add_argument("root", type=Path)
    export = subs.add_parser("report")
    export.add_argument("root", type=Path)
    export.add_argument("out", type=Path)
    subs.add_parser("compare").add_argument("out", type=Path)
    args = parser.parse_args()
    if args.cmd == "plan":
        print(encoded(plan(design)))
    elif args.cmd == "admit":
        print(encoded([t.admission() for t in design.lessons]))
    elif args.cmd in ("run", "resume"):
        run(args, design)
    elif args.cmd == "score":
        score(args, design)
    else:
        if args.cmd == "report":
            report(args, design)
        print(json.dumps(compare(args.out, design), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
