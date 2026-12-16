"""Controller-owned public migration tests with a checked source digest."""

from pathlib import Path

from axiom.core import digest

from ..local import sha
from ..rewire import feedback
from .public import PUBLIC, rows
from .tools import check


def contract(path=PUBLIC):
    paths = [
        *Path("axiom").glob("*.py"),
        *Path("axiom").glob("*.c"),
        *Path("eval").glob("*.py"),
        *Path("eval/upgrade").glob("*.py"),
        *Path("eval/rewire").glob("*.py"),
    ]
    return digest("upgrade-feedback", [sha(path), {p.as_posix(): sha(p) for p in sorted(paths)}])


def bridge(config=None):
    return feedback.bridge(config, PUBLIC, identity=contract, module="eval.upgrade.feedback")


if __name__ == "__main__":
    feedback.serve(PUBLIC, lookup=rows, verify=check, identity=contract)
