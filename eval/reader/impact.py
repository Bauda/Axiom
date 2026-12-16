"""Describe the actual behavioral difference between two public, bounded policies."""

from collections import defaultdict
from itertools import combinations, product

from axiom.flow import names
from axiom.flow_runtime import Rejected, indices, invariant, transition
from axiom.guard_edits import pretty


def domain(spec, fields):
    ranges = []
    for token, (name, ty) in zip(spec.split(), fields, strict=True):
        label, upper = token.split(":")
        if label != name or (ty == "bool") != (upper == "bool") or ty not in ("bool", "u32"):
            raise ValueError("inconsistent public bounds")
        if ty == "bool":
            ranges.append((False, True))
        elif 0 <= int(upper) <= 32:
            ranges.append(range(int(upper) + 1))
        else:
            raise ValueError("unsupported public bound")
    return product(*ranges)


def legal(flow, case):
    if (
        flow.lets
        or flow.text
        or len(flow.tables) != 1
        or flow.tables[0].rows != 1
        or len(flow.scope) > 6
    ):
        raise ValueError("expected bounded single-row policy")
    cells = []
    for state in domain(case["state"], flow.cells):
        try:
            invariant(flow, state, "old")
        except Rejected:
            continue
        cells.append(state)
    for event in domain(case["inputs"], flow.inputs):
        try:
            indices(flow, event)
        except Rejected:
            continue
        for state in cells:
            yield event, state, transition(flow, event, state)


def partitions(label, values, flag, full):
    """Bit i denotes legal case i. Conjoin only conditions true on all changed cases."""
    groups = defaultdict(int)
    for i, value in enumerate(values):
        groups[value] |= 1 << i
    below = 0
    for v, bits in sorted(groups.items()):
        if flag:
            yield bits, label if v else "not " + label
        else:
            yield bits, f"{label} == {v}"
            yield full ^ bits, f"{label} != {v}"
            if below:
                yield below, f"{label} < {v}"
                yield full ^ below, f"{label} >= {v}"
            below |= bits


def comparisons(a, b, pairs, full, complexity):
    lt = sum(1 << k for k, (x, y) in enumerate(pairs) if x < y)
    eq = sum(1 << k for k, (x, y) in enumerate(pairs) if x == y)
    for mask, op in (
        (lt, "<"),
        (eq, "=="),
        (lt | eq, "<="),
        (full ^ lt, ">="),
        (full ^ eq, "!="),
        (full ^ (lt | eq), ">"),
    ):
        yield mask, (complexity, f"{a} {op} {b}")


def conditions(fields, rows):
    full = (1 << len(rows)) - 1
    columns = list(zip(*rows, strict=True))
    for (name, ty), values in zip(fields, columns, strict=True):
        for bits, text in partitions(name, values, ty == "bool", full):
            yield bits, (0, text)
    numbers = [i for i, (_, ty) in enumerate(fields) if ty == "u32"]
    for i, j in combinations(numbers, 2):
        a, b = fields[i][0], fields[j][0]
        if "op" in (a, b):
            continue
        pairs = list(zip(columns[i], columns[j], strict=True))
        yield from comparisons(a, b, pairs, full, 1)
        for k in numbers:
            if k not in (i, j) and fields[k][0] != "op":
                triples = [(x + y, z) for (x, y), z in zip(pairs, columns[k], strict=True)]
                yield from comparisons(f"{a} + {b}", fields[k][0], triples, full, 3)
        for label, values in (
            (f"{a} + {b}", (x + y for x, y in pairs)),
            (f"{a} - {b}", (x - y for x, y in pairs)),
        ):
            for bits, text in partitions(label, values, False, full):
                yield bits, (2, text)


