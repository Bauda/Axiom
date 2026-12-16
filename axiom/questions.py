"""Choose distinguishing calls among a bounded set of actual implementations."""

from collections import defaultdict
from functools import cache
from random import Random

from .compose import seed
from .core import BOUNDS, Fault
from .evaluate import evaluate

MAX_OPTIONS = 6
MAX_INITIAL = 20


def literals(expr):
    for _, node in expr.walk():
        if node.op == "lit" and type(node.value) is int:
            yield node.value


def perturb(goal, api, examples):
    """Offer nearby argument values even on sparse or dependent domains."""
    rng = Random(17041)
    hints = set(literals(goal.pre))
    for _, d in api:
        if len(hints) >= 128:
            break
        for e in (d.pre, d.post, d.body):
            hints.update(literals(e))
    hints = sorted(hints, key=lambda x: (abs(x), x))[:128]
    pools = []
    for i, t in enumerate(goal.types):
        if t == "bool":
            pools.append((False, True))
            continue
        low, high = BOUNDS[t]
        values = {low, high, 0, 1, 2, 3, 7, 15, 31}
        for v in [*hints, *(x[i] for x in examples)]:
            values.update((v - 1, v, v + 1, v // 2))
        pools.append(sorted(v for v in values if low <= v <= high))
    if not pools:
        return
    for i in range(256):
        if i % 2:
            point = list(rng.choice(examples))
            n = rng.randrange(len(pools))
            point[n] = rng.choice(pools[n])
            yield tuple(point)
        else:
            yield tuple(rng.choice(p) for p in pools)


def initial(goal, api, examples, method):
    tests = list(examples)
    if method == "labels":
        return tests
    tests.extend(x for x in seed(goal) if x not in tests)
    if method == "mixed":
        for xs in perturb(goal, api, examples):
            if len(tests) == MAX_INITIAL:
                break
            if xs not in tests and evaluate(goal.pre, xs, "pre"):
                tests.append(xs)
    elif method != "seeds":
        raise Fault("usage", expected="a supported probe strategy")
    return tests


def interview(points, outputs):
    """Optimize total leaf depth, then worst depth, then prefer small arguments."""
    if not 1 <= len(outputs) <= MAX_OPTIONS or any(len(v) != len(points) for v in outputs):
        raise Fault("replay_mismatch", "option table")

    @cache
    def solve(group):
        if len(group) == 1:
            return 0, 0, {"choice": group[0] + 1}
        best = None
        for row, args in enumerate(points):
            parts = defaultdict(list)
            for i in group:
                parts[outputs[i][row]].append(i)
            if len(parts) < 2:
                continue
            cost, depth, branches = len(group), 0, []
            for result, members in sorted(parts.items()):
                subtotal, height, child = solve(tuple(members))
                cost += subtotal
                depth = max(depth, 1 + height)
                branches.append({"result": result, "then": child})
            key = cost, depth, sum(abs(x) for x in args), args
            if best is None or key < best[0]:
                best = (key, {"args": args, "branches": branches})
        if best is None:
            raise Fault("replay_mismatch", "indistinguishable options")
        key, node = best
        return key[0], key[1], node

    total, worst, tree = solve(tuple(range(len(outputs))))
    return {"sum_depth": total, "max_depth": worst, "tree": tree}
