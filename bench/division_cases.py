"""Programs and separate endpoint checks for the nested division experiment."""

from dataclasses import dataclass

from axiom.parse import parse


@dataclass(frozen=True)
class Case:
    group: str
    variant: int
    ty: str
    expression: str
    failure: tuple | None = None

    @property
    def name(self):
        return f"{self.group}_{self.variant}"

    @property
    def expected(self):
        return "proved" if self.failure is None else "refuted"

    def definition(self):
        t = self.ty
        return parse(f"def f x:{t} y:{t} -> {t} effects pure body " + self.expression)


REGRESSIONS = (
    Case("halves", 0, "i64", "add div max mul mod x 9 mod y 9 y 2 div y 2"),
    Case("triples", 0, "i64", "mul mod mod mul mod x 13 mod y 13 10 3 mod y 3"),
)


def cases():
    # Inner products have magnitude <= 12*12, safe even for bytes.
    for i, k in enumerate((5, 7, 11, 13)):
        p = f"mul mod x {k} mod y {k}"
        n = f"mul mod x -{k} mod y {k}"
        t = k + 1
        # The sum of either pair of halves fits. With a negative
        # divisor the positive extreme can grow by one, so use thirds.
        yield Case("mean", i, "i64", f"add div min {p} x 2 div y 2")
        yield Case("reverse", i, "i64", f"add div max {n} y -3 div min x y -3")
        yield Case("spread", i, "i64", f"sub div min y {n} 2 div max {p} x 2")
        yield Case("difference", i, "i64", f"sub div max x {p} -{k} div min y {p} 2")
        # Products of two remainders have magnitude <= 13*13.
        yield Case("slice", i, "i64", f"mul mod mod {n} {t} -4 mod x {k}")
        yield Case("wrap", i, "i64", f"mul mod div {p} -2 {k} mod min x y -{t}")
        yield Case("branch", i, "i64", f"if lt x y add div {p} 2 mod {n} {t} y")
        yield Case("levels", i, "u8", f"mul mod max {p} x {k} mod y {t}")
        yield Case("smooth", i, "u32", f"add div min x {p} 2 div max y {p} 2")
        # Three groups with known reachable failures. Check each concrete
        # input in the interpreter before examining the solver's output.
        yield Case("loss", i, "u32", f"sub mod {p} {k} mod y {t}", (0, 1))
        yield Case("large", i, "u8", f"mul div x 2 mod y {k}", (255, 3))
        # Dividing the signed minimum by -2 yields 2**62, hence
        # adding two such values fails by one.
        yield Case(
            "rounding", i, "i64", f"if lt x {k} add div x -2 div y -2 y", (-(2**63), -(2**63))
        )


CASES = tuple(cases())
