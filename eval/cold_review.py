"""Installed preview trial. No task answers or grade information in model messages."""

from .cold import Design, main
from .onboarding import Lesson

FRESH = (
    # Decisions
    Lesson(
        "def pickup queued:bool staffed:bool kiosk:bool blocked:bool -> bool effects pure post or not blocked not result body and queued not blocked",
        "and queued staffed",
        "postcondition",
        "A pickup needs a queued order and either a staffed desk or a kiosk or both. A blocked order can never be picked up.",
        lambda q, s, k, b: q and (s or k) and not b,
    ),
    Lesson(
        "def visiting hour:u8 weekend:bool holiday:bool -> bool effects pure post or lt hour 24 not result body lt hour 12",
        "ge hour 7",
        "postcondition",
        "Visiting hours start at 9 and end just before 17 on weekdays. On weekends they start at 10 and end just before 15. Holidays and hours outside a 24-hour day are always closed.",
        lambda h, w, f: not f and (h in range(10, 15) if w else h in range(9, 17)),
        True,
    ),
    Lesson(
        "def exchange sender:bool receiver:bool mirror:bool -> bool effects pure post or not and sender and receiver mirror result body mirror",
        "ne sender receiver",
        "postcondition",
        "In mirror mode accept a pair when sender and receiver have the same value. Outside mirror mode accept only when the values differ.",
        lambda s, r, m: len({s, r}) == (1 if m else 2),
    ),
    Lesson(
        "def reprint copies:u8 signed:bool waiver:bool -> bool effects pure post or gt copies 0 not result body gt copies 0",
        "if signed true ?",
        "hole",
        "Allow one through three copies with either a signature or a waiver. Four through nine require both. Refuse any other count.",
        lambda n, s, w: (1 <= n <= 3 and (s or w)) or (4 <= n <= 9 and s and w),
        True,
    ),
    Lesson(
        "def reuse dirty:bool pinned:bool idle:bool spare:bool -> bool effects pure post or idle not result body idle",
        "not dirty",
        "postcondition",
        "Reuse only an idle item. Pinned items are unavailable. A dirty item also needs a spare. A clean item needs no spare.",
        lambda d, p, i, s: i and not p and ((not d) or s),
    ),
    Lesson(
        "def checkpoint km:u8 express:bool -> bool effects pure post or gt km 0 not result body eq km 50",
        "eq mod km 10 0",
        "postcondition",
        "Skip kilometer zero. A regular trip stops at every positive multiple of ten. An express trip stops only at positive multiples of fifty.",
        lambda n, e: n in range(50 if e else 10, 256, 50 if e else 10),
        True,
    ),
    # Counts and fees
    Lesson(
        "def rent hours:u8 member:bool -> u8 effects pure post le result 42 body 0",
        "add hours 4",
        "overflow",
        "Rent costs four per started block of three hours. Members get the first three hours free. Charge at most 42 per rental.",
        lambda h, m: min(42, 4 * max(0, (h + 2) // 3 - int(m))),
    ),
    Lesson(
        "def tickets people:u8 -> u8 effects pure post le result people body people",
        "sub people 1",
        "overflow",
        "Each complete group of six people earns one free ticket. Everyone else needs a paid ticket. Return how many paid tickets are needed.",
        lambda n: sum(i % 6 != 0 for i in range(1, n + 1)),
        True,
    ),
    Lesson(
        "def sorting letters:u8 priority:bool -> u8 effects pure post le result 32 body div letters 8",
        "div 8 letters",
        "zero_divisor",
        "Process letters in batches of eight, counting a partial batch as a whole one. Priority service needs one extra batch if there is mail. Never exceed 32 batches.",
        lambda n, p: min(32, len(range(0, n, 8)) + int(bool(n) and p)),
    ),
    Lesson(
        "def late days:u8 waived:bool -> u8 effects pure post le result 25 body if waived 0 25",
        "if waived 0 ?",
        "hole",
        "The first two days incur no fee. For each further day charge three, up to 25 in total. With a waiver the entire fee is zero.",
        lambda d, w: 0 if w else min(25, sum(3 for _ in range(2, d))),
        True,
    ),
    Lesson(
        "def coupon cents:u8 -> u8 effects pure post le result cents body 0",
        "div cents 0",
        "zero_divisor",
        "Return a rebate of one fifth of cents rounded down if the purchase is at least 40 cents. Limit the rebate to 18 cents. Smaller purchases get nothing.",
        lambda n: min(18, len(range(5, n + 1, 5))) if n >= 40 else 0,
    ),
    Lesson(
        "def postage grams:u8 overseas:bool -> u8 effects pure post le result 30 body if overseas 5 1",
        "if overseas 31 0",
        "postcondition",
        "A nonempty package costs two for the first 50 grams and two more per further started 50 grams. Overseas deliveries add five once. Zero grams always costs zero.",
        lambda g, o: (sum(2 for _ in range(0, g, 50)) + 5 * int(o)) if g else 0,
        True,
    ),
    # Paired bytes
    Lesson(
        "def distance start:u8 end:u8 -> u8 effects pure post le result 128 body 0",
        "sub end start",
        "overflow",
        "Find the shorter distance between two positions on a ring with 256 equally spaced marks numbered zero through 255. Count the steps and allow either direction.",
        lambda a, b: min((a - b) % 256, (b - a) % 256),
    ),
    Lesson(
        "def load first:u8 second:u8 -> u8 effects pure post ge result max first second body max first second",
        "add first second",
        "overflow",
        "Return the combined load of the first and second items. If the total exceeds 255, report 255 instead.",
        lambda a, b: a + min(b, 255 - a),
        True,
    ),
    Lesson(
        "def container supply:u8 size:u8 -> u8 effects pure post le result supply body supply",
        "div supply size",
        "zero_divisor",
        "Return the number of items left over after filling as many complete containers of the given size as possible. A size of zero leaves the entire supply unused.",
        lambda n, s: n - (n // s) * s if s else n,
    ),
    Lesson(
        "def toward before:u8 target:u8 -> u8 effects pure post le result max before target body before",
        "add before 1",
        "overflow",
        "Move before toward target by at most three units without passing it. Return the new position. Leave equal positions alone.",
        lambda b, t: sorted([b - 3, t, b + 3])[1],
        True,
    ),
    Lesson(
        "def credits used:u8 quota:u8 -> u8 effects pure post le result quota body quota",
        "sub quota used",
        "overflow",
        "Charge one credit per two units used, rounding an odd count up. Return the credits still available from quota. Stop at zero when they run out.",
        lambda u, q: max(0, q - len(range(0, u, 2))),
    ),
    Lesson(
        "def priority age:u8 rank:u8 -> u8 effects pure post le result 3 body 0",
        "if ge age 64 4 0",
        "postcondition",
        "Return priority three when rank is below ten, regardless of age. For all other ranks, return two at ages 65 and over, one at ages 18 through 64, and zero otherwise.",
        lambda a, r: 3 if r < 10 else int(a >= 18) + int(a >= 65),
        True,
    ),
    # Encoding
    Lesson(
        "def swapbytes value:u8 -> u8 effects pure post or ne value 0 eq result 0 body value",
        "shl value 8",
        "shift_range",
        "Swap the high four bits and the low four bits of the eight-bit value. Keep the order of bits inside each half.",
        lambda v: (v % 16) * 16 + v // 16,
    ),
    Lesson(
        "def digits packed:u8 -> u8 effects pure post le result 99 body 0",
        "if eq packed 0 0 ?",
        "hole",
        "Treat the upper four bits of packed as the tens digit and the lower four bits as the units digit. Decode the two decimal digits. Return zero if either digit is above nine.",
        lambda p: (p // 16) * 10 + p % 16 if p // 16 < 10 and p % 16 < 10 else 0,
        True,
    ),
    Lesson(
        "def statuscode busy:bool failed:bool retrying:bool -> u8 effects pure post le result 7 body if busy 1 0",
        "if failed 8 0",
        "postcondition",
        "Pack three independent flags into one status number. Busy contributes one, failed contributes four, and retrying contributes two. Clear flags contribute zero.",
        lambda b, f, r: int(f"{int(f)}{int(r)}{int(b)}", 2),
    ),
    Lesson(
        "def reading raw:u8 -> u8 effects pure post le result 31 body band raw 31",
        "shr raw 9",
        "shift_range",
        "Extract bits two through six inclusive from raw as a five-bit unsigned reading. Bit zero is the least significant bit.",
        lambda r: (r % 128) // 4,
        True,
    ),
    Lesson(
        "def tagged payload:u8 marked:bool -> u8 effects pure post or marked lt result 128 body band payload 127",
        "if marked payload 128",
        "postcondition",
        "Replace the highest bit of payload with the marked flag, one if marked and zero otherwise. Preserve exactly the lower seven bits.",
        lambda p, m: p % 128 + 128 * int(m),
    ),
    Lesson(
        "def roll code:u8 -> u8 effects pure post or ne code 0 eq result 0 body code",
        "shr code 8",
        "shift_range",
        "Rotate the eight-bit code right by one position. The lowest bit wraps around to become the highest bit.",
        lambda c: (c % 2) * 128 + c // 2,
        True,
    ),
)

REVIEW = Design(
    study="review-058",
    version="0.1.0.dev35",
    seed=580117,
    arms=("goal", "preview", "reminder", "review"),
    lessons=FRESH,
    fresh=frozenset(t.name for t in FRESH),
)

if __name__ == "__main__":
    main(REVIEW)
