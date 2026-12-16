"""Color quantization, packet flags, byte deltas and record framing."""

from ..rewire.corpus import Api, App, Change
from .catalog import ADD, BOTH, EITHER, MAX, MIN, ONLY, PICK, SAME, SUB, UNLESS

CHANNEL = App(
    "channel",
    "transforms",
    "An image converter handles one grayscale byte at a time. Pixel is the byte, negative requests an inverted image, and ink asks for a darker output.",
    {"pixel": 255, "negative": None, "ink": None},
    "u8",
    (
        Api("invert", "x", "subtract from 255", "sub 255 x", "255-x", "!x"),
        Api("quantize", "x", "round down to a multiple of 32", "band x 224", "x//32*32", "x & 224"),
        Api(
            "stretch",
            "x",
            "replace the low nibble by a copy of the high one",
            "bor band x 240 shr x 4",
            "(x>>4)*17",
            "(x>>4)*17",
        ),
        Api(
            "shade",
            "x dark:bool",
            "if dark remove 20 levels down to zero, else keep x",
            "if dark sub x min x 20 x",
            "max(0,x-20) if dark else x",
            "if dark {x.saturating_sub(20)} else {x}",
        ),
        ONLY,
        PICK,
        MAX,
    ),
    Change(
        "Invert a negative before rounding down to 32 levels per step. Ignore the ink flag.",
        "api.quantize(api.pick(negative, api.invert(pixel), pixel))",
        lambda x, n, d: (x ^ (255 * n)) & 224,
    ),
    (
        Change(
            "Do the rounding before any inversion, then apply ink shading last.",
            "api.shade(api.pick(negative, api.invert(api.quantize(pixel)), api.quantize(pixel)), ink)",
            lambda x, n, d: max(0, ((x - x % 32) ^ (255 * n)) - 20 * d),
        ),
        Change(
            "Apply ink shading to the original pixel. Invert that result for a negative. Replace the old quantization by copying the resulting high nibble into both halves.",
            "api.stretch(api.pick(negative, api.invert(api.shade(pixel, ink)), api.shade(pixel, ink)))",
            lambda x, n, d: ((max(0, x - 20 * d) // 16) ^ (15 * n)) * 17,
        ),
    ),
)
FLAGS = App(
    "flags",
    "transforms",
    "Determine whether to forward a record. Status and mask are four-bit words. Local is true for locally generated records. The low bit marks a duplicate.",
    {"status": 15, "mask": 15, "local": None},
    "bool",
    (
        Api("shared", "x y", "bitwise intersection", "band x y", "x&y", "x&y"),
        Api("clear", "x", "force the low bit to zero", "band x 254", "x&254", "x & 254"),
        Api("marked", "x", "low bit set", "eq band x 1 1", "x%2==1", "x&1==1", "bool"),
        Api("present", "x", "at least one bit set", "ne x 0", "x!=0", "x!=0", "bool"),
        SAME,
        EITHER,
        BOTH,
        UNLESS,
    ),
    Change(
        "Forward if any selected status bit is present.",
        "api.present(api.shared(status, mask))",
        lambda s, m, local: bool(s & m),
    ),
    (
        Change(
            "Require all bits of a nonempty mask, including its low bit. Suppress local records.",
            "api.unless(api.both(api.present(mask), api.same(api.shared(status, mask), mask)), local)",
            lambda s, m, local: not local and m != 0 and (s | m) == s,
        ),
        Change(
            "For every record require some selected bit other than the duplicate bit. Block duplicates unless the record is local.",
            "api.unless(api.present(api.clear(api.shared(status, mask))), api.unless(api.marked(status), local))",
            lambda s, m, local: bool(s & m & 14) and (local or s % 2 == 0),
        ),
    ),
)
DELTA = App(
    "samples",
    "transforms",
    "Export a delta from two four-bit samples. Previous comes before current. Margin is the instrument tolerance. Rising selects an upward-only reading.",
    {"previous": 15, "current": 15, "margin": 5, "rising": None},
    "u8",
    (
        Api(
            "gap", "x y", "absolute difference", "sub max x y min x y", "abs(x-y)", "x.abs_diff(y)"
        ),
        Api(
            "boost",
            "x",
            "four times the signal, saturating at 255",
            "if gt x 63 255 mul x 4",
            "min(x*4,255)",
            "x.saturating_mul(4)",
        ),
        Api("step", "x", "drop the low two bits and right shift by two", "shr x 2", "x>>2", "x>>2"),
        SUB,
        MAX,
        ADD,
        PICK,
    ),
    Change(
        "Take the absolute difference and subtract the margin down to zero.",
        "api.remove(api.gap(previous, current), margin)",
        lambda a, b, m, r: max(0, abs(b - a) - m),
    ),
    (
        Change(
            "Keep the margin rule, but when rising is set count only increases. Scale the surviving signal up fourfold.",
            "api.boost(api.remove(api.pick(rising, api.remove(current, previous), api.gap(current, previous)), margin))",
            lambda a, b, m, r: 4 * max(0, b - a - m, 0 if r else a - b - m),
        ),
        Change(
            "Reduce each reading to its upper two bits before comparing them. Report their absolute difference or the margin, whichever is greater. Ignore rising.",
            "api.higher(api.gap(api.step(previous), api.step(current)), margin)",
            lambda a, b, m, r: max(abs(a // 4 - b // 4), m),
        ),
    ),
)
FRAME = App(
    "framing",
    "transforms",
    "Report the encoded size of a record. Payload and notes are separate byte counts. Compact requests a shorter record. Byte counts include no header or padding.",
    {"payload": 23, "notes": 11, "compact": None},
    "u8",
    (
        Api(
            "header",
            "x",
            "add a three-byte header, saturating",
            "if gt x 252 255 add x 3",
            "min(255,x+3)",
            "x.saturating_add(3)",
        ),
        Api(
            "align",
            "x",
            "round up to a multiple of four, saturating",
            "if gt x 252 255 band add x 3 252",
            "min(255,(x+3)//4*4)",
            "if x>252 {255} else {(x+3)&252}",
        ),
        Api(
            "pairs",
            "x",
            "store two units per byte, rounding up",
            "add div x 2 mod x 2",
            "(x+1)//2",
            "x.div_ceil(2)",
        ),
        ADD,
        MIN,
        ONLY,
        PICK,
    ),
    Change(
        "Charge one header and both byte counts, without padding.",
        "api.header(api.combine(payload, notes))",
        lambda p, n, c: p + n + 3,
    ),
    (
        Change(
            "For compact records store the notes two per byte. Align the whole record, including the header, to four bytes in both modes.",
            "api.align(api.header(api.combine(payload, api.pick(compact, api.pairs(notes), notes))))",
            lambda p, n, c: ((p + (n + 1) // 2 + 6) // 4 if c else (p + n + 6) // 4) * 4,
        ),
        Change(
            "Keep all bytes and a single header. Pad payload and notes separately to four bytes, leave the header unpadded and ignore compact.",
            "api.header(api.combine(api.align(payload), api.align(notes)))",
            lambda p, n, c: 3 + p + n + (-p) % 4 + (-n) % 4,
        ),
    ),
)

TRANSFORMS = (CHANNEL, FLAGS, DELTA, FRAME)
