"""Show small, reachable changes to the given histories that separate candidate actions."""

from dataclasses import replace
from itertools import combinations

from .core import BOUNDS
from .flow import names
from .flow_runtime import Rejected, decode, sample_frame
from .guard_edits import tokens
from .policy import Trace

MAX_PROBES = 256


def alternatives(flow, frame, constants):
    """Short, single-field variations ending at this step. Do not invent text metadata."""
    yield {}, frame
    values = decode(flow, frame)[: len(flow.inputs)]
    suffix = (frame.rsplit(b"\t", 1)[1].decode(),) if flow.text else ()
    yield_lists = []
    for (field, ty), old in zip(flow.inputs, values, strict=True):
        if ty == "bool":
            ns = [not old]
        else:
            ns = [old - 1, old + 1, 0, 1, 2, *constants, *values, BOUNDS[ty][1]]
            ns = [v for v in ns if type(v) is int and 0 <= v <= BOUNDS[ty][1] and v != old]
        yield_lists.append((field, list(dict.fromkeys(ns))))
    # Round-robin fields to avoid consuming the probe budget on a single input.
    for j in range(max(len(row) for _, row in yield_lists)):
        for i, (field, row) in enumerate(yield_lists):
            if j < len(row):
                sample = (*values[:i], row[j], *values[i + 1 :], *suffix)
                yield {field: row[j]}, sample_frame(replace(flow, sample=sample))


def summarize(original, choices, fields):
    """Use only the output and resulting row fields that vary among choices."""
    # A single status field often determines a whole packet of writes. Display
    # a small projection retaining every distinction, preferring external fields.
    slots = []
    remaining = {
        (i, j) for i, j in combinations(range(len(choices)), 2) if choices[i] != choices[j]
    }
    while remaining:
        score = [
            sum(choices[i][k] != choices[j][k] for i, j in remaining) for k in range(len(fields))
        ]
        k = score.index(max(score))
        slots.append(k)
        remaining = {(i, j) for i, j in remaining if choices[i][k] == choices[j][k]}

    def project(values):
        return {fields[i]: values[i] for i in slots}

    grouped = {}
    for i, answer in enumerate(choices, 1):
        grouped.setdefault(answer, []).append(i)
    return {
        "original": project(original),
        "groups": [{"choices": group, "values": project(v)} for v, group in grouped.items()],
    }


def probes(flow, examples, choices, request="", limit=3):
    """Greedily separate as many remaining pairs as possible per illustration."""
    pairs = set(combinations(range(len(choices)), 2))
    if not pairs:
        return [], {"explored": 0, "unseparated_pairs": 0}
    fields = tuple("out_" + n for n in names(flow.outputs)) + tuple(
        "new_" + n for n in names(flow.cells)
    )
    constants = sorted({int(w) for w in tokens(request) if w.isdecimal()})[:16]
    best = {}
    explored = 0
    steps = sum(len(h) for h in examples)
    allowance = MAX_PROBES // steps
    spare = MAX_PROBES % steps
    for case, history in enumerate(examples, 1):
        active = [Trace(flow), *(Trace(s.flow) for s in choices)]
        for step, (frame, _) in enumerate(history, 1):
            bound = allowance + int(spare > 0)
            spare -= 1
            for j, (change, candidate) in enumerate(alternatives(flow, frame, constants)):
                if j >= bound:
                    break
                explored += 1
                try:
                    observations = [t.step(candidate, commit=False) for t in active]
                except Rejected as e:
                    # Admission and keys are unchanged. Any internal rejection is a bug.
                    if e.status in (14, 15):
                        continue
                    raise
                old, *answers = [o.outputs + o.after for o in observations]
                cut = frozenset((a, b) for a, b in pairs if answers[a] != answers[b])
                if not cut:
                    continue
                summary = summarize(old, answers, fields)
                item = {"history": case, "step": step, "change": change, **summary}
                score = (len(change), len(str(item)), case, step, j)
                if cut not in best or score < best[cut][0]:
                    best[cut] = score, item
            for t in active:
                t.step(frame)
    result = []
    while pairs and len(result) < limit and best:
        cut = min(best, key=lambda group: (-len(group & pairs), best[group][0]))
        if not pairs.intersection(cut):
            break
        result.append(best[cut][1])
        pairs.difference_update(cut)
    return result, {"explored": explored, "unseparated_pairs": len(pairs)}
