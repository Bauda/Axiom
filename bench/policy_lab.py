"""Public calibration cases for changing one policy decision. No empirical model claims."""

import argparse
import json
from dataclasses import dataclass
from time import perf_counter

from axiom.flow import parse_flow
from axiom.flow_cli import edit
from axiom.flow_relation import Adapter, compare_flows
from axiom.flow_verify import verify_flow
from axiom.guard_search import fits
from axiom.policy_examples import read_examples, suggestions

from .verify_apps import source


@dataclass(frozen=True)
class Case:
    name: str
    app: str
    request: str
    history: list
    rule: str
    target: str

    def data(self):
        return json.dumps({"request": self.request, "histories": [self.history]}).encode()


PUT = [[1, 0, 1, 4, 0, 2, 20], [0, 1, 0]]
SUB = [[0, 4, 1, 0, 1, 1, 0, 1, 0], [0, 1, 0, 0]]
QUEUE = [[2, 4, 1, 0, 0, 1, 0, 2, 40], [0, 1, 1, 0]]
CLAIM = [[3, 4, 1, 0, 0, 1, 0, 3, 6], [0, 1, 2, 1]]
CASES = (
    Case(
        "expiry",
        "kv",
        "Accept a write when until equals now. Earlier nonzero expiry is still invalid.",
        [[[1, 0, 1, 4, 0, 2, 2], [0, 1, 0]]],
        "bad_expiry",
        "until != 0 and until < now",
    ),
    Case(
        "wildcard",
        "kv",
        "On a conditional update let expect 0 match any revision. Still require a present key.",
        [PUT, [[3, 0, 2, 5, 0, 5, 0], [0, 2, 0]]],
        "conflict",
        "op == 3 and expect != rev and expect != 0",
    ),
    Case(
        "expired_retry",
        "kv",
        "A repeated change only succeeds if the key is still present. Otherwise report stale.",
        [PUT, [[1, 0, 1, 4, 0, 21, 20], [3, 1, 0]]],
        "retry",
        "repeated and present",
    ),
    Case(
        "create",
        "kv",
        "Let conditional writes replace absent values at the matching revision. Only deletes now require presence.",
        [[[3, 0, 1, 8, 0, 1, 0], [0, 1, 0]]],
        "missing",
        "op == 2 and not present",
    ),
    Case(
        "no_clobber",
        "kv",
        "Treat a fresh plain put on a present key as a conflict. Preserve delete, retries and conditional writes.",
        [PUT, [[1, 0, 2, 6, 0, 4, 8], [2, 1, 0]]],
        "conflict",
        "(op == 3 and expect != rev) or (op == 1 and present)",
    ),
    Case(
        "delay",
        "alerts",
        "Require ready to be strictly before now to claim. Equality should return the ordinary not-held reply.",
        [SUB, QUEUE, [[3, 4, 1, 0, 0, 1, 0, 2, 30], [5, 1, 1, 0]]],
        "claim",
        "op == 3 and ready < now",
    ),
    Case(
        "short",
        "alerts",
        "Mark the queue exhausted after 3 tries, allowing final acknowledgments.",
        [
            SUB,
            QUEUE,
            CLAIM,
            [[3, 4, 1, 0, 0, 1, 0, 6, 8], [0, 1, 2, 2]],
            [[3, 4, 1, 0, 0, 1, 0, 8, 10], [0, 1, 2, 3]],
            [[3, 4, 1, 0, 0, 1, 0, 10, 12], [6, 1, 2, 3]],
        ],
        "exhausted",
        "op != 4 and tries >= 3",
    ),
    Case(
        "ack",
        "alerts",
        "Acknowledge only if the held lease matches and until is 0. Otherwise report not-held.",
        [SUB, QUEUE, CLAIM, [[4, 4, 1, 0, 0, 1, 1, 4, 9], [5, 1, 2, 1]]],
        "ack",
        "op == 4 and held and until == 0",
    ),
    Case(
        "duplicate",
        "alerts",
        "Report a duplicate only if that province is selected. An unselected province returns unavailable.",
        [SUB, QUEUE, [[2, 4, 1, 1, 0, 1, 0, 4, 30], [3, 1, 1, 0]]],
        "duplicate",
        "op == 2 and queued and selected",
    ),
    Case(
        "nonzero_retry",
        "alerts",
        "Allow a retry with until equal to now. Keep the existing claim rules and expiry bounds.",
        [SUB, QUEUE, CLAIM, [[5, 4, 1, 0, 0, 1, 1, 4, 4], [0, 1, 1, 1]]],
        "invalid_time",
        "op != 4 and (until < now or (op != 5 and until == now) or until >= expiry)",
    ),
)


