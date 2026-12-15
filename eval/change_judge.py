"""Cross-check language boundaries before generation, then grade one frozen candidate."""

import argparse
import ast
import json
import re
import tempfile
import textwrap
import time
from pathlib import Path

from axiom.core import Fault, digest
from axiom.familiar import revise
from axiom.native import build

from .changes import CASES, prepared
from .conventional import compile_rust, python_source, rust_source
from .envelope import python_body, rust_body
from .judge import encode
from .local import sha
from .reapply_wrappers import python_program, rust_program
from .sandbox import Unavailable, execute


def clean(text):
    """Dedent before stripping leading indentation. Remove at most one whole fence."""
    s = textwrap.dedent(text.replace("\r\n", "\n")).strip()
    m = re.fullmatch(r"```(?:python|py|rust|rs|axiom)?[ \t]*\n(.*?)\n```", s, re.DOTALL)
    return textwrap.dedent(m[1]).strip() if m else s


def declaration(task, rust=False):
    d = task.augmented()
    names = {"u32": "int", "bool": "bool"}
    if rust:
        params = ", ".join(f"{n}: {t}" for n, t in d.params)
        return f"fn {d.name}({params}) -> {d.ret}"
    params = ", ".join(f"{n}: {names[t]}" for n, t in d.params)
    return f"def {d.name}({params}) -> {names[d.ret]}:"


def test(path, language, values, expected):
    data = encode(values)
    response = execute(
        path, language, data, wall=3, argv=("--batch",) if language == "native" else ()
    )
    want = [str(y).lower().encode() for y in expected]
    outcome = response.status
    if outcome == "ok":
        outcome = "pass" if response.stdout.splitlines() == want else "wrong"
    return {
        "outcome": outcome,
        "candidate": sha(path),
        "run_s": response.elapsed,
        "cases": len(values),
        "input_bytes": len(data),
        "output_bytes": len(response.stdout),
        "exit": response.exit,
        "stderr": response.stderr.decode(errors="replace")[:512],
    }


def admit(task):
    base = task.base()
    d = task.augmented()
    _, xs, want = prepared(task)
    plain = [x[:-1] for x in xs]
    before = [x[-1] for x in xs]
    count = sum(x != y for x, y in zip(before, want, strict=True))
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        # Verify the readable prior expression on the actual inputs using Python.
        path.write_text(python_source(base, "return " + task.prior))
        if test(path, "python", plain, before)["outcome"] != "pass":
            raise RuntimeError("previous behavior mismatch " + task.name)
        # Complete functions, bodies, expressions and a real wrong-answer control.
        for form in (declaration(task) + "\n    return previous", "return previous", "previous"):
            path.write_text(python_source(d, python_body(d, form)))
            if (
                test(path, "python", xs, before)["outcome"] != "pass"
                or test(path, "python", xs, want)["outcome"] != "wrong"
            ):
                raise RuntimeError("wrapper or mutation test " + task.name)
        path.unlink()
        source = declaration(task, True) + " { " + task.rust + " }"
        whole = rust_body(d, source)
        if whole != task.rust or rust_body(d, task.rust) != whole:
            raise RuntimeError("Rust envelope " + task.name)
        diag = compile_rust(rust_source(d, whole), path)
        if diag or test(path, "native", xs, want)["outcome"] != "pass":
            raise RuntimeError(("Rust reference", task.name, diag[:500]))
    return {
        "task": task.name,
        "inputs": len(xs),
        "change": count,
        "preserve": len(xs) - count,
        "oracle": digest("change-oracle", [xs, want]),
        "prior": base.identity,
    }


def grade_one(task, view, answer, prepared_data):
    if answer["stage"] != "generated":
        return {"outcome": "infrastructure", "reason": answer.get("reason")}
    reply = answer["reply"]
    if reply["stop"] == "length":
        return {"outcome": "truncated"}
    if "rejection" in reply:
        return {"outcome": reply["rejection"]}
    body = clean(reply["output"])
    if not body:
        return {"outcome": "empty"}
    d = task.augmented()
    plain, augmented, want = prepared_data
    values = augmented
    extra = {}
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        start = time.monotonic()
        language = "native"
        if view == "rust":
            code = rust_body(d, body)
            source = (
                rust_program(task, code) if hasattr(task, "original_rust") else rust_source(d, code)
            )
            err = compile_rust(source, path)
            if err:
                return {"outcome": "compile_error", "diagnostic": err}
        elif view.startswith("python"):
            code = python_body(d, body)
            if view.endswith("-fallback"):
                code += "\nreturn previous"
            try:
                source = (
                    python_program(task, view, code)
                    if hasattr(task, "original_rust")
                    else python_source(d, code)
                )
                path.write_text(source)
            except ValueError:
                return {"outcome": "empty"}
            language = "python"
        elif view.startswith("axiom"):
            values = plain
            if view == "axiom-reuse":
                try:
                    if any(
                        isinstance(n, ast.Name) and n.id == "prior"
                        for n in ast.walk(ast.parse(body))
                    ):
                        return {"outcome": "helper_disabled"}
                except (ValueError, SyntaxError, RecursionError):
                    return {"outcome": "syntax"}
            try:
                candidate, report = revise(task.base(), body, delta=True)
                obj = build(candidate, path)
            except Fault as e:
                detail = e.info.get("detail", {})
                if e.code in (
                    "inconsistent",
                    "linker_missing",
                    "link_error",
                    "backend_missing",
                    "object_format",
                ) or detail.get("code") in ("solver_missing", "solver_error", "replay_mismatch"):
                    raise Unavailable(e.code) from e
                return {"outcome": e.code, "detail": e.json()}
            extra = {"report": report, "object": obj["object"]["id"]}
        else:
            raise ValueError("unknown view")
        elapsed = time.monotonic() - start
        return {**test(path, language, values, want), "build_s": elapsed, **extra}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with args.out.open("x", encoding="ascii") as f:
        for i, t in enumerate(CASES):
            data = admit(t)
            print(json.dumps(data, sort_keys=True), file=f, flush=True)
            print(i + 1, t.name, data["inputs"], data["change"], flush=True)


if __name__ == "__main__":
    main()
