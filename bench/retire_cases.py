"""Small dependency migrations with two independently specified boundary functions."""

import itertools
from dataclasses import dataclass

LEGACY = "retired"
LIBRARY = "current"
DESTINATION = "compat"
ENTRY = "screen.preview"
LAYOUTS = ("named", "permuted")
BYTE = tuple((x,) for x in range(256))
FLAGS = tuple(itertools.product(range(256), (False, True)))
PAIRS = tuple(itertools.product(range(256), repeat=2))
NIBBLES = tuple(itertools.product(range(16), repeat=2))
NIBBLE_INPUT = "and le x 15 le y 15"
SIGNED = tuple((x,) for x in range(-2048, 2049))
U32 = tuple(
    (x,)
    for x in sorted(
        set(range(0, 10001, 97))
        | {
            0,
            1,
            9,
            10,
            127,
            128,
            232,
            233,
            235,
            236,
            237,
            238,
            249,
            250,
            251,
            255,
            256,
            999,
            1000,
            1001,
            499999,
            500000,
            500001,
            2**31,
            2**32 - 1,
        }
    )
)


@dataclass(frozen=True)
class Api:
    name: str
    args: str
    body: str
    ret: str = "u8"
    pre: str = "true"
    post: str = "true"
    steps: tuple = ()


def unary(name, body, *, pre="true", post="true", ty="u8"):
    return Api(name, "v:" + ty, body, ty, pre, post)


def test(name, body):
    return Api(name, "v:u8", body, "bool")


def binary(name, body, *, pre="true", post="true"):
    return Api(name, "a:u8 b:u8", body, "u8", pre, post)


def logic(name, body):
    return Api(name, "a:bool b:bool", body, "bool")


@dataclass(frozen=True)
class Endpoint:
    name: str
    body: str
    ret: str = "u8"
    post: str = "true"


@dataclass(frozen=True)
class Case:
    name: str
    params: str
    first: Endpoint
    second: Endpoint
    api: tuple
    # Used only by the external check, never during migration.
    oracle: object
    domain: tuple = BYTE
    pre: str = "true"
    separated: bool = False
    helper: bool = False

    def header(self, name, ret, post="true"):
        return f"def {name} {self.params} -> {ret} effects pure pre {self.pre} post {post}"

    def document(self, layout):
        if layout not in LAYOUTS:
            raise ValueError("library layout")
        items = {}
        args = [p.split(":")[0] for p in self.params.split()]
        for n, endpoint in enumerate((self.first, self.second)):
            key = endpoint.name
            header = self.header(key, endpoint.ret, endpoint.post)
            if n == 0 and self.helper:
                internal = self.header("impl", endpoint.ret, endpoint.post)
                items["retired.private.impl"] = internal + " body " + endpoint.body
                items["retired." + key] = dict(
                    signature=header, let=[["r", "retired.private.impl", *args]], body="r"
                )
            else:
                items["retired." + key] = header + " body " + endpoint.body
        names = sorted(api.name for api in self.api)
        rename = dict(zip(names, names if layout == "named" else names[::-1], strict=True))
        if len(rename) != len(self.api):
            raise ValueError("duplicate library member")
        for api in self.api:
            name = rename[api.name]
            key = LIBRARY + "." + name
            header = (
                f"def {name} {api.args} -> {api.ret} effects pure pre {api.pre} post {api.post}"
            )
            if api.steps:
                items[key] = dict(
                    signature=header,
                    let=[[local, LIBRARY + "." + rename[fn], *xs] for local, fn, *xs in api.steps],
                    body=api.body,
                )
            else:
                items[key] = header + " body " + api.body

        one = LEGACY + "." + self.first.name
        two = LEGACY + "." + self.second.name
        steps = [["p", one, *args], ["q", one, *args]]
        expr = "p"
        if not self.separated:
            steps.append(["s", two, *args])
            if self.first.ret == "bool":
                expr = "or p s"
            elif self.second.ret == "bool":
                expr = "if s p 0"
            else:
                expr = "max p s"
        items[ENTRY] = dict(signature=self.header("preview", self.first.ret), let=steps, body=expr)
        items["history.export"] = dict(
            signature=self.header("export", self.second.ret),
            let=[["prior", two, *args]],
            body="prior",
        )
        return dict(format=1, entry=ENTRY, bindings=items)

    def tables(self, namespace):
        pairs = [(xs, self.oracle(*xs)) for xs in self.domain]
        first = [(xs, a) for xs, (a, _) in pairs]
        second = [(xs, b) for xs, (_, b) in pairs]

        def preview(a, b):
            if self.separated:
                return a
            if type(a) is bool:
                return a or b
            if type(b) is bool:
                return a if b else 0
            return max(a, b)

        return {
            namespace + "." + self.first.name: first,
            namespace + "." + self.second.name: second,
            ENTRY: [(xs, preview(*ab)) for xs, ab in pairs],
            "history.export": second,
        }


