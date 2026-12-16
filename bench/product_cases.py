"""Twelve groups with monotone and piecewise-linear factors. All endpoints are accessible."""

import itertools
import math
import random
from dataclasses import dataclass

from axiom.parse import parse

U = 2**32 - 1
S = 2**63 - 1


@dataclass(frozen=True)
class Case:
    group: str
    index: int
    ty: str
    axes: tuple
    formula: str
    oracle: object

    @property
    def name(self):
        return f"{self.group}_{self.index}"

    def definition(self):
        names = "xyz"[: len(self.axes)]
        args = " ".join(f"{n}:{self.ty}" for n in names)
        terms = []
        for n, (lo, hi) in zip(names, self.axes, strict=True):
            terms.extend(
                (f"le {lo} {n}", f"lt {n} {hi + 1}" if hi not in (255, U, S) else f"le {n} {hi}")
            )
        pre = "and " * (len(terms) - 1) + " ".join(terms)
        return parse(
            f"def {self.name} {args} -> {self.ty} effects pure pre {pre} body {self.formula}"
        )

    def limits(self):
        # Each factor is monotone in each independent variable. The choose
        # group selects either endpoint of its third axis. Check both choices.
        low, high = {"u8": (0, 255), "u32": (0, U), "i64": (-S - 1, S)}[self.ty]
        values = [self.oracle(*xs) for xs in itertools.product(*self.axes)]
        good = low <= min(values) and max(values) <= high
        if good != (self.index < 3):
            raise ValueError((self.name, min(values), max(values)))
        return good

    def tests(self):
        if math.prod(hi - lo + 1 for lo, hi in self.axes) <= 65536:
            return itertools.product(*(range(lo, hi + 1) for lo, hi in self.axes))
        samples = set(
            itertools.product(
                *[sorted({lo, lo + 1, hi - 1, hi, (lo + hi) // 2}) for lo, hi in self.axes]
            )
        )
        rng = random.Random(470521 + self.index)
        samples.update(tuple(rng.randint(lo, hi) for lo, hi in self.axes) for _ in range(4096))
        return sorted(samples)


def generate(i):
    extra = int(i == 3)
    factor = (3, 5, 7, 9)[i]
    bound = 255 // factor + extra
    yield Case(
        "added",
        i,
        "u8",
        ((0, factor), (0, bound - 6), (0, 6)),
        "mul x add y z",
        lambda x, y, z: x * (y + z),
    )
    yield Case(
        "shifted",
        i,
        "u8",
        ((0, factor), (21, bound + 21)),
        "mul sub y 21 x",
        lambda x, y: (y - 21) * x,
    )
    yield Case(
        "clipped",
        i,
        "u8",
        ((0, 255), (0, factor)),
        f"mul y min x {bound}",
        lambda x, y: y * min(x, bound),
    )
    yield Case(
        "choose",
        i,
        "u8",
        ((0, factor), (0, bound), (0, 1)),
        "mul x if eq z 1 y 2",
        lambda x, y, z: x * (y if z else 2),
    )
    wide = U // factor + extra
    yield Case(
        "border", i, "u32", ((1, factor), (0, wide - 1)), "mul x add y 1", lambda x, y: x * (1 + y)
    )
    yield Case(
        "tiles",
        i,
        "u32",
        ((0, U), (factor, 1000), (0, factor + extra)),
        "mul div x y z",
        lambda x, y, z: (x // y) * z,
    )
    yield Case("wide", i, "u32", ((0, factor), (0, wide)), "mul y x", lambda x, y: y * x)
    yield Case(
        "offset",
        i,
        "u32",
        ((0, factor), (0, wide - 99), (0, 99)),
        "mul add y z x",
        lambda x, y, z: (y + z) * x,
    )
    half = S // factor + extra
    yield Case(
        "signed", i, "i64", ((-factor, factor), (-half, half)), "mul x y", lambda x, y: x * y
    )
    yield Case("negative", i, "i64", ((-half, -2), (-factor, -1)), "mul y x", lambda x, y: y * x)
    yield Case(
        "translate",
        i,
        "i64",
        ((-factor, 0), (-half + 13, 13)),
        "mul x sub y 13",
        lambda x, y: x * (y - 13),
    )
    # The fourth version overflows only at the negative end.
    upto = (S + 1) // factor + extra
    yield Case(
        "floor", i, "i64", ((0, factor), (-upto, 0)), "mul max x 1 y", lambda x, y: max(x, 1) * y
    )


CASES = tuple(c for i in range(4) for c in generate(i))
