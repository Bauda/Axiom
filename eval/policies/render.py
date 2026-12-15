"""Equivalent, fixed actions and a separately editable predicate in conventional languages."""

from axiom.flow import names as field_names
from axiom.guard_edits import SYMBOLS, pretty


def rust_expr(expr, labels):
    op = expr.op
    if op in ("var", "lit"):
        return expr.text(labels)
    args = [rust_expr(a, labels) for a in expr.args]
    if op in ("min", "max"):
        return f"std::cmp::{op}({args[0]}, {args[1]})"
    if op == "if":
        return f"(if {args[0]} {{ {args[1]} }} else {{ {args[2]} }})"
    if op == "not":
        return f"(!{args[0]})"
    operator = {"and": "&&", "or": "||", "div": "/"}.get(op, SYMBOLS[op])
    return f"({args[0]} {operator} {args[1]})"


def program(flow, rust=False, override=None, *, driver=False):
    """Render a one-row study fixture, including all actions and the fixed fallback."""
    if (
        len(flow.tables) != 1
        or flow.tables[0].rows != 1
        or flow.text
        or flow.lets
        or len(flow.outputs) != 2
        or flow.outputs[0][1] != "u32"
        or flow.outputs[1] != flow.cells[0]
    ):
        raise ValueError("outside policy study")
    labels = field_names(flow.scope)
    ty = [t for n, t in flow.scope]
    names = field_names(flow.cells)
    render = rust_expr if rust else pretty
    if override is not None and override[0] not in {r.name for r in flow.rules[:-1]}:
        raise ValueError("unknown editable label")
    result_types = [t for _, t in flow.outputs + flow.cells]
    if rust:
        decl = ", ".join(f"{n}: {t}" for n, t in flow.scope)
        lines = [f"fn step({decl}) -> ({', '.join(result_types)}) {{"]
    else:
        lines = ["def step(" + ", ".join(labels) + "):"]
    for i, r in enumerate(flow.rules):
        updates = dict(r.writes)
        row = [render(updates[j], labels) if j in updates else n for j, n in enumerate(names)]
        if not (
            r.emits[0].op == "lit" and r.emits[1].op == "var" and r.emits[1].value == len(labels)
        ):
            raise ValueError("unexpected study output")
        answer = "(" + ", ".join([str(r.emits[0].value), row[0], *row]) + ")"
        if i == len(flow.rules) - 1:
            lines.append(f"    {answer}" if rust else f"    return {answer}")
        else:
            guard = override[1] if override and override[0] == r.name else render(r.guard, labels)
            if rust:
                lines += [f"    // {r.name}", f"    if ({guard}) {{ return {answer}; }}"]
            else:
                lines += [f"    # {r.name}", f"    if ({guard}): return {answer}"]
    if rust:
        lines += ["}"]
    if not driver:
        return "\n".join(lines)

    if rust:
        lines.insert(0, "#![forbid(unsafe_code)]")
        args = ", ".join(f"xs[{i}] == 1" if t == "bool" else f"xs[{i}]" for i, t in enumerate(ty))
        fmt = " ".join("{}" for _ in result_types)
        out = ", ".join(f"r.{i} as u32" for i in range(len(result_types)))
        lines += [
            "use std::io::{BufRead, Write};",
            "fn main() {",
            "    let mut writer=std::io::BufWriter::new(std::io::stdout().lock());",
            "    for raw in std::io::stdin().lock().lines() {",
            "        let xs: Vec<u32> = raw.unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();",
            f"        let r = step({args});",
            f'        writeln!(writer,"{fmt}",{out}).unwrap();',
            "    }",
            "}",
        ]
    else:
        args = ", ".join(f"xs[{i}] == 1" if t == "bool" else f"xs[{i}]" for i, t in enumerate(ty))
        lines += [
            "import sys",
            "for raw in sys.stdin:",
            "    xs = list(map(int,raw.split()))",
            f"    r = step({args})",
            "    print(*map(int,r))",
        ]
    return "\n".join(lines) + "\n"
