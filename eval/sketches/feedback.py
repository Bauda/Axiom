"""Controller-owned public checks and operator time. No grading tables."""

from pathlib import Path

from axiom.core import digest

from ..local import sha
from ..rewire import feedback
from ..rewire.tools import check
from ..upgrade.tools import meter
from .paths import PUBLIC


def contract(path=PUBLIC):
    paths = [*Path("axiom").glob("*.py"), *Path("axiom").glob("*.c")]
    for name in ("eval", "eval/rewire", "eval/upgrade", "eval/hints", "eval/sketches"):
        paths.extend(Path(name).glob("*.py"))
    return digest("sketch-feedback", [sha(path), {p.as_posix(): sha(p) for p in sorted(paths)}])


def candidate_error(lang, result):
    """Distinguish a submitted program's error from a failure of the runner."""
    if result["stage"] != "runtime":
        return False
    observed = result.get("detail", "")
    if not observed.startswith("crash "):
        return False
    if lang == "python":
        return '"/candidate"' in observed and "Error:" in observed
    if lang == "rust":
        return "panicked at " in observed
    return False


def public_check(task, lang, text):
    with meter() as usage:
        result = check(task, lang, text)
    if result["stage"] == "runtime" and not candidate_error(lang, result):
        raise RuntimeError("unexpected execution failure")
    return {**result, **usage}


def bridge(config=None):
    return feedback.bridge(config, PUBLIC, identity=contract, module="eval.sketches.feedback")


if __name__ == "__main__":
    feedback.serve(PUBLIC, verify=public_check, identity=contract)
