"""Known finite semantics for the 042 equivalence experiment."""

import re
from dataclasses import dataclass

from axiom.modules import resolve


@dataclass(frozen=True)
class Calculation:
    label: str
    left: str
    right: str
    value: object


CASES = (
    Calculation("charge", "add mul x 7 3", "add 3 mul 7 x", lambda x: 7 * x + 3),
    Calculation("tier", "if ge x 8 3 if ge x 4 2 1", "add div x 4 1", lambda x: (x // 4) + 1),
    Calculation("weekday", "lt mod x 7 5", "and ne x 5 ne x 6", lambda x: x % 7 < 5),
    Calculation(
        "distance", "sub max x 6 min x 6", "if lt x 6 sub 6 x sub x 6", lambda x: abs(x - 6)
    ),
    Calculation("quota", "min x 9", "if le x 9 x 9", lambda x: min(9, x)),
    Calculation("remaining", "sub 11 x", "div sub 22 mul x 2 2", lambda x: 11 - x),
    Calculation("odd", "eq mod x 2 1", "eq band x 1 1", lambda x: x % 2 == 1),
    Calculation("index", "band x 3", "mod x 4", lambda x: x % 4),
    Calculation(
        "pages", "div add x 3 4", "if eq x 0 0 add 1 div sub x 1 4", lambda x: (x + 3) // 4
    ),
    Calculation("next", "mod add x 2 12", "if ge x 10 sub x 10 add x 2", lambda x: (x + 2) % 12),
    Calculation("area", "mul x x", "div mul mul x 2 x 2", lambda x: x * x),
    Calculation("edge", "or eq x 0 eq x 11", "not and gt x 0 lt x 11", lambda x: x in (0, 11)),
)
MODES = ("same", "changed", "masked")
DEPTHS = (0, 4, 11)


def variant(case):
    return (7 * CASES.index(case) + 5) % 12


def altered(value):
    return not value if type(value) is bool else int(value == 0)


def lit(x):
    return str(x).lower()


def graph(case, mode, depth, right):
    if mode not in MODES or depth not in DEPTHS:
        raise ValueError("variant")
    special = variant(case)
    x = "index" if right else "x"
    prefix = "current" if right else "earlier"
    ty = "bool" if type(case.value(0)) is bool else "u8"

    def header(name):
        return f"def {name} {x}:u8 -> {ty} effects pure pre le {x} 11 post true"

    expr = case.right if right else case.left
    if right and mode != "same":
        expr = f"if eq x {special} {lit(altered(case.value(special)))} {expr}"
    term = re.sub(r"\bx\b", x, expr)
    target = prefix + "." + case.label
    bindings = {target: header(case.label) + " body " + term}
    if mode == "masked":
        bindings["client.stable"] = dict(
            signature=header("stable"),
            let=[["value", target, x]],
            body=f"if eq {x} {special} {lit(case.value(special))} value",
        )
        target = "client.stable"
    for j in range(depth):
        name = f"layer{j}"
        bindings[prefix + "." + name] = dict(
            signature=header(name),
            let=[
                ["a", target, f"mod add {x} 12 12"],
                ["b", target, f"mod add {x} 1 12"],
            ],
            body=f"if eq {x} {special} a b",
        )
        target = prefix + "." + name
    return resolve(dict(format=1, entry=target, bindings=bindings))


def oracle(case, mode, depth, right):
    special = variant(case)
    rows = []
    for i in range(12):
        # The selected branch advances until it reaches the special index.
        x = (i + min(depth, (special - i) % 12)) % 12
        y = case.value(x)
        if right and mode == "changed" and x == special:
            y = altered(y)
        rows.append(((i,), y))
    return rows
