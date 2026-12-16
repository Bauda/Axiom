"""One conversation, replayed against the same prompts, receipts and public feedback."""

import math
import time

from axiom.core import digest

from ..ledger import claim, get, put
from ..pilot import timestamp
from ..upgrade.dialogue import DEADLINE, REQUEST_TIMEOUT, Dialogue, cost
from . import account
from .account import Blocked
from .schedule import outgoing

KIND = "hosted-development"
PAYMENTS = "account.sqlite"
ALLOWED = ("late", "refusal", "invalid", "empty", "incomplete", "completed")


def attempt_file(root, job):
    return root / "attempts" / (job["id"] + ".json")


def claim_file(root, job):
    return root / "claims" / job["id"]


def event(root, job, i):
    return root / "events" / job["id"] / (str(i) + ".json")


def terminal(reason):
    return dict(type="final", stage=reason, edit=None, selected=None)


def action(dialogue, prep, elapsed):
    op = dialogue.next()
    left = DEADLINE - prep - elapsed
    if op["type"] == "final":
        return op
    if left <= 0 or (op["type"] == "model" and left < 1):
        return terminal("deadline")
    return op


def issue(plan, job, turn, op, prep, elapsed):
    seconds = min(REQUEST_TIMEOUT, math.floor(DEADLINE - prep - elapsed))
    req = outgoing(op, plan.model, seconds)
    slot = digest("hosted-turn", [plan.budget.identity, job["id"], turn])
    return slot, req


def proof(receipt):
    return digest("hosted-receipt-v1", receipt)


def take(dialogue, op, reply):
    if op["type"] == "check":
        dialogue.advance(op, reply)
        return None
    status = reply["status"]
    if status not in ALLOWED or (status == "completed") != bool(reply["answer"].strip()):
        raise Blocked("invalid provider completion")
    if status != "completed":
        return terminal("provider_" + status)
    dialogue.advance(op, dict(output=reply["answer"]))
    return None


def perform(root, plan, job, task, menu, tool, approval=None):
    """Call only from an authorized campaign with an exclusive writer lock."""
    plan.authorize(approval)
    if (
        job not in plan.jobs
        or job["task_id"] != digest("upgrade-public", task)
        or job["start"] != digest("upgrade-start", Dialogue(task, job["arm"], menu).next())
    ):
        raise Blocked("unapproved task")
    if not claim(claim_file(root, job), job):
        raise Blocked("claimed conversation, no retry")
    start = time.monotonic()
    began = timestamp()
    prep = cost(menu, job["arm"])
    d = Dialogue(task, job["arm"], menu)
    seals = []
    final = None
    count = 0
    while final is None:
        before = time.monotonic() - start
        op = action(d, prep, before)
        if op["type"] == "final":
            final = op
            break
        if op["type"] == "model":
            slot, req = issue(plan, job, count, op, prep, before)
            reply = account.dispatch(
                root / PAYMENTS,
                plan.budget,
                slot,
                req,
                approval=plan.budget.permit(slot, req),
                hard_deadline=True,
            )
            count += 1
            payload = dict(slot=slot, receipt=proof(reply))
        else:
            reply = tool(task, op["lang"], op["text"])
            payload = reply
        log = dict(action=op, before=before, after=time.monotonic() - start, result=payload)
        seals.append(put(event(root, job, len(seals)), "public-turn", log))
        final = take(d, op, reply)
    elapsed = time.monotonic() - start
    record = dict(
        kind=KIND,
        job=job,
        approved=plan.budget.identity,
        started=began,
        ended=timestamp(),
        events=seals,
        calls=count,
        prepare=prep,
        elapsed=elapsed,
        final=final,
        deadline=elapsed + prep > DEADLINE or final["stage"] == "deadline",
    )
    put(attempt_file(root, job), "hosted-attempt", record)
    return record


def replay(root, plan, job, task, menu):
    """No model or public checks. Read only the original receipts and submitted edits."""
    record = get(attempt_file(root, job), "hosted-attempt")
    prep = cost(menu, job["arm"])
    if (
        record["job"] != job
        or record["kind"] != KIND
        or record["approved"] != plan.budget.identity
        or get(claim_file(root, job), "started")["job"] != job
        or not math.isfinite(record["elapsed"])
        or record["elapsed"] < 0
        or record["prepare"] != prep
    ):
        raise Blocked("foreign attempt")
    d = Dialogue(task, job["arm"], menu)
    end = None
    cursor = 0
    paid = []
    checks = []
    for i, seal in enumerate(record["events"]):
        log = get(event(root, job, i), "public-turn")
        if (
            digest("ledger/public-turn", log) != seal
            or end is not None
            or not cursor <= log["before"] <= log["after"] <= record["elapsed"]
        ):
            raise Blocked("invalid interaction")
        cursor = log["after"]
        op = action(d, prep, log["before"])
        if op != log["action"] or op["type"] == "final":
            raise Blocked("unexpected action")
        if op["type"] == "model":
            slot, req = issue(plan, job, len(paid), op, prep, log["before"])
            reply = account.receipt(root / PAYMENTS, plan.budget, slot, req)
            if log["result"] != dict(slot=slot, receipt=proof(reply)):
                raise Blocked("changed receipt")
            paid.append(reply)
            seconds = reply["elapsed_ms"] / 1000
        else:
            reply = log["result"]
            checks.append(reply)
            seconds = reply["wall"]
        if not 0 <= seconds <= log["after"] - log["before"] + 0.001:
            raise Blocked("invalid timing")
        end = take(d, op, reply)
    final = end if end else action(d, prep, record["elapsed"])
    if (
        final["type"] != "final"
        or final != record["final"]
        or len(paid) != record["calls"]
        or record["deadline"]
        != (record["elapsed"] + prep > DEADLINE or final["stage"] == "deadline")
    ):
        raise Blocked("inconsistent conversation")
    return record, paid, checks
