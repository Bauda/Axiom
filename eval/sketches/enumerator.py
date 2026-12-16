"""Stand-alone Python search. Receives public signatures, examples and an ordinary class."""

from collections import defaultdict
from itertools import product

MAX_TERMS = 24576
MAX_VALUES = 65536
CALLS = 5
OPTIONS = 6


def choices(data, api):
    """Enumerate expressions from cheap to expensive and merge equal observed behaviors."""
    points = data["points"]
    samples = tuple(data["answers"])
    signature = data["signatures"]
    functions = [(n, getattr(api, n), *signature[n]) for n in sorted(signature)]
    levels = defaultdict(list)
    seen = set()
    cache = {}
    options = []
    examined = 0

    def stop(reason):
        return dict(stop=reason, examined=examined, evaluations=len(cache), options=options)

    def store(cost, ty, code, observations):
        key = (ty, observations)
        if key in seen:
            return False
        seen.add(key)
        levels[ty, cost].append((code, observations))
        if ty == data["result"] and observations[: len(samples)] == samples:
            options.append(dict(choice=len(options) + 1, expression=code))
        return len(options) == OPTIONS

    for idx, (name, ty) in enumerate(data["params"]):
        if store(0, ty, name, tuple(xs[idx] for xs in points)):
            return stop("menu")

    for cost in range(1, CALLS + 1):
        for name, func, args, ty in functions:
            for sizes in product(range(cost), repeat=len(args)):
                if sum(sizes) + 1 != cost:
                    continue
                groups = [levels[t, n] for t, n in zip(args, sizes, strict=True)]
                for children in product(*groups):
                    if examined >= MAX_TERMS:
                        return stop("terms")
                    examined += 1
                    text = f"api.{name}(" + ", ".join(c[0] for c in children) + ")"
                    outputs = []
                    for values in zip(*(child[1] for child in children), strict=True):
                        key = name, values
                        if key not in cache:
                            if len(cache) >= MAX_VALUES:
                                return stop("values")
                            y = func(*values)
                            if type(y) is not (bool if ty == "bool" else int) or not 0 <= y <= 255:
                                raise ValueError("invalid library value")
                            cache[key] = y
                        outputs.append(cache[key])
                    if store(cost, ty, text, tuple(outputs)):
                        return stop("menu")
    return stop("exhausted")
