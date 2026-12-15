"""Offline plumbing test. Never eligible for an empirical comparison."""

import json

from axiom.evaluate import run

from .changes import CASES


def sample():
    task = CASES[0]
    response = {
        "kind": "fixture",
        "eligible": False,
        "arm": "fake",
        "task": task.name,
        "reason": "offline_protocol_test",
        "model_output": "if locked: return owner",
        "cost": None,
    }
    from axiom.familiar import revise

    candidate, _ = revise(task.base(), response["model_output"], delta=True)
    response["outcome"] = "pass" if not run(candidate, (False, True, True)) else "wrong"
    return response


if __name__ == "__main__":
    print(json.dumps(sample(), sort_keys=True))
