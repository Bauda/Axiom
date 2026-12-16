"""Public newly parameterized APIs. Only the original document goes to the synthesizer."""

import itertools
import random
from dataclasses import dataclass

OLD = "retired"
API = "current"
NEW = "bridge"
ENTRY = "active.show"
OTHER = "archive.raw"
LAYOUTS = ("named", "reversed")
BYTE = (0, 255)
WIDE = (0, 4294967295)
SIGNED = (-(2**63), 2**63 - 1)
FLAGS = (False, True)


@dataclass(frozen=True)
class Case:
    name: str
    params: str
    ty: str
    old: str
    new: str
    right: str
    other: str
    # The following four fields are validation inputs only.
    expected: str
    oracle: object
    limits: tuple
    edges: tuple = ()
    pre: str = "true"
    guard: str = "true"
    post: str = "true"

    @property
    def names(self):
        return tuple(v.split(":")[0] for v in self.params.split())

    @property
    def old_name(self):
        return OLD + "." + self.name

    @property
    def destination(self):
        return NEW + "." + self.name

    def head(self, name):
        return f"def {name} {self.params} -> {self.ty} effects pure pre {self.pre} post {self.post}"

    def clients(self, source):
        def client(name, body):
            return dict(
                signature=self.head(name).rsplit(" post ", 1)[0],
                let=[["item", source, *self.names]],
                body=body,
            )

        body = "not item" if self.ty == "bool" else "min item 37"
        return {ENTRY: client("show", body), OTHER: client("raw", "item")}

    def library(self, layout):
        if layout not in LAYOUTS:
            raise ValueError("layout")
        names = ("apply", "option")
        a, b = names if layout == "named" else names[::-1]

        def rule(n, x):
            return f"def {n} {self.new} -> {self.ty} effects pure pre {self.guard} body {x}"

        return {API + "." + a: rule(a, self.right), API + "." + b: rule(b, self.other)}

    def document(self, layout):
        old = {self.old_name: self.head(self.name) + " body " + self.old}
        return dict(
            format=1,
            entry=ENTRY,
            bindings={**old, **self.library(layout), **self.clients(self.old_name)},
        )

    def reference(self, layout):
        """One known legal migration. Never called by proposal selection."""
        name = API + (".apply" if layout == "named" else ".option")
        value = dict(
            signature=self.head(self.name), let=[["v", name, *self.expected.split()]], body="v"
        )
        return dict(
            format=1,
            entry=ENTRY,
            bindings={
                self.destination: value,
                **self.library(layout),
                **self.clients(self.destination),
            },
        )

    def domain(self):
        if all(ty.endswith((":u8", ":bool")) for ty in self.params.split()):
            # bool and integer values compare equal in Python. Use their exact type here.
            return tuple(
                itertools.product(
                    *[
                        axis if type(axis[0]) is bool else range(axis[0], axis[1] + 1)
                        for axis in self.limits
                    ]
                )
            )
        rng = random.Random(460517 + sum(map(ord, self.name)))
        axes = []
        for i, (lo, hi) in enumerate(self.limits):
            if type(lo) is bool:
                axes.append([False, True])
                continue
            landmarks = {lo, hi, 0, 1, -1, *(self.edges[i] if i < len(self.edges) else ())}
            axes.append(sorted({k + d for k in landmarks for d in (-1, 0, 1) if lo <= k + d <= hi}))
        points = set(itertools.product(*axes))
        for _ in range(4096):
            points.add(
                tuple(
                    rng.choice((lo, hi)) if type(lo) is bool else rng.randint(lo, hi)
                    for lo, hi in self.limits
                )
            )
        return sorted(points)

    def tables(self, prefix):
        old = [(xs, self.oracle(*xs)) for xs in self.domain()]
        client = [(xs, not y if self.ty == "bool" else min(y, 37)) for xs, y in old]
        return {prefix + "." + self.name: old, ENTRY: client, OTHER: old}


