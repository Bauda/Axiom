"""Find guard edits consistent with supplied behavior. No candidate can alter an action."""

from dataclasses import dataclass, replace

from .core import TRUE, Expr, Fault
from .evaluate import evaluate
from .flow import Flow
from .flow_runtime import Rejected, decode, encode, indices, transition, zero


def change_guard(flow, i, guard):
    if not 0 <= i < len(flow.rules) - 1 or guard.ty != "bool":
        raise Fault("permission", "when")
    return replace(
        flow, rules=(*flow.rules[:i], replace(flow.rules[i], guard=guard), *flow.rules[i + 1 :])
    )


@dataclass(frozen=True)
class Decision:
    event: tuple
    keys: tuple
    before: tuple
    after: tuple
    outputs: tuple
    winner: int
    context: tuple

    def flip(self, flow, target):
        """One counterfactual at a reached guard, holding the entry state fixed."""
        if target > self.winner:
            return None
        forced = Expr("lit", "bool", value=False) if target == self.winner else TRUE
        try:
            new, out, _ = transition(change_guard(flow, target, forced), self.event, self.before)
        except (Fault, Rejected):
            return None
        return new, out


class Trace:
    """Sparse reference replay for short histories. Different histories start from zero."""

    def __init__(self, flow: Flow):
        self.flow = flow
        self.rows = [{} for _ in flow.tables]
        self.empty = [zero(table) for table in flow.tables]

    def step(self, frame, *, commit=True):
        flow = self.flow
        event = decode(flow, frame)
        keys = indices(flow, event)
        before = tuple(
            field
            for key, rows, empty in zip(keys, self.rows, self.empty, strict=True)
            for field in rows.get(key, empty)
        )
        after, outputs, winner = transition(flow, event, before)
        context = event + before
        for i, (_, term) in enumerate(flow.lets):
            context += (evaluate(term, context, f"let/{i}"),)
        offset = 0
        for key, rows, empty in zip(keys, self.rows, self.empty, strict=True):
            if commit:
                rows[key] = after[offset : offset + len(empty)]
            offset += len(empty)
        return Decision(event, keys, before, after, outputs, winner, context)


def consistent(flow, examples):
    try:
        for history in examples:
            trace = Trace(flow)
            for frame, expected in history:
                if encode(trace.step(frame).outputs) != expected:
                    return False
    except (Fault, Rejected):
        return False
    return True


def opportunities(flow, examples, *, mismatches=None):
    """Necessary condition for a one-guard edit to explain a failing observation.

    Consider the first step where the candidate changes a reply or any row. Until
    then it sees the same contexts as the old program. Here its new guard must
    flip a reached decision, which has to return the required reply. The step
    could be earlier than the first failing output, due to a silent state change.
    Intersect this condition over all histories with an observed failure.
    """
    alternatives = [[] for _ in flow.rules[:-1]]
    failures = 0
    for h, history in enumerate(examples, 1):
        trace = Trace(flow)
        possibilities = [[] for _ in alternatives]
        failed = False
        for j, (frame, expected) in enumerate(history, 1):
            step = trace.step(frame)
            if failed:
                continue
            for i, choices in enumerate(possibilities):
                flip = step.flip(flow, i)
                if flip is None or encode(flip[1]) != expected:
                    continue
                if flip != (step.after, step.outputs):
                    choices.append((step.context, i != step.winner))
            if encode(step.outputs) != expected:
                failed = True
                if mismatches is not None:
                    mismatches.append(
                        {
                            "history": h,
                            "step": j,
                            "rule": flow.rules[step.winner].name,
                            "actual": list(step.outputs),
                        }
                    )
        if failed:
            failures += 1
            for targets, choices in zip(alternatives, possibilities, strict=True):
                targets.append(choices)
    if not failures:
        return {}
    return {i: group for i, group in enumerate(alternatives) if all(group)}


def possible(guard, histories):
    """Test the necessary condition. A flip can only be a starting point for replay."""
    for choices in histories:
        for context, needed in choices:
            try:
                if evaluate(guard, context, "when") == needed:
                    break
            except Fault:
                # A different earlier write could make this context unreachable.
                continue
        else:
            return False
    return True
