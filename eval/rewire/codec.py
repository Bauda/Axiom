"""Compact telemetry fields and conversion to tile addresses."""

from .corpus import Api, App, Change

PACKET = App(
    "telemetry",
    "data",
    "A packed device reading has two four-bit fields. Sample is the existing byte, revision is a four-bit format number. Swap requests the reversed field order.",
    {"sample": 255, "revision": 15, "swap": None},
    "u8",
    (
        Api("hi", "b", "upper four bits as an integer", "shr b 4", "b>>4", "b>>4"),
        Api("lo", "b", "lower four bits", "band b 15", "b&15", "b&15"),
        Api(
            "pack",
            "upper lower",
            "assemble a byte using the bottom four bits of each argument",
            "bor shl band upper 15 4 band lower 15",
            "(upper&15)*16+(lower&15)",
            "(upper&15)<<4 | (lower&15)",
        ),
        Api(
            "order",
            "b swap:bool",
            "exchange the two fields only if swap is true",
            "if swap bor shr b 4 shl band b 15 4 b",
            "(b>>4)|(b&15)<<4 if swap else b",
            "if swap {b.rotate_left(4)} else {b}",
        ),
        Api("toggle", "b mask", "bitwise exclusive or", "bxor b mask", "b^mask", "b^mask"),
        Api("invert", "b", "flip every bit in the byte", "bxor b 255", "255-b", "!b"),
        Api("larger", "x y", "larger unsigned value", "max x y", "max(x,y)", "x.max(y)"),
    ),
    Change("Return the low field.", "api.lo(sample)", lambda b, v, s: b % 16),
    (
        Change(
            "Normalize the field order using swap. Replace the normalized upper field with revision. Return the complete packed byte.",
            "api.pack(revision, api.lo(api.order(sample, swap)))",
            lambda b, v, s: 16 * v + (b // 16 if s else b % 16),
        ),
        Change(
            "Update the original upper field to revision first. After that honor the requested field order. Return the packed result.",
            "api.order(api.pack(revision, api.lo(sample)), swap)",
            lambda b, v, s: (b % 16) * 16 + v if s else v * 16 + b % 16,
        ),
        Change(
            "Return only the XOR of revision and the upper field after taking swap into account.",
            "api.toggle(revision, api.hi(api.order(sample, swap)))",
            lambda b, v, s: v ^ (b % 16 if s else b // 16),
        ),
        Change(
            "Report the larger of the two original fields as an integer, then invert just its four bits. Ignore revision and swap.",
            "api.lo(api.invert(api.larger(api.hi(sample), api.lo(sample))))",
            lambda b, v, s: 15 - max(b // 16, b % 16),
        ),
    ),
)

MAP = App(
    "atlas",
    "data",
    "Convert coordinates in an 8 by 8 atlas to a byte address. Column and row are zero-based. Mirror requests a horizontal reflection. Page is a zero-based tile page.",
    {"column": 7, "row": 7, "page": 3, "mirror": None},
    "u8",
    (
        Api(
            "index",
            "x y",
            "row-major address in one page, wrapping each coordinate modulo 8",
            "add mul mod y 8 8 mod x 8",
            "8*(y%8)+x%8",
            "8*(y%8)+x%8",
            post="lt result 64",
        ),
        Api(
            "page_at",
            "page offset",
            "start of the selected page (modulo four) plus offset, which must be below 64",
            "add mul mod page 4 64 offset",
            "64*(page%4)+offset",
            "64*(page%4)+offset",
            pre="lt offset 64",
        ),
        Api("flip", "x", "reflect coordinate 0 through 7", "sub 7 mod x 8", "7-x%8", "7-x%8"),
        Api(
            "reflect",
            "x mirror:bool",
            "reflect x within the tile if mirror, otherwise keep x",
            "if mirror sub 7 mod x 8 x",
            "7-x%8 if mirror else x",
            "if mirror {7-x%8} else {x}",
        ),
        Api("half", "x", "integer half rounded down", "div x 2", "x//2", "x/2"),
        Api("pair", "x y", "larger coordinate", "max x y", "max(x,y)", "x.max(y)"),
    ),
    Change(
        "Row-major address on the first page, ignoring mirror.",
        "api.index(column, row)",
        lambda x, y, p, m: 8 * y + x,
    ),
    (
        Change(
            "Include the page and honor a requested horizontal reflection. Keep row-major order.",
            "api.page_at(page, api.index(api.reflect(column, mirror), row))",
            lambda x, y, p, m: p * 64 + 8 * y + (7 - x if m else x),
        ),
        Change(
            "Switch to column-major order. Always read rows bottom-to-top. Keep the requested page. Ignore mirror.",
            "api.page_at(page, api.index(api.flip(row), column))",
            lambda x, y, p, m: p * 64 + 8 * x + 7 - y,
        ),
        Change(
            "Use the first page only and ignore mirror. Address the upper-left quarter thumbnail by halving both coordinates, rounding down. Keep an eight-byte row stride.",
            "api.index(api.half(column), api.half(row))",
            lambda x, y, p, m: 8 * (y // 2) + x // 2,
        ),
        Change(
            "First apply the optional horizontal mirror, then rotate the tile clockwise by a quarter turn. Return the row-major address within the first page.",
            "api.index(api.flip(row), api.reflect(column, mirror))",
            lambda x, y, p, m: 8 * (7 - x if m else x) + 7 - y,
        ),
    ),
)

DATA = (PACKET, MAP)