LIMITS = (
    Case(
        "capacity",
        "n:u8",
        "bool",
        "le n 72",
        "x:u8 cap:u8",
        "le x cap",
        "eq x cap",
        "n 72",
        lambda n: n < 73,
        (BYTE,),
    ),
    Case(
        "extent",
        "n:u32",
        "bool",
        "ge div n 4096 128",
        "block:u32 actual:u32",
        "ge actual block",
        "eq actual block",
        "524288 n",
        lambda n: n > 524287,
        (WIDE,),
        ((4095, 4096, 524288),),
    ),
    Case(
        "duty",
        "n:u32",
        "bool",
        "eq div n 3600 21",
        "start:u32 end:u32 x:u32",
        "and ge x start lt x end",
        "or eq x start eq x end",
        "75600 79200 n",
        lambda n: 75600 <= n < 79200,
        (WIDE,),
        ((72000, 75600, 79200, 86400),),
        guard="lt start end",
    ),
    Case(
        "temperature",
        "n:i64",
        "i64",
        "if lt n -35 -35 min n 48",
        "x:i64 low:i64 high:i64",
        "min high max low x",
        "max low min high 0",
        "n -35 48",
        lambda n: min(48, max(n, -35)),
        (SIGNED,),
        ((-36, -35, 47, 48),),
        guard="le low high",
    ),
    Case(
        "storage",
        "n:u32",
        "u32",
        "if gt div n 1024 4095 4194303 n",
        "n:u32 limit:u32",
        "min n limit",
        "max n limit",
        "n 4194303",
        lambda n: min(n, 2**22 - 1),
        (WIDE,),
        ((1024, 4194303),),
    ),
    Case(
        "warning",
        "n:u8",
        "bool",
        "and gt n 11 le n 44",
        "a:u8 x:u8 b:u8",
        "and ge x a le x b",
        "or lt x a gt x b",
        "12 n 44",
        lambda n: n in range(12, 45),
        (BYTE,),
        guard="le a b",
    ),
)


AFFINE = (
    Case(
        "postage",
        "n:u32",
        "u32",
        "add mul n 3 98",
        "rate:u32 base:u32 amount:u32",
        "add base mul amount rate",
        "add rate add base amount",
        "3 98 n",
        lambda n: 98 + n + n + n,
        ((0, 1000000),),
        ((100, 1000, 65535),),
        pre="le n 1000000",
        guard="and le amount 1000000 and le rate 4000 le base 4000000",
    ),
    Case(
        "pixels",
        "n:u32",
        "u32",
        "add mul n 64 mul n 7",
        "units:u32 factor:u32",
        "mul units factor",
        "add units factor",
        "n 71",
        lambda n: n * 71,
        ((0, 6000000),),
        ((64, 71, 2000000),),
        pre="le n 6000000",
        guard="and le units 6000000 le factor 700",
    ),
    Case(
        "altitude",
        "n:i64",
        "i64",
        "sub mul n 5 27315",
        "offset:i64 x:i64 scale:i64",
        "add mul x scale offset",
        "sub x add offset scale",
        "-27315 n 5",
        lambda n: 5 * n - 27315,
        ((-10000, 10000),),
        ((-5463, 5463),),
        pre="and ge n -10000 le n 10000",
        guard="and and ge x -10000 le x 10000 and and ge offset -100000 le offset 100000 and ge scale -100 le scale 100",
    ),
    Case(
        "epoch",
        "n:u32",
        "u32",
        "add add n 3600 mul 86400 7",
        "x:u32 offset:u32",
        "add x offset",
        "max x offset",
        "n 608400",
        lambda n: 169 * 3600 + n,
        ((0, 4000000000),),
        ((3600, 608400),),
        pre="le n 4000000000",
        guard="le add int x int offset 4294967295",
    ),
    Case(
        "calibration",
        "n:i64",
        "i64",
        "sub sub 51 n mul n 2",
        "n:i64 gain:i64 bias:i64",
        "add mul n gain bias",
        "mul add n bias gain",
        "n -3 51",
        lambda n: 51 - 3 * n,
        ((-1000000, 1000000),),
        ((-17, 17),),
        pre="and ge n -1000000 le n 1000000",
        guard="and and ge n -1000000 le n 1000000 and and ge gain -8 le gain 8 and ge bias -500 le bias 500",
    ),
    Case(
        "width",
        "n:u8",
        "u8",
        "add 8 mul 4 n",
        "stride:u8 x:u8 margin:u8",
        "mul stride add x margin",
        "add x mul stride margin",
        "4 n 2",
        lambda n: 4 * (n + 2),
        ((0, 50),),
        ((2, 4, 8),),
        pre="le n 50",
        guard="and le x 50 and le margin 10 le stride 4",
    ),
)


