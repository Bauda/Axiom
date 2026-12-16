"""Crash-aware reservations for one named campaign. The default spending limit is zero."""

import json
import os
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from axiom.core import digest

from . import providers
from .providers import DATE, MODELS, Meter, ProviderError, Request

SCHEMA = """
CREATE TABLE account(identity TEXT PRIMARY KEY NOT NULL);
CREATE TABLE claims(id TEXT PRIMARY KEY NOT NULL, request TEXT NOT NULL, reserved INTEGER NOT NULL,
                    started TEXT NOT NULL);
CREATE TABLE receipts(id TEXT PRIMARY KEY NOT NULL REFERENCES claims(id), document TEXT NOT NULL,
                      seal TEXT NOT NULL, cost INTEGER NOT NULL);
"""


def stamp():
    return datetime.now(UTC).isoformat()


def sha(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("invalid digest")
    return value


class Blocked(Exception):
    """Report one fixed reason, without user content."""


@dataclass(frozen=True)
class Budget:
    plan: str
    model: str
    ceiling_nanousd: int = 0

    def __post_init__(self):
        sha(self.plan)
        if self.model not in MODELS:
            raise ValueError("model")
        if type(self.ceiling_nanousd) is not int or not 0 <= self.ceiling_nanousd <= 10**16:
            raise ValueError("ceiling")

    @property
    def identity(self):
        return digest(
            "hosted-budget-v1",
            [asdict(self), DATE, *(asdict(providers.card(self.model, n)) for n in (1, 900000))],
        )

    def permit(self, slot, req):
        """Bind explicit operator approval to one exact outgoing body and frozen plan."""
        if not isinstance(req, Request) or req.model != self.model:
            raise Blocked("provider mismatch")
        return digest("send-v1", [self.identity, sha(slot), req.identity])


def create(path, budget):
    """Explicit, exclusive initialization. Never silently recreate a missing ledger."""
    path = Path(path)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA synchronous=FULL")
        db.executescript(SCHEMA)
        db.execute("INSERT INTO account VALUES (?)", (budget.identity,))
        db.commit()


@contextmanager
def transaction(path, budget):
    uri = Path(path).absolute().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT identity FROM account").fetchall() != [(budget.identity,)]:
            raise Blocked("wrong ledger, plan or ceiling")
        yield db
        db.commit()


def status(db, budget):
    payments = spent = 0
    for slot, identity, upper, raw, seal, cost in db.execute(
        "SELECT claims.id,request,reserved,document,seal,cost "
        "FROM receipts LEFT JOIN claims USING(id)"
    ):
        verify_record((raw, seal, cost), slot, identity, budget.model, upper)
        payments += 1
        spent += cost
    pending, held = db.execute(
        "SELECT count(*),coalesce(sum(reserved),0) FROM claims LEFT JOIN receipts USING(id) WHERE receipts.id IS NULL"
    ).fetchone()
    left = budget.ceiling_nanousd - held - spent
    if left < 0 or min(held, spent) < 0:
        raise Blocked("inconsistent spending")
    return dict(
        settled=payments,
        pending=pending,
        held_nanousd=held,
        estimated_nanousd=spent,
        available_nanousd=left,
    )


def balance(path, budget):
    with transaction(path, budget) as db:
        return status(db, budget)


def checked_receipt(row, slot, request):
    return verify_record(row, slot, request.identity, request.model, request.reserve)


def verify_record(row, slot, identity, model, upper):
    raw, seal, cost = row
    body = json.loads(raw)
    if (
        digest("hosted-receipt-v1", body) != seal
        or body["slot"] != slot
        or body["request"] != identity
        or body["model"] != model
        or body["rates_as_of"] != DATE
        or body["estimated_nanousd"] != cost
        or Meter(**body["meter"]).cost(model) != cost
        or type(cost) is not int
        or type(upper) is not int
        or not 0 <= cost <= upper
    ):
        raise Blocked("inconsistent receipt")
    return body


def reserve(path, budget, slot, request):
    with transaction(path, budget) as db:
        prior = db.execute("SELECT request,reserved FROM claims WHERE id=?", (slot,)).fetchone()
        if prior:
            if prior != (request.identity, request.reserve):
                raise Blocked("existing claim has different input")
            row = db.execute(
                "SELECT document,seal,cost FROM receipts WHERE id=?", (slot,)
            ).fetchone()
            if not row:
                raise Blocked("ambiguous request, no retry")
            return checked_receipt(row, slot, request)
        summary = status(db, budget)
        if summary["pending"]:
            raise Blocked("pending request requires reconciliation")
        if request.reserve > summary["available_nanousd"]:
            raise Blocked("insufficient remaining ceiling")
        db.execute(
            "INSERT INTO claims VALUES (?,?,?,?)",
            (slot, request.identity, request.reserve, stamp()),
        )
    return None


def receipt(path, budget, slot, request):
    """Recover an existing receipt only. Never reserve or dispatch a new request."""
    with transaction(path, budget) as db:
        data = db.execute(
            "SELECT request,reserved,document,seal,cost FROM claims LEFT JOIN receipts USING(id) WHERE claims.id=?",
            (slot,),
        ).fetchone()
        if data is None or data[:2] != (request.identity, request.reserve) or data[2] is None:
            raise Blocked("missing or inconsistent paid receipt")
        return checked_receipt(data[2:], slot, request)


def dispatch(path, budget, slot, request, *, approval=None, hard_deadline=False):
    """Trusted owner process only. Neither a prompt nor an environment key authorizes spending."""
    if not budget.ceiling_nanousd or approval != budget.permit(slot, request):
        raise Blocked("explicit paid approval required")
    old = reserve(path, budget, slot, request)
    if old is not None:
        return old
    # The reservation is already durable. A timeout, malformed meter, lost response,
    # interruption or failed commit leaves it pending. No implicit retry can spend twice.
    start = time.monotonic()
    if hard_deadline:
        from .broker import bounded

        answer = bounded(request)
    else:
        answer = providers._post_once(request)
    elapsed = time.monotonic() - start
    if elapsed > request.timeout:
        answer.update(status="late", answer="")
    body = {
        **answer,
        "request": request.identity,
        "slot": slot,
        "completed": stamp(),
        "elapsed_ms": round(elapsed * 1000, 3),
    }
    seal = digest("hosted-receipt-v1", body)
    serialized = json.dumps(body, sort_keys=True, separators=(",", ":"))
    cost = body["estimated_nanousd"]
    if type(cost) is not int or not 0 <= cost <= request.reserve:
        raise ProviderError("invalid estimate")
    checked_receipt((serialized, seal, cost), slot, request)
    with transaction(path, budget) as db:
        if db.execute("SELECT request FROM claims WHERE id=?", (slot,)).fetchone() != (
            request.identity,
        ):
            raise Blocked("missing claim")
        db.execute("INSERT INTO receipts VALUES (?,?,?,?)", (slot, serialized, seal, cost))
    return body
