"""Fixed service calculations, paired with four versions of each component library."""

import itertools
from dataclasses import dataclass, replace

from axiom.core import TRUE
from axiom.parse import parse, parse_expr

TARGET = "billing.compute"
CONDITIONS = ("plain", "restricted", "partial", "crowded")


@dataclass(frozen=True)
class Case:
    name: str
    params: str
    ret: str
    pre: str
    post: str
    api: tuple
    domain: tuple
    oracle: object

    def draft(self, condition):
        if condition not in CONDITIONS:
            raise ValueError(condition)
        header = f"{self.params} -> {self.ret} effects pure pre {self.pre} post {self.post}"
        goal = "def compute " + header + " body ?"
        signature = parse(goal)
        bindings = {
            TARGET: goal,
            "app.quote": dict(
                signature="def quote " + header,
                let=[["answer", TARGET, *signature.names]],
                body="answer",
            ),
        }
        leaves = [parse(src) for src in self.api]
        for d in leaves:
            bindings["lib." + d.name] = d.source()
        start = leaves[0]
        if condition == "restricted":
            name, ty = start.params[0]
            assert ty != "bool"
            restriction = parse_expr(
                f"and {start.pre.text(start.names)} ne {name} 13", start.params, "bool"
            )
            bindings["alt.restricted"] = replace(start, name="restricted", pre=restriction).source()
        if condition in ("partial", "crowded"):
            bindings["alt.partial"] = replace(start, name="partial", post=TRUE).source()
        if condition == "crowded":
            bindings.update({f"aux.{d.name}": d.source() for d in distractors(start.params[0][1])})
        return {"format": 1, "entry": "app.quote", "bindings": bindings}

    def table(self):
        return [
            (args, self.oracle(*args))
            for args in itertools.product(*self.domain)
            if self.oracle(*args) is not None
        ]


def api(name, args, ty, body, pre="true", post=None):
    if post is None:
        post = "eq result " + body
    return f"def {name} {args} -> {ty} effects pure pre {pre} post {post} body {body}"


def unary(name, body, pre="true", post=None):
    return api(name, "x:u8", "u8", body, pre, post)


def distractors(ty):
    # Existing utility forms. Vary their argument names, behavior and guarantees.
    forms = [
        ("copy", "x", "true"),
        ("first", "min x 9", "le result 9"),
        ("bucket", "div x 2", "le result x" if ty != "i64" else "true"),
        ("later", "max x 7", "ge result 7"),
        ("units", "mod x 8", "lt result 8"),
        ("index", "mod x 5", "lt result 5"),
        ("prefix", "div x 10", "true"),
        ("wide", "min x 65", "le result 65"),
    ]
    for name, body, post in forms:
        yield parse(api(name, "x:" + ty, ty, body, post=post))


BYTE = (range(256),)
SUM = api("combine", "x:u8 y:u8", "u8", "add x y", "le y sub 255 x")
DIFF = api("difference", "x:u8 y:u8", "u8", "sub x y", "ge x y")
DOUBLE = unary("twice", "mul x 2", "le x 127")
CASES = (
    Case(
        "binding",
        "x:u8",
        "u8",
        "true",
        "eq int result add div add int x 1 2 2",
        (unary("leaves", "add div x 2 mod x 2"), unary("covers", "add x 2", "le x 253")),
        BYTE,
        lambda x: (x + 1) // 2 + 2,
    ),
    Case(
        "intervals",
        "x:u8",
        "u8",
        "true",
        "eq result min 18 max 2 div x 5",
        (unary("slots", "div x 5"), unary("minimum", "max 2 x"), unary("maximum", "min 18 x")),
        BYTE,
        lambda x: max(2, min(18, x // 5)),
    ),
    Case(
        "fee",
        "x:u8",
        "u8",
        "le x 180",
        "eq int result add int x div int x 4",
        (unary("surcharge", "div x 4"), SUM),
        (range(181),),
        lambda x: x + x // 4,
    ),
    Case(
        "rebate",
        "price:u8 rebate:u8",
        "u8",
        "and le price 15 le rebate price",
        "eq result max 3 sub price rebate",
        (DIFF, unary("floor_price", "max x 3")),
        (range(16), range(16)),
        lambda p, r: max(p - r, 3) if r <= p else None,
    ),
    Case(
        "distance",
        "p:u8 q:u8",
        "u8",
        "and le p 15 le q 15",
        "eq result if ge p q sub p q sub q p",
        (
            api("higher", "a:u8 b:u8", "u8", "max a b"),
            api("lower", "a:u8 b:u8", "u8", "min a b"),
            DIFF,
        ),
        (range(16), range(16)),
        lambda x, y: abs(x - y),
    ),
    Case(
        "allowance",
        "a:u8 b:u8 cap:u8",
        "u8",
        "and le a 15 and le b 7 le cap 7",
        "eq result min cap add a b",
        (SUM, api("smaller", "p:u8 q:u8", "u8", "min p q")),
        (range(16), range(8), range(8)),
        lambda a, b, c: min(c, a + b),
    ),
    Case(
        "bonus",
        "x:u8",
        "bool",
        "true",
        "eq result and gt x 0 eq mod x 3 0",
        (
            unary("remainder", "mod x 3"),
            api("zero", "x:u8", "bool", "eq x 0"),
            api("positive", "x:u8", "bool", "gt x 0"),
            api("both", "x:bool y:bool", "bool", "and x y"),
        ),
        BYTE,
        lambda x: bool(x and x % 3 == 0),
    ),
    Case(
        "duos",
        "x:u8",
        "u8",
        "true",
        "eq int result div add int x 1 2",
        (unary("half", "div x 2"), unary("leftover", "mod x 2"), SUM),
        BYTE,
        lambda x: len(range(0, x, 2)),
    ),
    Case(
        "inclusive",
        "start:u8 stop:u8",
        "u8",
        "and le start stop le stop 31",
        "eq int result sub add int stop 1 int start",
        (DIFF, unary("extra", "add x 1", "lt x 255")),
        (range(32), range(32)),
        lambda x, y: y - x + 1 if y >= x else None,
    ),
    Case(
        "gauge",
        "x:i64",
        "i64",
        "and ge x -15 le x 15",
        "eq int result min 45 mul 2 add int x 15",
        (
            api("raise_zero", "v:i64", "i64", "add v 15", "and ge v -15 le v 15"),
            api("scale", "v:i64", "i64", "mul v 2", "and ge v 0 le v 30"),
            api("ceiling", "v:i64", "i64", "min v 45"),
        ),
        (range(-15, 16),),
        lambda n: min(45, 30 + 2 * n),
    ),
    Case(
        "flags",
        "x:u8",
        "u8",
        "true",
        "eq result bxor shr band x 12 2 3",
        (unary("mask", "band x 12"), unary("down", "shr x 2"), unary("invert", "bxor x 3")),
        BYTE,
        lambda x: 3 - (x // 4 % 4),
    ),
    Case(
        "packing",
        "x:u8 spare:bool",
        "u8",
        "le x 15",
        "eq int result mul 2 add int x if spare 1 0",
        (api("reserve", "v:u8 flag:bool", "u8", "if flag add v 1 v", "le v 15"), DOUBLE),
        (range(16), (False, True)),
        lambda n, extra: (n + int(extra)) * 2,
    ),
)
