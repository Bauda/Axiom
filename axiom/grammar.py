"""Generate a finite, typed subset of compact edits for llama.cpp GBNF."""

import json

from .core import ARITH, BOUNDS, ORDER, Fault


def positive_literals(maximum: int):
    digits = str(maximum)
    chunks = []
    if len(digits) > 1:
        chunks.append("[1-9]" + (f"[0-9]{{0,{len(digits) - 2}}}" if len(digits) > 2 else ""))
    for i, c in enumerate(digits):
        begin = 0 if i else 1
        end = int(c) - 1
        if begin > end:
            continue
        lead = json.dumps(digits[:i]) + " " if i else ""
        part = f"[{begin}-{end}]" if end > begin else f"[{begin}]"
        n = len(digits) - i - 1
        tail = f" [0-9]{{{n}}}" if n else ""
        chunks.append(lead + part + tail)
    chunks.append(json.dumps(digits))
    return " | ".join(chunks)


def alternatives(words):
    return " | ".join(json.dumps(t) for t in words)


def gbnf(d, depth=5):
    if not 0 <= depth <= 5:
        raise Fault("limit", resource="grammar depth")
    numbers = set((*d.types, d.ret)) - {"bool"}
    if len(numbers) > 1:
        raise Fault("grammar_types", expected="one machine integer type plus bool")
    num = next(iter(numbers), "u32")
    lo, hi = BOUNDS[num]
    arithmetic = alternatives(ARITH)
    comparisons = alternatives((*ORDER, "eq", "ne"))
    num_leaf = ['"0"', positive_literals(hi)]
    if lo < 0:
        num_leaf.append(f'"-" ({positive_literals(-lo)})')
    num_leaf.extend(json.dumps(n) for n, t in d.params if t == num)
    bool_leaf = alternatives(["true", "false", *(n for n, t in d.params if t == "bool")])
    root = "b" if d.ret == "bool" else "n"
    rules = [f"root ::= {root}{depth}", f"n0 ::= {' | '.join(num_leaf)}", f"b0 ::= {bool_leaf}"]
    for i in range(1, depth + 1):
        a, b = f"n{i - 1}", f"b{i - 1}"
        rules.append(f'n{i} ::= n0 | ({arithmetic}) " " {a} " " {a} | "if " {b} " " {a} " " {a}')
        rules.append(
            f'b{i} ::= b0 | "not " {b} | ("and" | "or" | "eq" | "ne") " " {b} " " {b} | ({comparisons}) " " {a} " " {a} | "if " {b} " " {b} " " {b}'
        )
    return "\n".join(rules) + "\n"