def check(case, *, full, ablate, plain, paths=False, variant=None, comparison_ms=10000):
    f = parse_flow(source(case.app))
    data = case.data()
    # Proposal sees the public source, request and demonstrations only.
    method = variant if variant else ("ground" if paths else "current")
    report = suggestions(f, data, timeout_ms=30000, specialize=not plain, variant=method)
    if ablate:
        control = suggestions(
            f, data, timeout_ms=120000, screen=False, specialize=not plain, variant=method
        )
        if [o["id"] for o in report["choices"]] != [o["id"] for o in control["choices"]]:
            raise RuntimeError("different candidates")
    _, examples = read_examples(f, data)
    expected = edit(f, case.rule, "when", case.target)
    if (
        verify_flow(expected)["status"] != "proved"
        or not fits(expected, examples)
        or fits(f, examples)
    ):
        raise RuntimeError("bad example")
    matches, ids = [], []
    for option in report["choices"]:
        candidate = edit(f, option["rule"], "when", option["when"])
        if candidate.identity != option["id"] or not fits(candidate, examples):
            raise RuntimeError("invalid candidate")
        ids.append(option["id"])
        if candidate == expected:
            matches.append(option["index"])
        elif full:
            relation = compare_flows(Adapter(expected, candidate), timeout_ms=comparison_ms)
            if relation["status"] == "proved":
                matches.append(option["index"])
            elif relation.get("code") != "behavior_change" or not relation.get("replayed"):
                raise RuntimeError((case.name, method, option["index"], option["id"], relation))
    return {
        "name": case.name,
        "app": case.app,
        "neighborhood": variant or ("plain" if plain else "paths" if paths else "scoped"),
        "match": "transition" if full else "syntax",
        "correct": matches,
        "size": len(ids),
        "pairs_left": report["probes"]["unseparated_pairs"],
        "probes": len(report["contrasts"]),
        "stopped": report["search"]["stopped"],
        "screen_ms": report["elapsed_ms"],
        "full_ms": control["elapsed_ms"] if ablate else None,
        "base_queries": report["search"]["verification_queries"],
        "extra_queries": report["search"]["search_queries"],
        "full_queries": (
            control["search"]["verification_queries"] + control["search"]["search_queries"]
        )
        if ablate
        else None,
        "checked": report["search"].get("checks", 0),
        "ids": ids,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="compare transitions with fresh proofs")
    parser.add_argument(
        "--ablate", action="store_true", help="repeat search using full verification"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--paths", action="store_true", help="use path-based exceptions from 029")
    mode.add_argument(
        "--plain", action="store_true", help="omit specialization and named-guard priority"
    )
    parser.add_argument("--task", choices=[c.name for c in CASES])
    args = parser.parse_args()
    for c in CASES:
        if not args.task or args.task == c.name:
            t = perf_counter()
            result = check(
                c, full=args.full, ablate=args.ablate, plain=args.plain, paths=args.paths
            )
            print(json.dumps({**result, "wall_s": round(perf_counter() - t, 3)}), flush=True)


if __name__ == "__main__":
    main()
