"""Read typed public observations for guard search. Each history has its own zero state."""

import time
from dataclasses import replace

from .core import BOUNDS, Fault, digest
from .distinguish import probes
from .flow import array, number, obj
from .flow_runtime import Rejected, decode, encode, indices, sample_frame
from .flow_verify import verify_flow
from .guard_search import search
from .policy import opportunities
from .session import decode as read_json


def values(row, fields, at, text=False):
    n = len(fields) + int(text)
    array(row, n, n, at)
    for i, (_, ty) in enumerate(fields):
        value = row[i]
        if ty == "bool":
            if type(value) is not bool:
                raise Fault("input", at, expected=ty)
        else:
            number(value, 0, BOUNDS[ty][1], at)
    if text and not isinstance(row[-1], str):
        raise Fault("input", at, expected="one string at the end of the record")
    return tuple(row)


def read_examples(flow, data):
    document = read_json(data)
    obj(document, ("request", "histories"), at="examples")
    request = document["request"]
    if not isinstance(request, str) or not 1 <= len(request) <= 4096:
        raise Fault("input", "request", expected="1..4096 characters")
    histories = []
    steps = 0
    for i, rows in enumerate(array(document["histories"], 1, 16, "histories")):
        history = []
        for j, row in enumerate(array(rows, 1, 64, f"histories/{i}")):
            at = f"histories/{i}/{j}"
            steps += 1
            if steps > 64:
                raise Fault("limit", at, resource="events")
            array(row, 2, 2, at)
            event = values(row[0], flow.inputs, at + "/event", bool(flow.text))
            reply = values(row[1], flow.outputs, at + "/reply")
            try:
                frame = sample_frame(replace(flow, sample=event))
                decode(flow, frame)
            except (Rejected, UnicodeError) as e:
                raise Fault("input", at, expected="valid event frame") from e
            history.append((frame, encode(reply)))
        histories.append(history)
    return request, histories


def admitted(flow, histories):
    for i, history in enumerate(histories):
        for j, (frame, _) in enumerate(history):
            try:
                indices(flow, decode(flow, frame))
            except Rejected as e:
                raise Fault("input", f"histories/{i}/{j}", expected="admitted event") from e


def locate(flow, data, *, timeout_ms=10000):
    """Report necessary repair locations without enumerating edits."""
    _, examples = read_examples(flow, data)
    baseline = verify_flow(flow, timeout_ms)
    if baseline["status"] != "proved":
        raise Fault("unverified", "policy", detail=baseline)
    admitted(flow, examples)
    mismatches = []
    sites = opportunities(flow, examples, mismatches=mismatches)
    return {
        "status": "located" if sites else "unlocated" if mismatches else "matched",
        "source": flow.identity,
        "locations": [flow.rules[i].name for i in sites],
        "mismatches": mismatches,
        "solver_calls": baseline["solver_calls"],
        "scope": "possible locations for one guard, including earlier silent writes",
    }


def suggestions(
    flow, data, *, limit=6, timeout_ms=10000, screen=True, specialize=True, variant="current"
):
    start = time.perf_counter()
    request, examples = read_examples(flow, data)
    try:
        options, counts = search(
            flow,
            examples,
            request,
            limit=limit,
            timeout_ms=timeout_ms,
            screen=screen,
            specialize=specialize,
            variant=variant,
        )
        contrasts, info = probes(flow, examples, options, request)
    except Rejected as e:
        # Error replies are outside the search. Check locations only after
        # search has verified the source prerequisites.
        admitted(flow, examples)
        raise Fault("inconsistent", "policy") from e
    identity = digest(
        "policy-examples-v1",
        [
            flow.identity,
            request,
            [[[a.hex(), b.hex()] for a, b in history] for history in examples],
        ],
    )
    return {
        "status": "suggestions",
        "source": flow.identity,
        "examples": identity,
        "scope": "one guard only, ordinary verification required before use",
        "choices": [dict(index=i, **s.summary()) for i, s in enumerate(options, 1)],
        "contrasts": contrasts,
        "search": counts,
        "probes": info,
        "elapsed_ms": round(1000 * (time.perf_counter() - start), 3),
    }
