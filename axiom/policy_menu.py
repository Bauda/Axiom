"""Bind a human-readable choice to its exact edit context. Recheck all untrusted inputs."""

import hashlib
import json
from pathlib import Path

from . import VERSION
from .core import Fault, digest
from .flow import names
from .flow_cli import edit, proved
from .guard_edits import pretty
from .guard_search import fits
from .policy_examples import admitted, read_examples, suggestions
from .revision import write_new
from .session import MAX_LINE, unique

MAX_MENU = 1 << 20


def load(path, limit):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Fault("limit", "policy", resource="document")
    return data


def write(path, data):
    try:
        write_new(path, data)
    except FileExistsError as e:
        raise Fault("output_exists") from e


def stamp(flow, data, report):
    # Include the spelling and concrete sample since the menu displays source names.
    return digest(
        "policy-menu-v1",
        [VERSION, flow.source(), hashlib.sha256(data).hexdigest(), report],
    )


STRATEGIES = {"paths": "ground", "local": "current", "relative": "relations"}


def offer(flow, cases, output=None, *, strategy="paths"):
    if not isinstance(strategy, str) or strategy not in STRATEGIES:
        raise Fault("usage", "policy")
    data = load(cases, MAX_LINE)
    report = suggestions(flow, data, variant=STRATEGIES[strategy])
    report["strategy"] = strategy
    report["compiler"] = VERSION
    report["menu"] = stamp(flow, data, report)
    if output is not None:
        raw = (
            json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        if len(raw) > MAX_MENU:
            raise Fault("limit", "policy", resource="menu")
        write(output, raw)
    return report


def selection(flow, data, raw, index):
    try:
        report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        if not isinstance(report, dict):
            raise ValueError
        expected = report.pop("menu")
        if (
            expected != stamp(flow, data, report)
            or report["source"] != flow.identity
            or report["compiler"] != VERSION
            or report["status"] != "suggestions"
            or not isinstance(report.get("strategy"), str)
            or report["strategy"] not in STRATEGIES
            or index not in ("1", "2", "3", "4", "5", "6")
            or not isinstance(report["choices"], list)
            or len(report["choices"]) > 6
        ):
            raise ValueError
        choice = report["choices"][int(index) - 1]
        if (
            type(choice["index"]) is not int
            or choice["index"] != int(index)
            or not isinstance(choice["rule"], str)
            or not isinstance(choice["when"], str)
            or not choice["when"].startswith("@")
        ):
            raise ValueError
    except (ValueError, KeyError, TypeError, IndexError, RecursionError, OverflowError) as e:
        raise Fault("flow_menu", "menu") from e
    candidate = edit(flow, choice["rule"], "when", choice["when"])
    rule = next(r for r in candidate.rules if r.name == choice["rule"])
    if (
        candidate.identity != choice.get("id")
        or flow.identity == candidate.identity
        or choice.get("display") != pretty(rule.guard, names(flow.scope))
    ):
        raise Fault("flow_menu", "choice")
    return expected, report, choice, candidate


def pick(flow, cases, menu, index, output):
    data = load(cases, MAX_LINE)
    expected, report, choice, candidate = selection(flow, data, load(menu, MAX_MENU), index)
    before = proved(flow)
    after = proved(candidate)
    _, examples = read_examples(flow, data)
    admitted(flow, examples)
    if not fits(candidate, examples):
        raise Fault("flow_menu", "examples")
    # A well-typed guard can satisfy every example and still be unrelated to
    # what the owner reviewed. A checksum in an editable file is no authority.
    # Require identical choices, order and illustrations from fresh computation.
    # Timing and solver counters are telemetry, so they are excluded.
    fresh = suggestions(flow, data, variant=STRATEGIES[report["strategy"]])
    if any(
        report.get(k) != fresh[k] for k in ("choices", "contrasts", "examples", "scope", "probes")
    ):
        raise Fault("flow_menu", "replay")
    write(output, candidate.source().encode())
    return {
        "status": "saved",
        "before": flow.identity,
        "after": candidate.identity,
        "before_proof": before,
        "proof": after,
        "menu": expected,
        "index": int(index),
        "rule": choice["rule"],
        "slot": "when",
        "examples_checked": sum(map(len, examples)),
        "interface": flow.interface,
    }
