"""Fresh public development fixtures. Grade in a separate process after generation."""

import itertools
import json
import random
from pathlib import Path

from .tasks import MAX, sketch


def ratio(a, b):
    if a + b == 0:
        return 0
    return (a * 100) // (a + b)


def window(h, a, b):
    return max(h, a, b) < 24 and (h - a) % 24 < (b - a) % 24


def triangle(a, b, c):
    x, y, z = sorted([a, b, c])
    return x + y > z


def digit(code):
    if code > 127 or chr(code) not in "0123456789abcdefABCDEF":
        return 16
    return int(chr(code), 16)


def continuation(b):
    for n, (lo, hi) in enumerate(((0, 127), (194, 223), (224, 239), (240, 244))):
        if lo <= b <= hi:
            return n
    return 4


def decimal_step(a, b):
    if b >= 10:
        return a
    joined = int(str(a) + str(b))
    return joined if joined <= MAX else a


def postage(w):
    if not w:
        return 0
    return 5 + 2 * ((max(0, w - 500) + 249) // 250)


GRADERS = {
    "billing": lambda s: (s // 60 + int(bool(s % 60))) * 4,
    "percent": lambda n: n * 17 // 100 + int(n * 17 % 100 >= 50),
    "overlap": lambda a, b, c, d: max(0, min(b, d) - max(a, c)),
    "align": lambda n: ((n + 15) & ~15) & MAX,
    "ratio": ratio,
    "ring": lambda a, b: (b - a) % 1000,
    "postage": postage,
    "channel": lambda n: min(255, round(n / 257)),
    "leap": lambda y: any([y % 400 == 0, y % 4 == 0 and y % 100 != 0]),
    "triangle": triangle,
    "majority": lambda y, n, a: y > 0 and y >= 2 * (n + a),
    "window": window,
    "version": lambda a, b, c: (2, 8, 4) <= (a, b, c) < (4, 0, 0),
    "threshold": lambda f, s: f < s and (s - f) * 100 >= 15 * s,
    "rectangle": lambda w, h: 1 <= w * h <= 1000000,
    "access": lambda o, w, f, r: False if r else o if f else (o or w),
    "digit": digit,
    "quote": lambda q, e, b: q ^ (not e and b == 34),
    "crlf": lambda s, b: 2 if s == 2 or (s, b) == (1, 10) else int(b == 13),
    "byte_pair": lambda a, b: int.from_bytes(bytes([a, b]), "big") if max(a, b) < 256 else 65536,
    "decimal_step": decimal_step,
    "utf_lead": continuation,
    "traffic": lambda p, e: 0 if e or p >= 3 else p + 1,
    "odd_parity": lambda p, b: (p, not p)[b] if b < 2 else False,
    "shipping": lambda s, r, m: 11 - 4 * (not r) - 7 * (m and s >= 60),
    "role": lambda a, s, g: a if g else (s or a),
    "ledger": lambda b, c, f: b if f else min(1000000, b + c),
    "weekday": lambda d, h, o: d in range(1, 8) and (o or (d <= 5 and not h)),
    "plan": lambda p, s, a: not a and (s <= 3 or (p and s <= 25)),
    "shift": lambda i, d, lock: i if lock else ((i % 24) + (d % 24)) % 24,
    "interval": lambda n, w, e: e if w == 0 else n >= w,
    "shipping_tier": lambda n, e: (0 if n == 0 else 8 if n > 5 else 3) * (1 + int(e and n < 50)),
    "retryable": lambda s: s in {408, 429} or s in range(500, 600),
    "trim": lambda n, left, r: n - min(n, left + r),
    "passmark": lambda e, p: p != 0 and e <= p and 5 * e >= 3 * p,
    "compact": lambda n: max(1, (n.bit_length() + 6) // 7),
    "deadline": lambda n, s, d: n >= s and n - s >= d,
    "snap": lambda n: min(4294967290, (n // 10 + int(n % 10 > 5)) * 10),
    "prefix_size": lambda p, h, limit: 0 < h <= limit and p <= limit - h,
    "hot": lambda old, t: t > 60 if old else t >= 80,
}


def catalog():
    return json.loads(Path(__file__).with_name("pilot.json").read_text())


def definition(item):
    return sketch((item[0], item[2], item[3]))


def vectors(item):
    d = definition(item)
    rng = random.Random(3017)
    special = [
        1,
        2,
        3,
        4,
        5,
        7,
        8,
        9,
        10,
        13,
        16,
        17,
        20,
        23,
        24,
        25,
        34,
        48,
        50,
        57,
        60,
        65,
        70,
        80,
        97,
        102,
        127,
        128,
        194,
        223,
        224,
        239,
        240,
        244,
        255,
        256,
        257,
        400,
        408,
        429,
        500,
        599,
        600,
        750,
        1000,
        1900,
        2000,
        65535,
        10**6,
        429496729,
        2**31,
        MAX - 15,
        MAX - 5,
        MAX,
    ]
    special += [2**i for i in [7, 14, 21, 28]]
    edges = sorted({n + k for n in special for k in (-1, 0, 1) if 0 <= n + k <= MAX})
    sides = [0, 1, 2, 3, 4, 7, 8, 9, 23, 24, 60, 80, 1000, 2**31, MAX - 1, MAX]
    numeric = sum(t == "u32" for t in d.types)
    if numeric < 2:
        sides = sorted(set(edges + list(range(0, 512))))
    elif numeric > 2:
        sides = [0, 1, 2, 3, 4, 8, 23, MAX]
    values = set(itertools.product(*[sides if t == "u32" else [True, False] for t in d.types]))
    for k in range(1024):
        values.add(
            tuple(
                (rng.choice(edges) if k < 768 else rng.getrandbits(32))
                if ty == "u32"
                else bool(rng.getrandbits(1))
                for ty in d.types
            )
        )
    # Add closely spaced numbers, rare trigger values and joint overflow boundaries.
    for n in edges:
        for delta in (0, 1, 3):
            values.add(
                tuple(
                    min(MAX, n + i * delta) if t == "u32" else bool(delta % 2)
                    for i, t in enumerate(d.types)
                )
            )
    targeted = {
        "threshold": [(85, 100), (86, 100), (84, 100), (17, 20)],
        "majority": [(2, 1, 0), (6, 2, 1), (4, 1, 2)],
        "decimal_step": [(429496729, i) for i in range(11)],
        "rectangle": [(1000, 1000), (1001, 1000), (1, 1000000), (0, 1), (MAX, MAX)],
        "version": [(2, 8, i) for i in (0, 3, 4, 5, MAX)],
        "passmark": [(60, 100), (3, 5), (30, 50), (5, 4)],
        "crlf": [(i, j) for i in (0, 1, 2, 3, MAX) for j in (10, 13, 255)],
        "window": [(h, a, b) for h in range(24) for a, b in [(4, 9), (20, 7), (0, 0)]],
    }
    values.update(targeted.get(item[0], []))
    return sorted(values)
