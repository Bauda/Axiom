"""Ordinary Python and Rust build targets. Only the isolated runner executes these."""

import ast
import re

from ..conventional import compile_rust
from ..rewire.tools import message, python_scope, rust_scope
from ..sandbox import execute as isolated
from .public import labels


def slots_ok(task, lang, slots, original):
    if type(slots) is not dict:
        raise ValueError("Supply the edited expressions.")
    expected = {"decision"} if original else {"decision", *labels(task)}
    if slots.keys() != expected:
        raise ValueError("Supply " + ", ".join(sorted(expected)) + ".")
    for slot, text in slots.items():
        if type(text) is not str or not text.isascii() or not text.strip() or len(text) > 1024:
            raise ValueError("Expressions must be one short ASCII line.")
        if "\n" in text or "\r" in text:
            raise ValueError("Use one line per expression.")
        if slot != "decision":
            sep = "::" if lang == "rust" else r"\."
            pattern = (
                rf"(?:\s*api\s*{sep}\s*[A-Za-z][A-Za-z_0-9]*\s*\(){{1,32}}\s*n\s*(?:\)\s*){{1,32}}"
            )
            if not re.fullmatch(pattern, text) or text.count("(") != text.count(")"):
                raise ValueError(f"{slot} needs 1 to 32 nested calls on n using only the new API.")
    names = ["n", "flag", *labels(task)]
    rule = slots["decision"]
    if lang == "rust":
        if re.search(r"\bapi\b", rule):
            raise ValueError("Use only the supplied adapter results and decision parameters.")
        rust_scope(rule, {"params": [(name, "u8") for name in names]})
    elif lang == "python":
        python_scope(rule)
        allowed = {*names, "min", "max", "abs", "int", "bool", "round"}
        if any(
            isinstance(v, ast.Name) and v.id not in allowed
            for v in ast.walk(ast.parse(rule, mode="eval"))
        ):
            raise ValueError("Use decision parameters or numeric builtins.")


def py_functions(items):
    return "\n".join(
        f"    def {s['name']}(n):\n"
        f'        if type(n) is not int or not 0 <= n <= {s["limit"]}: raise ValueError("{s["name"]} input")\n'
        f"        value = ({s['py']})\n"
        f'        if type(value) is not int or not 0 <= value <= {s["high"]}: raise ValueError("{s["name"]} result")\n'
        f"        return value"
        for s in items
    )


def rs_functions(items):
    return "\n".join(
        f"pub fn {s['name']}(n:u8)->u8 {{ assert!(n <= {s['limit']}); "
        f"let value:u8 = {s['rs']}; assert!(value <= {s['high']}); value }}"
        for s in items
    )


def build_source(task, lang, slots, original):
    a, b = labels(task)
    mode = "rs" if lang == "rust" else "py"
    code = task["old"] if original else [{**s, mode: slots[s["name"]]} for s in task["old"]]
    if lang == "python":
        return f"""import sys

class api:
{py_functions(task["api"])}

class bridge:
{py_functions(code)}

def readout(n):
    return 256*bridge.{a}(n) + bridge.{b}(n)

def decision(n, flag):
    {a}, {b} = bridge.{a}(n), bridge.{b}(n)
    return ({slots["decision"]})

for line in sys.stdin:
    row = line.split()
    if len(row) == 1:
        print(readout(int(row[0])))
    else:
        value = decision(int(row[0]), row[1]=="true")
        if type(value) is not int or not 0 <= value <= 255:
            raise ValueError("decision must return a byte")
        print(value)
"""
    if lang != "rust":
        raise ValueError("language")
    return f"""#![forbid(unsafe_code)]
#![allow(unused,unused_comparisons)]
use std::io::BufRead;
mod api {{
{rs_functions(task["api"])}
}}
mod bridge {{
    use super::api;
{rs_functions(code)}
}}
fn decision(n:u8,flag:bool)->u8 {{
    let {a}=bridge::{a}(n);
    let {b}=bridge::{b}(n);
    {slots["decision"]}
}}
fn readout(n:u8)->u32 {{
    256*u32::from(bridge::{a}(n)) + u32::from(bridge::{b}(n))
}}
fn main() {{
    for line in std::io::stdin().lock().lines() {{
        let text=line.unwrap();
        let mut row=text.split_whitespace();
        let n=row.next().unwrap().parse::<u8>().unwrap();
        match row.next() {{
            Some(flag) => println!("{{}}",decision(n,flag.parse::<bool>().unwrap())),
            None => println!("{{}}",readout(n)),
        }}
    }}
}}
"""


def parse_output(stream, count, maximum):
    lines = stream.splitlines()
    if len(lines) != count or any(not re.fullmatch(rb"(0|[1-9][0-9]{0,4})", s) for s in lines):
        raise ValueError("output shape")
    values = [int(s) for s in lines]
    if max(values, default=0) > maximum:
        raise ValueError("output range")
    return values


def execute(task, lang, slots, original, inputs, work):
    src = build_source(task, lang, slots, original)
    path = work / "program"
    if lang == "rust":
        diagnostic = compile_rust(src, path)
        if diagnostic:
            return dict(stage="compile", detail=message(diagnostic))
    else:
        path.write_text(src, encoding="utf-8")
    run = isolated(path, "native" if lang == "rust" else "python", b"".join(inputs))
    if run.status != "ok":
        return dict(
            stage="runtime",
            detail=run.status + " " + message(run.stderr.decode(errors="replace")[-420:]),
        )
    first, rest = run.stdout.splitlines()[:256], run.stdout.splitlines()[256:]
    try:
        archived = parse_output(b"\n".join(first), 256, 65535)
        outputs = parse_output(b"\n".join(rest), len(inputs) - 256, 255)
    except ValueError as e:
        return dict(stage="runtime", detail=str(e))
    return dict(stage="executed", archive=archived, outputs=outputs)
