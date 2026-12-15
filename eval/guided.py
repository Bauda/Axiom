"""Protocol study on new workflows and a disjoint diagnostic replay of 009."""

from .cold import Design, main
from .onboarding import LESSONS, Lesson

FRESH = (
    Lesson(
        "def toggle raw:u8 -> u8 effects pure post eq band result 127 band raw 127 body raw",
        "bxor raw 127",
        "postcondition",
        "Invert the highest bit of raw. Preserve each of its other seven bits.",
        lambda raw: (raw + 128) % 256,
    ),
    Lesson(
        "def escalate urgent:bool severity:u8 -> bool effects pure post or urgent or gt severity 0 not result body false",
        "or urgent le severity 10",
        "postcondition",
        "Escalate urgent incidents at any severity. Otherwise escalate only those at severity 10 or higher.",
        lambda urgent, level: bool(urgent or level >= 10),
        True,
    ),
    Lesson(
        "def share size:u8 -> u8 effects pure post le result 98 body div size 4",
        "div mul size 3 8",
        "overflow",
        "Take three eighths of size, round down to a whole unit, then add a two-unit allowance.",
        lambda size: (size * 3) // 8 + 2,
    ),
    Lesson(
        "def offset a:u8 b:u8 -> u8 effects pure post le result 31 body 0",
        "mod sub a b 32",
        "overflow",
        "Return the distance between a and b in either order. If that distance exceeds 31 return 31.",
        lambda a, b: min(31, abs(a - b)),
        True,
    ),
    Lesson(
        "def courier road:bool train:bool ferry:bool -> u8 effects pure post le result 4 body 0",
        "if road 1 if train 2 5",
        "postcondition",
        "Use code 4 when a train is available. If there is no train choose ferry (code 2) ahead of road (code 1). Return zero if no transport is available.",
        lambda road, train, ferry: 4 if train else 2 if ferry else int(road),
    ),
    Lesson(
        "def switchboard flags:u8 bank:bool -> u8 effects pure post le result 15 body band flags 15",
        "if bank shr flags 8 0",
        "shift_range",
        "Select the upper four bits of flags when bank is true, the lower four bits otherwise. In both cases return the chosen four bits as a value from 0 to 15.",
        lambda value, bank: value // 16 if bank else value % 16,
        True,
    ),
    Lesson(
        "def privacy staff:bool guest:bool revoked:bool -> bool effects pure post or not revoked not result body false",
        "if revoked false ?",
        "hole",
        "Allow access if exactly one of the staff and guest roles is present. Revocation overrides every role and denies access.",
        lambda staff, guest, revoked: not revoked and (staff != guest),
    ),
    Lesson(
        "def rate stock:u8 days:u8 -> u8 effects pure post le result 50 body 1",
        "div stock days",
        "zero_divisor",
        "Report the number of items per day rounded down. Use zero for zero days and cap the result at 50.",
        lambda stock, days: min(stock // days, 50) if days else 0,
        True,
    ),
)
GUIDED = Design(
    study="guide-011",
    version="0.1.0.dev4",
    seed=11039,
    arms=("packet", "guide", "grammar", "goal"),
    lessons=(*LESSONS, *FRESH),
    fresh=frozenset(t.name for t in FRESH),
)


if __name__ == "__main__":
    main(GUIDED)