CASES = (
    Case(
        "tariff",
        "x:u8",
        Endpoint("counter", "min x 180", post="le result 200"),
        Endpoint("locker", "min x 195", post="le result 200"),
        (
            unary("desk", "if ge v 180 180 v", post="le result 200"),
            unary("pickup", "if gt v 195 195 v", post="le result 200"),
            unary("archive", "min v 179", post="le result 200"),
            unary("seasonal", "min v 160", post="le result 200"),
        ),
        lambda x: (min(x, 180), min(x, 195)),
        helper=True,
    ),
    Case(
        "status",
        "x:u8",
        Endpoint("active", "and ge x 2 lt x 7", "bool"),
        Endpoint("unset", "or eq x 0 eq x 255", "bool"),
        (
            test("empty", "or eq v 0 eq v 254"),
            test("live", "and lt v 7 gt v 1"),
            test("missing", "or eq v 255 eq v 0"),
            test("queued", "and gt v 0 le v 7"),
        ),
        lambda x: (x in range(2, 7), x in (0, 255)),
        separated=True,
    ),
    Case(
        "balance",
        "x:u8 y:u8",
        Endpoint("unfilled", "if gt x y sub x y 0"),
        Endpoint("oversupply", "if gt y x sub y x 0"),
        (
            binary("remaining", "sub max b a a"),
            binary("overlap", "min a b"),
            binary("span", "sub max a b min a b"),
        ),
        lambda x, y: (max(0, x - y), max(0, y - x)),
        PAIRS,
        helper=True,
    ),
    Case(
        "nibbles",
        "x:u8 y:u8",
        Endpoint("version", "add mul x 16 y"),
        Endpoint("swapped", "add x mul y 16"),
        (
            binary("pair", "add b mul a 16", pre="and le a 15 le b 15"),
            binary("plane", "add b mul a 15", pre="and le a 15 le b 15"),
            unary("low", "mod v 16"),
        ),
        lambda x, y: (16 * x + y, 16 * y + x),
        NIBBLES,
        NIBBLE_INPUT,
        separated=True,
    ),
    Case(
        "meter",
        "x:u32",
        Endpoint("meters", "min x 500000", "u32"),
        Endpoint("zone", "add div x 1000 1", "u32"),
        (
            unary("bound", "min 500000 v", ty="u32"),
            unary("pages", "add 1 div v 1000", ty="u32"),
            unary("yard", "min 500001 v", ty="u32"),
            unary("floor", "div v 1000", ty="u32"),
        ),
        lambda x: (min(x, 500000), x // 1000 + 1),
        U32,
    ),
    Case(
        "postage",
        "x:u8",
        Endpoint("pouch", "add min x 180 15"),
        Endpoint("carton", "add min x 200 32"),
        (
            unary("light", "min v 180", post="le result 220"),
            unary("freight", "min v 200", post="le result 220"),
            unary("regular", "min v 181", post="le result 220"),
            unary("seal", "add v 15", pre="le v 220"),
            unary("crate", "add v 32", pre="le v 220"),
        ),
        lambda x: (min(x, 180) + 15, min(x, 200) + 32),
        helper=True,
    ),
    Case(
        "caption",
        "x:u8",
        Endpoint("title", "if gt x 18 108 mul x 6", post="le result 192"),
        Endpoint("badge", "if lt x 9 mul x 6 54", post="le result 192"),
        (
            unary("short", "min v 9", post="le result 32"),
            unary("wide", "min v 18", post="le result 32"),
            unary("fit", "min v 18"),
            unary("width", "mul v 6", pre="le v 32", post="le result 192"),
            unary("narrow", "mul v 4", pre="le v 32", post="le result 128"),
        ),
        lambda x: (6 * min(x, 18), 6 * min(x, 9)),
        separated=True,
    ),
    Case(
        "audience",
        "x:u8 shown:bool",
        Endpoint("junior", "and shown ge x 14", "bool"),
        Endpoint("adult", "and not shown ge x 21", "bool"),
        (
            test("teen", "ge v 14"),
            test("senior", "gt v 20"),
            test("minor", "ge v 16"),
            logic("both", "and a b"),
            Api("flip", "flag:bool", "not flag", "bool"),
        ),
        lambda x, shown: (shown and x >= 14, not shown and x >= 21),
        FLAGS,
    ),
    Case(
        "palette",
        "x:u8",
        Endpoint("red", "mul div x 16 17"),
        Endpoint("green", "mul mod x 16 17"),
        (
            unary("top", "div v 16", post="le result 15"),
            unary("bottom", "mod v 16", post="le result 15"),
            unary("expand", "mul v 17", pre="le v 15"),
            unary("shade", "mul v 16", pre="le v 15"),
        ),
        lambda x: (17 * (x >> 4), 17 * (x & 15)),
        helper=True,
    ),
    Case(
        "clock",
        "x:u8",
        Endpoint("east", "mod add mod x 24 3 24", post="lt result 24"),
        Endpoint("west", "mod add mod x 24 19 24", post="lt result 24"),
        (
            unary("hour", "mod v 24", post="lt result 24"),
            unary("early", "if ge v 21 sub v 21 add v 3", pre="lt v 24", post="lt result 24"),
            unary("late", "if lt v 5 add v 19 sub v 5", pre="lt v 24", post="lt result 24"),
            unary("tomorrow", "mod add v 1 24", pre="lt v 24", post="lt result 24"),
        ),
        lambda x: ((x + 3) % 24, (x - 5) % 24),
        separated=True,
    ),
    Case(
        "stripes",
        "x:u8",
        Endpoint("dark", "eq mod div x 8 2 1", "bool"),
        Endpoint("line", "eq mod x 8 0", "bool"),
        (
            unary("block", "div v 8"),
            unary("inside", "mod v 8"),
            test("odd", "ne mod v 2 0"),
            test("base", "eq v 0"),
            test("tail", "eq v 7"),
        ),
        lambda x: (bool((x // 8) & 1), x % 8 == 0),
    ),
    Case(
        "floorplan",
        "x:u8 y:u8",
        Endpoint("span", "min sub max x y min x y 100"),
        Endpoint("close", "lt sub max x y min x y 8", "bool"),
        (
            binary("distance", "if ge a b sub a b sub b a"),
            unary("bound", "min v 100"),
            test("short", "le v 7"),
            test("touch", "le v 8"),
        ),
        lambda x, y: (min(100, abs(x - y)), abs(x - y) < 8),
        PAIRS,
        helper=True,
    ),
    Case(
        "probe",
        "x:u32",
        Endpoint("display", "div add min x 250 3 4", "u32"),
        Endpoint("warn", "ge div add min x 250 3 4 60", "bool"),
        (
            unary("stop", "min 250 v", ty="u32", post="le result 250"),
            unary("quarter", "if eq v 0 0 add 1 div sub v 1 4", ty="u32", pre="le v 250"),
            Api("critical", "v:u32", "ge v 60", "bool"),
            Api("attention", "v:u32", "ge v 59", "bool"),
        ),
        lambda x: ((min(x, 250) + 3) // 4, min(x, 250) > 236),
        U32,
        separated=True,
    ),
    Case(
        "frame",
        "x:u8 y:u8",
        Endpoint("left", "add min x y 5"),
        Endpoint("right", "add max x y 5"),
        (
            binary("start", "min a b", pre="and le a 127 le b 127", post="le result 127"),
            binary("end", "max a b", pre="and le a 127 le b 127", post="le result 127"),
            unary("pad", "add v 5", pre="le v 127"),
            unary("legacy_pad", "add v 4", pre="le v 127"),
        ),
        lambda x, y: (5 + min(x, y), 5 + max(x, y)),
        tuple((x, y) for x, y in PAIRS if max(x, y) <= 127),
        "and le x 127 le y 127",
    ),
    Case(
        "refund",
        "x:u8 enabled:bool",
        Endpoint("price", "if enabled 0 add div x 4 2"),
        Endpoint("review", "and enabled gt x 15", "bool"),
        (
            Api("cancel", "amount:u8 flag:bool", "if flag 0 amount"),
            unary("tariff", "add 2 div v 4"),
            test("big", "ge v 16"),
            test("bulk", "ge v 20"),
            logic("combined", "and b a"),
        ),
        lambda x, e: (0 if e else 2 + x // 4, e and x > 15),
        FLAGS,
        helper=True,
    ),
    Case(
        "cursor",
        "x:u8",
        Endpoint("pixel", "add mul add min x 80 3 2 5"),
        Endpoint("compact", "add mul add min x 72 3 2 5"),
        (
            unary("extent", "min v 80", post="le result 80"),
            unary("tight", "min v 72", post="le result 80"),
            unary("indent", "add v 3", pre="le v 80", post="le result 83"),
            unary("scale", "mul v 2", pre="le v 83", post="le result 166"),
            unary("margin", "add v 5", pre="le v 166"),
        ),
        lambda x: (11 + min(x, 80) * 2, 11 + min(x, 72) * 2),
        separated=True,
    ),
    Case(
        "repack",
        "x:u8",
        Endpoint("reverse", "add mul mod x 16 16 div x 16"),
        Endpoint("negative", "add mul sub 15 mod x 16 16 div x 16"),
        (
            unary("least", "mod v 16", post="le result 15"),
            unary("most", "div v 16", post="le result 15"),
            unary("complement", "sub 15 v", pre="le v 15", post="le result 15"),
            binary("join", "add mul a 16 b", pre="and le a 15 le b 15"),
        ),
        lambda x: (((x & 15) << 4) | (x >> 4), (((~x) & 15) << 4) | (x >> 4)),
        helper=True,
    ),
    Case(
        "gate",
        "x:u8 enabled:bool",
        Endpoint("open", "and enabled and ge x 8 lt x 19", "bool"),
        Endpoint("closed", "and enabled or lt x 8 ge x 19", "bool"),
        (
            test("morning", "ge v 8"),
            test("evening", "lt v 19"),
            test("late", "lt v 20"),
            logic("both", "and a b"),
            Api("negate", "v:bool", "not v", "bool"),
        ),
        lambda x, e: (e and 8 <= x < 19, e and (x < 8 or x >= 19)),
        FLAGS,
        separated=True,
    ),
    Case(
        "tiles",
        "x:u8 y:u8",
        Endpoint("adjacent", "le sub max div x 8 div y 8 min div x 8 div y 8 1", "bool"),
        Endpoint("overlap", "eq div x 8 div y 8", "bool"),
        (
            unary("block", "div v 8"),
            binary("gap", "if ge a b sub a b sub b a"),
            test("near", "lt v 2"),
            test("same", "eq v 0"),
            Api("bucket", "v:u8", "cell", steps=(("cell", "block", "v"),)),
        ),
        lambda x, y: (abs((x >> 3) - (y >> 3)) <= 1, x // 8 == y // 8),
        PAIRS,
    ),
    Case(
        "exposure",
        "x:i64",
        Endpoint("bar", "div add min max x -100 100 100 10", "i64"),
        Endpoint("middle", "eq div add min max x -100 100 100 10 10", "bool"),
        (
            unary("floor", "max v -100", ty="i64", post="ge result -100"),
            unary(
                "ceiling",
                "min v 100",
                ty="i64",
                post="and ge result -100 le result 100",
                pre="ge v -100",
            ),
            unary(
                "shift",
                "add v 100",
                ty="i64",
                pre="and ge v -100 le v 100",
                post="and ge result 0 le result 200",
            ),
            unary("decimal", "div v 10", ty="i64", pre="and ge v 0 le v 200"),
            Api("center", "v:i64", "eq v 10", "bool"),
        ),
        lambda x: (min(max(0, x + 100), 200) // 10, 0 <= x < 10),
        SIGNED,
        "and ge x -2048 le x 2048",
        helper=True,
    ),
)