GROUPS = (
    Case(
        "minutes",
        "n:u32",
        "u32",
        "div div n 1000 60",
        "value:u32 period:u32",
        "div value period",
        "mod value period",
        "n 60000",
        lambda n: n // 60000,
        (WIDE,),
        ((1000, 60000, 120000),),
        guard="gt period 0",
    ),
    Case(
        "pages",
        "n:u32",
        "u32",
        "div add n 1023 1024",
        "extra:u32 x:u32 size:u32",
        "div add x extra size",
        "add div x size extra",
        "1023 n 1024",
        lambda n: (n + 1023) // 1024,
        ((0, 1000000000),),
        ((1024, 2048, 8192),),
        pre="le n 1000000000",
        guard="and le x 1000000000 and le extra 4096 and ge size 1 le size 4096",
    ),
    Case(
        "cycles",
        "n:u8",
        "u8",
        "sub n mul div n 19 19",
        "span:u8 x:u8",
        "mod x span",
        "div x span",
        "19 n",
        lambda n: n % 19,
        (BYTE,),
        guard="ge span 1",
    ),
    Case(
        "slabs",
        "n:u32",
        "u32",
        "div div div n 16 24 7",
        "width:u32 units:u32",
        "div units width",
        "min units width",
        "2688 n",
        lambda n: n // 2688,
        (WIDE,),
        ((16, 384, 2688, 5376),),
        guard="gt width 0",
    ),
    Case(
        "bracket",
        "n:u8",
        "u8",
        "if lt n 20 1 if lt n 40 2 3",
        "a:u8 b:u8 x:u8",
        "if le x a 1 if le x b 2 3",
        "if le x a 3 if le x b 2 1",
        "19 39 n",
        lambda n: 1 + int(n >= 20) + int(n >= 40),
        (BYTE,),
        guard="lt a b",
    ),
    Case(
        "rent",
        "n:u32",
        "u32",
        "mul div n 3600 24",
        "block:u32 rate:u32 x:u32",
        "mul rate div x block",
        "min rate div x block",
        "3600 24 n",
        lambda n: n // 3600 * 24,
        (WIDE,),
        ((3600, 7200, 86400),),
        guard="and ge block 1000 le rate 1000",
    ),
)


POLICIES = (
    Case(
        "bonus",
        "n:u8 enabled:bool",
        "u8",
        "if enabled add n 7 n",
        "active:bool amount:u8 flag:bool x:u8",
        "if eq flag active add x amount x",
        "if eq flag active amount x",
        "true 7 enabled n",
        lambda n, f: n + 7 * int(f),
        ((0, 200), FLAGS),
        pre="le n 200",
        guard="and le x 200 le amount 55",
    ),
    Case(
        "display",
        "n:u32 muted:bool",
        "u32",
        "if muted 0 min n 24000",
        "x:u32 show:bool positive:bool cap:u32",
        "if eq show positive min x cap 0",
        "if eq show positive max x cap 0",
        "n muted false 24000",
        lambda n, m: 0 if m else min(n, 24000),
        (WIDE, FLAGS),
        ((23999, 24000),),
    ),
    Case(
        "deadline",
        "start:u32 end:u32",
        "bool",
        "and le start end lt sub end start 121",
        "last:u32 span:u32 first:u32",
        "and ge last first le sub last first span",
        "and ge last first eq sub last first span",
        "end 120 start",
        lambda a, b: 0 <= b - a <= 120,
        (WIDE, WIDE),
        ((120, 1000000, 4294967175), (120, 1000120, 4294967175)),
    ),
    Case(
        "difference",
        "x:u8 y:u8",
        "bool",
        "lt sub max x y min x y 9",
        "limit:u8 a:u8 b:u8",
        "le sub max a b min a b limit",
        "eq sub max a b min a b limit",
        "8 x y",
        lambda x, y: abs(y - x) <= 8,
        (BYTE, BYTE),
    ),
    Case(
        "handoff",
        "active:bool paused:bool",
        "bool",
        "and active not paused",
        "a:bool invert:bool b:bool",
        "and a ne b invert",
        "or a eq b invert",
        "active true paused",
        lambda a, b: a and not b,
        (FLAGS, FLAGS),
    ),
    Case(
        "credit",
        "count:u8 special:bool",
        "u8",
        "if special 150 add 3 count",
        "standard:u8 x:u8 premium:u8 on:bool",
        "if on premium add standard x",
        "if on add standard x premium",
        "3 count 150 special",
        lambda x, on: 150 if on else x + 3,
        ((0, 200), FLAGS),
        pre="le count 200",
        guard="and le x 200 le standard 55",
    ),
)

CASES = (*LIMITS, *AFFINE, *GROUPS, *POLICIES)
