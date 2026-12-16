"""Choose edits without consulting transition tables or expected next states."""

import re
import subprocess
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from axiom.core import Fault
from axiom.flow import names, parse_flow
from axiom.flow_cli import edit
from axiom.flow_runtime import Rejected, invariant, zero
from axiom.guard_edits import pretty
from bench.repair_study import suggest
from eval.change_judge import clean
from eval.policies.engine import compile_policy, line
from eval.policies.grading import INFRA, condition
from eval.policies.meter import meter
from eval.policies.render import rust_expr
from eval.sandbox import Unavailable, execute

from . import policy
from .build import compile_marv
from .interface import ARMS, AXIOM, Edit


def direct(flow, arm, answer):
    if arm not in ARMS:
        raise ValueError("foreign arm")
    if answer["stage"] != "generated":
        return None, answer["reason"]
    reply = answer["reply"]
    if reply.get("stop") == "length":
        return None, "truncated"
    if "rejection" in reply:
        return None, reply["rejection"]
    body = clean(reply["output"])
    if not body:
        return None, "empty"
    m = re.fullmatch(r"([a-z][a-z0-9_]*)[ \t]*:[ \t]*(.+)", body)
    if not m or m[1] not in {r.name for r in flow.rules[:-1]}:
        return None, "format"
    proposed = Edit(m[1], m[2].strip())
    if not allowed(flow, arm, proposed):
        return None, "format"
    return proposed, "submitted"


def allowed(flow, arm, proposed):
    term = proposed.expression
    if (
        arm not in ARMS
        or not term
        or len(term.encode()) > 2048
        or "\n" in term
        or "\r" in term
        or proposed.label not in {r.name for r in flow.rules[:-1]}
    ):
        return False
    if arm == "marv":
        return policy.slot(term, names(flow.scope))
    if arm in AXIOM:
        return term.startswith("@") == (arm == "prefix")
    pair = condition(flow, proposed.label + ": " + term, arm)
    return pair == (proposed.label, term)


def attested(flow, arm, proposed):
    """Repeat the expression boundary check before any compiler invocation."""
    if not allowed(flow, arm, proposed):
        raise ValueError("invalid conditional slot")
    if arm in AXIOM:
        return edit(flow, proposed.label, "when", proposed.expression), "axiom", None
    return flow, arm, (proposed.label, proposed.expression)


def render(flow, arm, label, guard):
    formats = {
        "python": pretty,
        "rust": rust_expr,
        "marv": policy.expression,
        "infix": pretty,
        "prefix": lambda g, labels: "@" + g.text(labels),
    }
    try:
        expr = formats[arm](guard, names(flow.scope))
    except ValueError:
        return None
    proposal = Edit(label, expr)
    if not allowed(flow, arm, proposal):
        return None
    if arm in AXIOM:
        changed, _, _ = attested(flow, arm, proposal)
        if next(r.guard for r in changed.rules if r.name == label) != guard:
            raise ValueError("lossy transcription")
    return proposal


def first(task, flow, arm):
    result = suggest(task.public, "relations")
    choices = result.pop("choices")
    info = dict(
        options=len(choices),
        queries=result["queries"],
        solver_ms=result["solver_ms"],
        first_id=None,
    )
    if not choices:
        return None, info
    c = choices[0]
    changed = edit(flow, c["rule"], "when", c["when"])
    if changed.identity != c["id"]:
        raise ValueError("different proposal")
    info["first_id"] = changed.identity
    guard = next(r.guard for r in changed.rules if r.name == c["rule"])
    return render(flow, arm, c["rule"], guard), info


def observe(flow, stdout, required):
    """The public example gives only replies. Take state from the candidate itself."""
    words = stdout.split()
    if (
        len(stdout.splitlines()) != 1
        or len(words) != 2 + len(flow.cells)
        or any(not re.fullmatch(rb"[0-9]{1,10}", w) for w in words)
    ):
        return None
    a, b, *state = map(int, words)
    if (a, b) != tuple(required):
        return None
    values = []
    for x, (_, ty) in zip(state, flow.cells, strict=True):
        if x > 0xFFFFFFFF or (ty == "bool" and x not in (0, 1)):
            return None
        values.append(bool(x) if ty == "bool" else x)
    cells = tuple(values)
    try:
        invariant(flow, cells, "old")
    except Rejected:
        return None
    return cells


def screen(task, base, arm, proposal):
    flow, lang, override = attested(base, arm, proposal)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        if lang == "marv":
            source = policy.program(flow, override)
            if compile_marv(source, path, len(flow.scope), len(flow.cells) + 2):
                return "compile_error"
        elif not compile_policy(path, flow, lang, override):
            return "compile_error"
        for history in task.public["examples"]["histories"]:
            state = zero(flow.tables[0])
            for event, required in history:
                result = execute(
                    path, "python" if lang == "python" else "native", line((*event, *state)), wall=4
                )
                if result.status != "ok":
                    return "run_failure"
                state = observe(flow, result.stdout, required)
                if state is None:
                    return "example"
    return "kept"


def fault(exc):
    if exc.code in INFRA or exc.info.get("detail", {}).get("code") in INFRA:
        raise Unavailable(exc.code) from exc
    return exc.code


def decide(task, answer):
    start = time.monotonic_ns()
    arm = answer["job"]["arm"]
    if task.name != answer["job"]["task"]:
        raise ValueError("mismatched task")
    flow = parse_flow(task.public["program"])
    original, status = direct(flow, arm, answer)
    direct_ns = time.monotonic_ns() - start
    reason = status
    if original is not None:
        with meter() as checks:
            try:
                reason = screen(task, flow, arm, original)
            except Fault as exc:
                reason = fault(exc)
            except subprocess.TimeoutExpired:
                reason = "build_timeout"
    else:
        checks = dict(queries=0, solver_ms=0)
    tested_ns = time.monotonic_ns() - start - direct_ns
    chosen = original
    search = dict(options=0, queries=0, solver_ms=0, first_id=None)
    if reason != "kept" and answer["stage"] == "generated":
        chosen, search = first(task, flow, arm)
    return dict(
        direct=asdict(original) if original else None,
        status=status,
        decision=asdict(chosen) if chosen else None,
        trigger=reason,
        checks=checks,
        search=search,
        direct_ns=direct_ns,
        tested_ns=tested_ns,
        total_ns=time.monotonic_ns() - start,
    )
