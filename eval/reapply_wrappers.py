"""Conventional controls for reapplying a previous version. Source generation only."""

from .conventional import python_source, rust_source


def original(task, rust=False):
    d = task.base()
    if rust:
        signature = ", ".join(f"{n}: {t}" for n, t in d.params)
        return f"fn original({signature}) -> {d.ret} {{ {task.original_rust} }}"
    signature = ", ".join(d.names)
    return f"def original({signature}):\n    return {task.prior}"


def python_program(task, view, body):
    d = task.base()
    if not body.strip():
        raise ValueError("empty")
    if view == "python":
        return original(task) + "\n" + python_source(task.augmented(), body)
    wrapper = ""
    if view in ("python-prior", "python-light"):
        defaults = ", ".join(f"{n}={n}" for n in d.names)
        wrapper = f"def prior(*, {defaults}):\n"
        for n, t in d.params:
            check = (
                f"type({n}) is bool"
                if t == "bool"
                else f"type({n}) is int and 0 <= {n} <= 4294967295"
            )
            wrapper += f"    if not ({check}): raise ValueError('bad input')\n"
        wrapper += f"    return {task.prior}\n"
    elif view != "python-reuse":
        raise ValueError("unknown control")
    return python_source(task.augmented(), wrapper + body + "\nreturn previous")


def rust_program(task, body):
    return rust_source(task.augmented(), original(task, rust=True) + "\n" + body)
