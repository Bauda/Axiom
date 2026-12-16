"""Candidate installation study. Run from the pinned candidate checkout."""

from eval.cold import Design, main
from eval.guided import FRESH as REPEATED
from eval.onboarding import Lesson

FRESH = (
    Lesson(
        "def reserve stock:u8 spend:u8 -> u8 effects pure post le result stock body stock",
        "sub stock spend",
        "overflow",
        "Return remaining stock. Spend at most the requested amount while keeping five items in reserve. If there are five or fewer to begin with, keep all of them.",
        lambda stock, spend: stock - min(spend, max(stock - 5, 0)),
    ),
    Lesson(
        "def night hour:u8 -> bool effects pure post or ne hour 12 not result body false",
        "lt hour 22",
        "postcondition",
        "Convert hour to a time of day by cycling every 24 hours. Return true from 22 inclusive through midnight until 6 exclusive.",
        lambda h: h % 24 in (22, 23, 0, 1, 2, 3, 4, 5),
        True,
    ),
    Lesson(
        "def cycle index:u8 length:u8 -> u8 effects pure post or eq length 0 lt result length body 0",
        "mod index length",
        "zero_divisor",
        "Advance index by one and wrap around a sequence of the given length. The index may already exceed the length. Return zero for an empty sequence.",
        lambda i, n: (i + 1) % n if n else 0,
    ),
    Lesson(
        "def beacon ready:bool active:bool alarm:bool -> u8 effects pure post le result 4 body 0",
        "if alarm 5 0",
        "postcondition",
        "Return a status code. An alarm always means 4. Otherwise add one for ready and two for active, so both together mean 3.",
        lambda r, a, alarm: 4 if alarm else int(r) + 2 * int(a),
        True,
    ),
    Lesson(
        "def bundle units:u8 voucher:bool -> u8 effects pure post le result 15 body 0",
        "if voucher 16 0",
        "postcondition",
        "Award one credit per complete group of ten units. A voucher doubles these credits after rounding. Cap the final total at fifteen.",
        lambda n, v: min(15, (n // 10) * (2 if v else 1)),
    ),
    Lesson(
        "def blend foreground:u8 background:u8 -> u8 effects pure post le result max foreground background body foreground",
        "div add foreground background 2",
        "overflow",
        "Blend three parts foreground with one part background. Return their weighted mean rounded down.",
        lambda a, b: (3 * a + b) // 4,
        True,
    ),
    Lesson(
        "def channelpair raw:u8 -> u8 effects pure post le result 7 body 0",
        "shr raw 8",
        "shift_range",
        "Read two three-bit values from raw. Take the bottom three bits and the top three bits and return their bitwise exclusive OR. Ignore the middle two bits.",
        lambda n: (n % 8) ^ (n // 32),
    ),
    Lesson(
        "def tally a:bool b:bool c:bool -> bool effects pure post or a or b or c not result body false",
        "not a",
        "postcondition",
        "Return true if exactly two of the three votes are true. Unanimity in either direction returns false.",
        lambda a, b, c: int(a) + int(b) + int(c) == 2,
        True,
    ),
    Lesson(
        "def parcel code:u8 -> bool effects pure post or gt code 0 not result body false",
        "eq code 0",
        "postcondition",
        "Select the three special parcel codes 17, 33 and 65. All other codes must return false.",
        lambda n: n in (17, 33, 65),
    ),
    Lesson(
        "def stairs amount:u8 -> u8 effects pure post le result 18 body 0",
        "if lt amount 200 2 19",
        "postcondition",
        "Return zero through amount 15 inclusive. For each further block of sixteen, even a partial block, add one. Add a further three only above 200.",
        lambda n: n // 16 + (3 if n > 200 else 0),
        True,
    ),
    Lesson(
        "def blink frame:u8 reverse:bool -> bool effects pure post or ne frame 0 or reverse result body not reverse",
        "if reverse false ?",
        "hole",
        "Within a cycle of five frames show the light only at positions zero and one. Reverse flips the final decision.",
        lambda n, f: ((n % 5) < 2) != f,
    ),
    Lesson(
        "def settle paid:u8 due:u8 -> u8 effects pure post le result due body due",
        "sub due paid",
        "overflow",
        "Calculate the unpaid balance after subtracting the payment. Overpayment leaves zero. Forgive a remaining balance of one or two.",
        lambda a, b: b - a if b - a > 2 else 0,
        True,
    ),
)

CANDIDATE = Design(
    study="release-054",
    version="0.1.0.dev31",
    seed=540727,
    arms=("packet", "guide", "goal"),
    lessons=(*REPEATED, *FRESH),
    fresh=frozenset(t.name for t in FRESH),
)


if __name__ == "__main__":
    main(CANDIDATE)
