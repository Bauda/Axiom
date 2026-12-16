"""Check the unsigned word identities used in the second batch comparison experiment."""

from collections import Counter

from axiom.verify import Budget, z


def order(a, b):
    x, y = z.BV2Int(a), z.BV2Int(b)
    return z.And((x == y) == (a == b), (x < y) == z.ULT(a, b))


def check():
    if z is None:
        raise RuntimeError("Z3 required")
    counts = Counter()

    def prove(name, statement, *lemmas):
        # A prior lemma may be instantiated only at its proved width and sorts.
        if Budget(5000).query(*lemmas, z.Not(statement)) is not None:
            raise ValueError("counterexample for " + name)
        counts[name] += 1
        return statement

    xx, xy, yx, yy = z.Ints("xx xy yx yy")
    # Start with one-bit values. Double the proved comparison width at each step.
    a0, b0 = z.BitVecs("a1 b1", 1)
    prior = prove("base", order(a0, b0))
    for k in (1, 2, 4, 8, 16):
        radix = 2**k
        ah, al, bh, bl = z.BitVecs("ah al bh bl", k)
        xh, xl, yh, yl = [z.BV2Int(v) for v in (ah, al, bh, bl)]
        a, b = z.Concat(ah, al), z.Concat(bh, bl)
        x, y = z.BV2Int(a), z.BV2Int(b)
        places = []
        for high, low, value in ((xh, xl, x), (yh, yl, y)):
            places.append(prove("digits", value == high * radix + low))
            places.append(prove("range", z.And(low >= 0, low < radix)))
        left = xx * radix + xy
        right = yx * radix + yy
        bounds = z.And(xy >= 0, xy < radix, yy >= 0, yy < radix)
        arith = prove(
            "arithmetic",
            z.Implies(
                bounds,
                z.And(
                    (left < right) == z.Or(xx < yx, z.And(xx == yx, xy < yy)),
                    (left == right) == z.And(xx == yx, xy == yy),
                ),
            ),
        )
        bits = prove(
            "lexical",
            z.And(
                z.ULT(a, b) == z.Or(z.ULT(ah, bh), z.And(ah == bh, z.ULT(al, bl))),
                (a == b) == z.And(ah == bh, al == bl),
            ),
        )
        numeric = z.And(
            (x < y) == z.Or(xh < yh, z.And(xh == yh, xl < yl)),
            (x == y) == z.And(xh == yh, xl == yl),
        )
        claim = z.substitute(arith, (xx, xh), (xy, xl), (yx, yh), (yy, yl))
        checked = prove("numeric", numeric, claim, *places)
        high = z.substitute(prior, (a0, ah), (b0, bh))
        low = z.substitute(prior, (a0, al), (b0, bl))
        combined = prove("double", order(a, b), high, low, bits, checked)
        # Discharge the change from concatenated halves to arbitrary words.
        a0, b0 = z.BitVecs("a0 b0", 2 * k)
        concrete = z.substitute(
            combined,
            (ah, z.Extract(2 * k - 1, k, a0)),
            (al, z.Extract(k - 1, 0, a0)),
            (bh, z.Extract(2 * k - 1, k, b0)),
            (bl, z.Extract(k - 1, 0, b0)),
        )
        prior = prove("width", order(a0, b0), concrete)

    a, b = z.BitVecs("a b", 32)
    x, y = z.BV2Int(a), z.BV2Int(b)
    prove(
        "word_order",
        z.And((x <= y) == z.ULE(a, b), (x >= y) == z.UGE(a, b)),
        z.substitute(prior, (a0, a), (b0, b)),
        z.substitute(prior, (a0, b), (b0, a)),
    )
    cond = z.Bool("live")
    for p in (cond, z.Not(cond)):
        prove("choose", z.Implies(p, z.If(cond, x, y) == z.BV2Int(z.If(cond, a, b))))

    for k in range(1, 32):
        d = 2**k
        hi, lo = z.BitVec("h", 32 - k), z.BitVec("l", k)
        joined = z.Concat(hi, lo)
        number = z.BV2Int(joined)
        high, low = z.BV2Int(hi), z.BV2Int(lo)
        widened = z.ZeroExt(32 - k, lo)
        place = prove("digits", number == high * d + low)
        bound = prove("range", z.And(low >= 0, low < d))
        mask = prove("mask", joined & (d - 1) == widened)
        same = prove("extend", z.BV2Int(widened) == low)
        whole = xx * d + xy
        arith = prove("remainder", z.Implies(z.And(xy >= 0, xy < d), whole - (whole / d) * d == xy))
        # Instantiate the last identity with high and low, using the checked bounds.
        rem = number - (number / d) * d
        prove(
            "low_bits",
            rem == z.BV2Int(joined & (d - 1)),
            place,
            bound,
            mask,
            same,
            z.substitute(arith, (xx, high), (xy, low)),
        )
    return dict(counts)


if __name__ == "__main__":
    print(check())
