"""Shared total operations and signatures for the fresh draft pilot."""

from ..rewire.corpus import Api, fields

ADD = Api(
    "combine",
    "x y",
    "sum, capped at 255",
    "if gt x sub 255 y 255 add x y",
    "min(255,x+y)",
    "x.saturating_add(y)",
)
SUB = Api(
    "remove",
    "amount cut",
    "subtract cut from amount, stopping at zero",
    "if gt amount cut sub amount cut 0",
    "max(0,amount-cut)",
    "amount.saturating_sub(cut)",
)
MIN = Api("lower", "x y", "smaller of the two", "min x y", "min(x,y)", "x.min(y)")
MAX = Api("higher", "x y", "larger of the two", "max x y", "max(x,y)", "x.max(y)")
PICK = Api(
    "pick",
    "flag:bool yes no",
    "yes if flag, no otherwise",
    "if flag yes no",
    "yes if flag else no",
    "if flag {yes} else {no}",
)
ONLY = Api(
    "only",
    "x active:bool",
    "x when active, otherwise zero",
    "if active x 0",
    "x if active else 0",
    "if active {x} else {0}",
)
BOTH = Api("both", "x:bool y:bool", "both true", "and x y", "x and y", "x && y", "bool")
EITHER = Api("either", "x:bool y:bool", "one or both true", "or x y", "x or y", "x || y", "bool")
UNLESS = Api(
    "unless",
    "x:bool veto:bool",
    "x is true and veto is false",
    "and x not veto",
    "x and not veto",
    "x && !veto",
    "bool",
)
MORE = Api("above", "x y", "x strictly larger than y", "gt x y", "x>y", "x>y", "bool")
SAME = Api("same", "x y", "the two numbers are equal", "eq x y", "x==y", "x==y", "bool")
ZERO = Api("empty", "x", "x is zero", "eq x 0", "x==0", "x==0", "bool")


def document(app):
    t = app.document()
    if any(v.pre != "true" or v.post != "true" for v in app.api):
        raise ValueError("use total functions with open postconditions")
    signatures = {v.name: [[ty for _, ty in fields(v.args)], v.ret] for v in app.api}
    if len(signatures) != len(app.api):
        raise ValueError("duplicate operations")
    return {**t, "signatures": signatures}


def applications():
    from .commerce import COMMERCE
    from .display import DISPLAY
    from .schedule import SCHEDULE
    from .state import STATE
    from .transform import TRANSFORMS

    return COMMERCE + SCHEDULE + TRANSFORMS + STATE + DISPLAY
