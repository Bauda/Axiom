"""Fresh, public tool-discovery tasks. Only the request and actual compiler API face the model."""

import itertools
from dataclasses import dataclass

from axiom.evaluate import run
from axiom.parse import parse
from axiom.verify import verify


@dataclass(frozen=True)
class Lesson:
    source: str
    invalid: str
    diagnostic: str
    request: str
    oracle: object
    upgrade: bool = False

    @property
    def name(self):
        return self.source.split()[1]

    @property
    def binding(self):
        return "office." + self.name

    @property
    def public(self):
        return [self.source, self.invalid, self.diagnostic, self.request, self.upgrade]

    def admission(self):
        old = parse(self.source)
        bad = old.put(self.invalid)
        if verify(old)["status"] != "proved" or verify(bad).get("code") != self.diagnostic:
            raise ValueError(f"invalid seed {self.name}")
        if not any(run(old, args) != self.oracle(*args) for args in self.domain()):
            raise ValueError("unchanged solution")
        return {
            "task": self.name,
            "upgrade": self.upgrade,
            "cases": len(self.domain()),
            "seed": self.diagnostic,
        }

    def domain(self):
        types = parse(self.source).types
        if not set(types) <= {"u8", "bool"}:
            raise ValueError("unbounded grade")
        return list(
            itertools.product(*((False, True) if t == "bool" else range(256) for t in types))
        )


LESSONS = [
    Lesson(
        "def channel raw:u8 -> u8 effects pure post le result 99 body div raw 5",
        "add raw 6",
        "overflow",
        "Compute the new channel number by dividing raw by four, discarding the remainder, and then adding six.",
        lambda raw: raw // 4 + 6,
    ),
    Lesson(
        "def admission present:bool certified:bool banned:bool -> bool effects pure post or not banned not result body false",
        "or present certified",
        "postcondition",
        "Admission now requires both presence and certification. Banned applicants always fail.",
        lambda p, c, b: p and c and not b,
        True,
    ),
    Lesson(
        "def scale amount:u8 -> u8 effects pure post le result 60 body 0",
        "div 40 amount",
        "zero_divisor",
        "Produce the integer quotient of 40 divided by amount. The zero amount must produce 12.",
        lambda n: 40 // n if n else 12,
    ),
    Lesson(
        "def zone sample:u8 -> u8 effects pure post le result 3 body mod sample 2",
        "shr sample 8",
        "shift_range",
        "Return the two most significant bits of the eight-bit sample as an integer from zero through three.",
        lambda n: n >> 6,
        True,
    ),
    Lesson(
        "def quiet night:bool manual:bool alarm:bool -> bool effects pure post or not alarm not result body false",
        "and night manual",
        "postcondition",
        "Enable quiet mode at night or on a manual request. An active alarm must always disable quiet mode.",
        lambda n, m, a: (n or m) and not a,
    ),
    Lesson(
        "def shelves count:u8 -> u8 effects pure post le result 52 body div count 5",
        "div add count 4 5",
        "overflow",
        "Return how many shelves are required for count objects at five per shelf. Use zero shelves for zero objects.",
        lambda count: (count + 4) // 5,
        True,
    ),
    Lesson(
        "def lanes lane:u8 closed:bool -> u8 effects pure post le result 7 body 0",
        "if closed 0 ?",
        "hole",
        "A closed lane maps to zero. For an open lane return its remainder after division by seven, plus one.",
        lambda n, c: 0 if c else n % 7 + 1,
    ),
    Lesson(
        "def tone key:u8 -> bool effects pure post or ne key 0 not result body false",
        "lt key 12",
        "postcondition",
        "Accept exactly the three key codes 2, 5 and 8. Reject every other code.",
        lambda n: n in (2, 5, 8),
        True,
    ),
]
CASES = {x.name: x for x in LESSONS}
READ_NAME = "shared.available"
READ_SOURCE = "def available total:u8 -> bool effects pure body gt total 0"
