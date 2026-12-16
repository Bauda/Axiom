"""Run public operations only, then seal all jobs before the independent grade."""

import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from axiom.core import digest

from ..ledger import get, put, writer
from ..rewire.feedback import Client
from ..upgrade.feedback import contract
from ..upgrade.public import PUBLIC
from ..upgrade.study import inventory, require_version
from . import account
from .account import Blocked
from .conversation import KIND, PAYMENTS, attempt_file, claim_file, perform, replay
from .schedule import plan as make_plan


def private(path):
    if path.resolve().is_relative_to(Path.cwd().resolve()):
        raise Blocked("use a new private sibling of the checkout")
    return path


@contextmanager
def bridge():
    """Give the trusted checker only the fixed Linux toolchain environment."""
    if sys.platform != "linux":
        raise Blocked("use the Linux judge environment")
    names = ("PATH", "BWRAP", "RUSTUP_HOME", "CARGO_HOME", "PYTHONPATH", "LANG", "LC_ALL")
    env = {k: os.environ[k] for k in names if k in os.environ}
    with subprocess.Popen(
        [sys.executable, "-u", "-m", "eval.upgrade.feedback"],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:
        try:
            yield Client(proc, PUBLIC, contract)
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def manifest(plan, hello):
    return dict(
        kind=KIND,
        spec=plan.spec,
        ceiling=plan.budget.ceiling_nanousd,
        campaign=plan.budget.identity,
        feedback=hello,
    )


def restore(root):
    private(root)
    m = get(root / "manifest.json", "hosted-manifest")
    p = make_plan(m["spec"]["model"], m["spec"]["matrix"], m["ceiling"])
    if manifest(p, m["feedback"]) != m or m["feedback"]["handshake"] != contract():
        raise Blocked("different campaign or revision")
    return p, m


def prefix(root, plan, tasks, menus):
    """Only a complete, unbroken prefix can be resumed. Never reissue a claimed cell."""
    done = []
    for job in plan.jobs:
        if attempt_file(root, job).exists():
            if len(done) >= len(plan.jobs) or job != plan.jobs[len(done)]:
                raise Blocked("out of order or incomplete campaign")
            key = job["task"]
            done.append(replay(root, plan, job, tasks[key], menus[key]))
        elif claim_file(root, job).exists():
            raise Blocked("interrupted conversation requires reconciliation, no retry")
    balance = account.balance(root / PAYMENTS, plan.budget)
    receipts = [r for _, paid, _ in done for r in paid]
    if (
        balance["pending"]
        or balance["settled"] != len(receipts)
        or balance["estimated_nanousd"] != sum(r["estimated_nanousd"] for r in receipts)
    ):
        raise Blocked("unmatched or unresolved payment")
    return done, balance


def capture(root, plan, token, *, resume):
    # Before looking at any environment or creating files, require exact opt-in.
    plan.authorize(token)
    require_version()
    private(root)
    tasks, menus = inventory()
    with bridge() as tool:
        info = manifest(plan, tool.hello)
        if not resume:
            root.mkdir(mode=0o700, parents=False, exist_ok=False)
            account.create(root / PAYMENTS, plan.budget)
            put(root / "manifest.json", "hosted-manifest", info)
        if get(root / "manifest.json", "hosted-manifest") != info:
            raise Blocked("changed public checker, model, price, revision or ceiling")
        with writer(root):
            done, balance = prefix(root, plan, tasks, menus)
            for i, job in enumerate(plan.jobs[len(done) :], len(done) + 1):
                if balance["available_nanousd"] < plan.spec["reserve_per_call"]:
                    raise Blocked("insufficient remaining ceiling before conversation")
                key = job["task"]
                perform(root, plan, job, tasks[key], menus[key], tool, token)
                balance = account.balance(root / PAYMENTS, plan.budget)
                print(i, len(plan.jobs), "sealed", flush=True)
            return balance


def sealed(root, plan):
    tasks, menus = inventory()
    done, balance = prefix(root, plan, tasks, menus)
    if len(done) != len(plan.jobs):
        raise Blocked("incomplete campaign")
    return done, balance


def grade_path(root, record):
    return root / "grades" / (record["job"]["id"] + ".json")


def read_grade(root, record):
    verdict = get(grade_path(root, record), "hosted-verdict")
    if verdict["attempt"] != digest("hosted-submission", record):
        raise Blocked("foreign grade")
    return verdict["result"]


def score(root):
    """Offline process. Do not supply provider credentials to this command."""
    plan, m = restore(root)
    require_version()
    with writer(root):
        done, balance = sealed(root, plan)
        from ..trial import grade_environment
        from ..upgrade.grade import grade, tables

        if grade_environment() != m["feedback"]["environment"]:
            raise Blocked("different judge environment")
        tasks, _ = inventory()
        data = tables(tasks)
        for record, _, _ in done:
            path = grade_path(root, record)
            if not path.exists():
                k = record["job"]["task"]
                start = time.monotonic()
                result = grade(tasks[k], record, data[k])
                put(
                    path,
                    "hosted-verdict",
                    dict(
                        attempt=digest("hosted-submission", record),
                        result=result,
                        wall=time.monotonic() - start,
                    ),
                )
            read_grade(root, record)
        return dict(graded=len(done), balance=balance)
