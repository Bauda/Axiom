"""The offline, installed entry point for agents."""

from . import VERSION
from .core import ARITY, BOUNDS

EXAMPLE = "def clamp x:u32 -> u32 effects pure post le result 10 body min x 10"


def start():
    return {
        "version": VERSION,
        "example": EXAMPLE,
        "commands": [
            "Save example as clamp.ax",
            "axc check clamp.ax --json",
            "axc run clamp.ax 42 --json",
            "axc verify clamp.ax --json",
            "axc build clamp.ax -o clamp.exe --json",
        ],
        "result": 10,
        "syntax": "def NAME [NAME:TYPE ...] -> TYPE effects pure [pre BOOL] [post BOOL] body EXPR",
        "expressions": "Prefix, fixed arity. Use true, false, decimal integers, parameter names or ?. Only post sees result. int widens in contracts only.",
        "arities": ARITY,
        "types": {"bool": ["false", "true"], **BOUNDS},
        "limits": "check checks structure and types. run checks one input. Neither proves a contract.",
    }
