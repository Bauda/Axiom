"""The offline, installed entry point for agents."""

from . import VERSION
from .core import ARITY, BOUNDS

EXAMPLE = "def clamp x:u32 -> u32 effects pure post le result 10 body min x 10"


def start():
    return {
        "version": VERSION,
        "docs": 'axc docs search "safe integer arithmetic", get arithmetic.add, error overflow, index --type u32, changes --since 0.1.0.dev1 --budget 16384 or check. Use --budget N for ASCII bytes. Follow next with --offset. Sessions accept {"op":"docs","action":"get","query":"recipe.change"}.',
        "example": EXAMPLE,
        "commands": [
            "Save example as clamp.ax",
            "axc check clamp.ax --json",
            'axc put clamp.ax --math "return min(x, 10)" --json',
            "axc run clamp.ax 42 --json",
            "axc verify clamp.ax --json",
            "axc build clamp.ax -o clamp.exe --json",
        ],
        "modules": "Use axc docs get language.module for a closed graph of verified calls. axc module verify FILE checks every binding.",
        "guide": 'With one editable binding, begin then send {"op":"guide","ref":"REF"}. Show display to the model. Return its command in text with the latest ref. Repeat until terminal.',
        "session": 'Use axc protocol --json for the request schema. axc session DB --edit NAME accepts one JSON object per line. Begin with {"op":"begin"}, use the returned ref for context and patch, then verify and commit.',
        "workspace": "Owner only. axc store init DB, then axc store add DB 0 clamp clamp.ax. Inspect with axc store show DB clamp. Audit using axc store audit DB.",
        "result": 10,
        "syntax": "def NAME [NAME:TYPE ...] -> TYPE effects pure [pre BOOL] [post BOOL] body EXPR",
        "expressions": "Prefix, fixed arity. Use true, false, decimal integers, parameter names or ?. Only post sees result. int widens in contracts only.",
        "arities": ARITY,
        "types": {"bool": ["false", "true"], **BOUNDS},
        "edit": "put FILE --math EXPR translates a Python-style integer expression under two proofs. The returned source preserves the signature and contracts. --infix uses machine arithmetic. --prefix accepts core syntax. No files are modified.",
        "solve": "For body ? use axc solve FILE --json. Add --preserve OLD before --json to keep every prior output satisfying the new postcondition. Ambiguous changes need a stronger rule.",
        "function": "put FILE --function TEXT accepts local assignments, if and return. With --delta the extra name previous gives the verified old answer, and falling through keeps it. Use - for TEXT to read stdin.",
        "limits": "check checks structure and types. run checks one input. verify proves all-input safety and the written postcondition. Use the verify and native extras to prove and build.",
    }
