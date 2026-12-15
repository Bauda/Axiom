"""Cross-check both ordinary wrappers, fall-through and two policy implementations before capture."""

import argparse
import csv
import tempfile
from pathlib import Path

from axiom.core import digest

from .change_judge import declaration, test
from .changes import prepared
from .conventional import compile_rust
from .envelope import python_body, rust_body
from .reapply_wrappers import python_program, rust_program
from .recalculation import CASES


def admit(task):
    base = task.base()
    d = task.augmented()
    _, xs, want = prepared(task)
    before = [x[-1] for x in xs]
    count = sum(x != y for x, y in zip(before, want, strict=True))
    args = ", ".join(base.names)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "candidate"
        for view, code in [
            ("python", declaration(task) + "\n    return original(" + args + ")"),
            ("python-reuse", "if False: return previous"),
            ("python-prior", "return prior()"),
            ("python-light", "prior(" + ", ".join(f"{n}={n}" for n in base.names) + ")"),
        ]:
            path.write_text(python_program(task, view, python_body(d, code)))
            if (
                test(path, "python", xs, before)["outcome"] != "pass"
                or test(path, "python", xs, want)["outcome"] != "wrong"
            ):
                raise RuntimeError(("wrapper or mutation test", task.name, view))
        path.unlink()
        code = f"assert_eq!(original({args}), previous);\n{task.rust}"
        source = declaration(task, True) + " { " + code + " }"
        whole = rust_body(d, source)
        if whole != code or rust_body(d, code) != whole:
            raise RuntimeError("Rust envelope " + task.name)
        diag = compile_rust(rust_program(task, whole), path)
        if diag or test(path, "native", xs, want)["outcome"] != "pass":
            raise RuntimeError(("Rust reference", task.name, diag[-1000:]))
    return {
        "task": task.name,
        "inputs": len(xs),
        "change": count,
        "preserve": len(xs) - count,
        "oracle": digest("change-oracle", [xs, want]),
        "prior": base.identity,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with args.out.open("x", encoding="ascii", newline="") as f:
        out = csv.DictWriter(
            f,
            fieldnames=("task", "inputs", "change", "preserve", "oracle", "prior"),
            lineterminator="\n",
        )
        out.writeheader()
        for i, t in enumerate(CASES):
            data = admit(t)
            out.writerow(data)
            f.flush()
            print(i + 1, t.name, data["inputs"], data["change"], flush=True)


if __name__ == "__main__":
    main()
