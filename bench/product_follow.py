"""Follow-up to 047 with correlated arguments and additional independent parameters."""

import itertools
from dataclasses import dataclass

from .product_cases import Case, S, U


@dataclass(frozen=True)
class Follow(Case):
    def limits(self):
        points = set(itertools.product(*self.axes))
        if self.group == "complement":
            points.add((self.axes[0][1] // 2,))
        if self.group == "cutoff":
            points.add(((U // self.axes[1][1]) + int(self.index >= 2), self.axes[1][1]))
        lo, hi = {"u8": (0, 255), "u32": (0, U), "i64": (-S - 1, S)}[self.ty]
        values = [self.oracle(*xs) for xs in points]
        safe = lo <= min(values) and max(values) <= hi
        if safe != (self.index < 2):
            raise ValueError((self.name, min(values), max(values)))
        return safe

    def tests(self):
        yield from super().tests()
        if self.group == "cutoff":
            k = self.axes[1][1]
            for x in (U // k - 1, U // k, U // k + 1):
                yield (x, k)


def follow(i):
    extra = int(i >= 2)
    k = (4, 13, 6, 17)[i]
    b = 255 // k + extra
    yield Follow(
        "both",
        i,
        "u8",
        ((0, k - 2), (0, b - 1)),
        "mul add x 2 add y 1",
        lambda x, y: (x + 2) * (y + 1),
    )
    yield Follow(
        "insets",
        i,
        "u8",
        ((11, k + 11), (13, b + 13)),
        "mul sub x 11 sub y 13",
        lambda x, y: (x - 11) * (y - 13),
    )
    yield Follow(
        "clamps",
        i,
        "u8",
        ((0, 255), (0, b)),
        f"mul min x {k} max y 2",
        lambda x, y: min(x, k) * max(y, 2),
    )
    yield Follow(
        "path",
        i,
        "u8",
        ((0, k - 1), (11, b + 11), (0, 1)),
        "if eq z 0 mul add x 1 sub y 11 7",
        lambda x, y, z: 7 if z else (x + 1) * (y - 11),
    )
    total = (29, 31, 32, 35)[i]
    yield Follow(
        "complement", i, "u8", ((0, total),), f"mul x sub {total} x", lambda x: x * (total - x)
    )
    w = U // k + extra
    yield Follow(
        "joined",
        i,
        "u32",
        ((0, k - 3), (0, w - 2048)),
        "mul add x 3 add y 2048",
        lambda x, y: (x + 3) * (y + 2048),
    )
    step = (60, 120, 1000, 65535)[i]
    upto = U // (U // step) + extra
    yield Follow(
        "units",
        i,
        "u32",
        ((0, U), (0, upto - 1)),
        f"mul div x {step} add y 1",
        lambda x, y: (x // step) * (y + 1),
    )
    yield Follow(
        "slices",
        i,
        "u32",
        ((500, 500 + w), (0, U)),
        f"mul sub x 500 min y {k}",
        lambda x, y: (x - 500) * min(y, k),
    )
    yield Follow(
        "cutoff",
        i,
        "u32",
        ((0, U), (0, k)),
        f"if le x {w} mul x y 1",
        lambda x, y: x * y if x <= w else 1,
    )
    h = S // k + extra
    yield Follow(
        "debit",
        i,
        "i64",
        ((5, 5 + k), (7 - h, 7)),
        "mul sub 5 x sub y 7",
        lambda x, y: (5 - x) * (y - 7),
    )
    n = (S + 1) // k + extra
    yield Follow(
        "lower",
        i,
        "i64",
        ((45 - k, 45), (-33, n - 33)),
        "mul sub x 45 add 33 y",
        lambda x, y: (x - 45) * (y + 33),
    )
    yield Follow(
        "signed_choice",
        i,
        "i64",
        ((-k, k), (-h, h), (0, 1)),
        "mul if eq z 0 x 1 y",
        lambda x, y, z: (1 if z else x) * y,
    )


FRESH = tuple(c for i in range(4) for c in follow(i))