def conjunction(pool, region, positives):
    if positives == 0 or positives & ~region:
        raise ValueError("inconsistent change set")
    # Prefer the largest reduction, then a short predicate on a single field.
    choices = [
        (bits, kind, len(text) - 2 * (" == " in text), text)
        for bits, (kind, text) in pool
        if bits & positives == positives and bits & region != region
    ]
    selected = []
    current = region
    while current != positives and len(selected) < 4:
        best = min(
            (
                ((current & bits).bit_count(), kind, length, text, bits)
                for bits, kind, length, text in choices
                if current & bits != current
            ),
            default=None,
        )
        if best is None:
            return None
        *_, text, bits = best
        current &= bits
        selected.append((bits, text))
    if current != positives:
        return None
    # Prune redundant tests and verify equality, including every negative.
    for entry in selected.copy():
        test = region
        for bits, text in selected:
            if (bits, text) != entry:
                test &= bits
        if test == positives:
            selected.remove(entry)
    check = region
    for bits, _ in selected:
        check &= bits
    if check != positives:
        raise ValueError("inexact conjunction")
    return [text for _, text in selected]


class Universe:
    def __init__(self, flow, case):
        self.legal = list(legal(flow, case))
        self.rows = [a + b for a, b, _ in self.legal]
        self.keys = names(flow.scope)
        self.rules = [r.name for r in flow.rules]
        self.regions = defaultdict(int)
        for i, (_, _, (_, _, j)) in enumerate(self.legal):
            self.regions[j] |= 1 << i
        self.pool = list(conditions(flow.scope, self.rows))

    def explain(self, candidate):
        groups = defaultdict(int)
        for i, (event, cells, (updated, out, j)) in enumerate(self.legal):
            after, reply, k = transition(candidate, event, cells)
            if (after, reply) != (updated, out):
                if j == k:
                    raise ValueError("unexpected change inside a rule")
                groups[j, k] |= 1 << i
        count = sum(bits.bit_count() for bits in groups.values())
        details = []
        partial = 0
        for (j, k), bits in sorted(groups.items()):
            head = f"Of the cases previously handled by {self.rules[j]}, "
            result = f"now use {self.rules[k]}. Changes in {bits.bit_count()} cases."
            tests = conjunction(self.pool, self.regions[j], bits)
            if tests is None:
                partial += 1
                row = self.rows[(bits & -bits).bit_length() - 1]
                example = ", ".join(f"{n}={v}" for n, v in zip(self.keys, row, strict=True))
                details.append(head + "some " + result + " One example only (" + example + ").")
            else:
                which = "all" if not tests else "exactly those with " + " and ".join(tests)
                details.append(head + which + " " + result)
        lines = [
            f"Reply or next state changes in {count} of {len(self.rows)} legal cases.",
            *details,
        ]
        return dict(
            text="\n".join(lines),
            total=len(self.rows),
            changed=count,
            groups=len(groups),
            partial=partial,
        )


def program(flow, case):
    rows = [
        case["description"],
        f"Input maxima  {case['inputs']}",
        f"State maxima  {case['state']}",
        f"Invariant  {case['invariant']}",
        "First matching rule wins. Unassigned fields keep their values. "
        "Assignments are simultaneous. new_ denotes an updated field.",
        "Reply fields  " + ", ".join(names(flow.outputs)),
        "Original rules",
    ]
    for rule in flow.rules:
        writes = [
            f"{flow.cells[pos][0]} = {pretty(e, names(flow.scope))}" for pos, e in rule.writes
        ]
        outputs = ", ".join(pretty(e, names(flow.committed)) for e in rule.emits)
        rows.append(
            f"{rule.name} if {pretty(rule.guard, names(flow.scope))} -> "
            + ", ".join([*writes, f"reply ({outputs})"])
        )
    return "\n".join(rows)


def change(candidate, rule):
    new = next(r for r in candidate.rules if r.name == rule)
    return f"Replace only the condition of {rule} with {pretty(new.guard, names(candidate.scope))}."


SYSTEM = "You write concise change requests for software maintainers."
QUESTION = (
    "What requirement would have led to this change? Write just the original user's "
    "request in plain English. Describe what should happen and which existing "
    "rules still apply."
)


def prompt(original, proposed, impact=None):
    parts = [original, proposed]
    if impact is not None:
        parts.append(impact)
    parts.append(QUESTION)
    content = "\n\n".join(parts)
    if "<|" in content:
        raise ValueError("unexpected chat control")
    return (
        f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n{content}<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )
