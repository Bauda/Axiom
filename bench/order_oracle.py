"""An explicit finite-state reference for five stages on four symbols.

No dependency on the Axiom proof or execution engine. Each symbol produces
one word or silence. The case generator is responsible for alphabet closure.
"""

from collections import deque
from dataclasses import dataclass
from itertools import product

ALPHABET = range(4)


def initial(operations):
    return tuple(3 if op == "low" else -1 if op == "unique" else 0 for op in operations)


def transition(operations, state, letter):
    memory = list(state)
    value = letter
    for i, op in enumerate(operations):
        prior = state[i]
        if op.startswith("m"):
            value = int(op[value + 1])
        elif op.startswith("f"):
            if value == int(op[1]):
                return tuple(memory), None
        elif op == "unique":
            if value == prior:
                return tuple(memory), None
            memory[i] = value
        elif op in ("t1", "t2", "t3"):
            if prior == int(op[1]):
                return tuple(memory), None
            memory[i] += 1
        else:
            match op:
                case "low":
                    value = min(value, prior)
                case "high":
                    value = max(value, prior)
                case "total":
                    value = (value + prior) % 4
                case "parity":
                    value = value ^ prior
                case _:
                    raise ValueError(op)
            memory[i] = value
    if value not in ALPHABET:
        raise ValueError("alphabet")
    return tuple(memory), value


def output(word):
    return b"" if word is None else word.to_bytes(2, "little")


@dataclass(frozen=True)
class Graph:
    root: tuple
    edges: dict
    paths: dict

    def tests(self):
        for state, (prefix, result) in self.paths.items():
            for letter in ALPHABET:
                _, word = self.edges[state, letter]
                yield prefix + bytes([letter]), result + output(word)


def compile_graph(ops):
    root = initial(ops)
    paths = {root: (b"", b"")}
    edges = {}
    todo = deque([root])
    while todo:
        state = todo.popleft()
        prefix, result = paths[state]
        for x in ALPHABET:
            nxt, word = transition(ops, state, x)
            edges[state, x] = nxt, word
            if nxt not in paths:
                paths[nxt] = prefix + bytes([x]), result + output(word)
                todo.append(nxt)
    return Graph(root, edges, paths)


def separate(left, right, limit):
    """Return a shortest difference or exhaust all reachable state pairs."""
    start = (left.root, right.root)
    todo = deque([(start, b"")])
    seen = {start}
    visits = 0
    while todo:
        (a, b), prefix = todo.popleft()
        visits += 1
        if len(prefix) >= limit:
            continue
        for x in ALPHABET:
            u, word = left.edges[a, x]
            v, other = right.edges[b, x]
            if word != other:
                return visits, prefix + bytes([x])
            if (u, v) not in seen:
                seen.add((u, v))
                todo.append(((u, v), prefix + bytes([x])))
    return visits, None


def moves(order, method):
    """Generate an undirected neighborhood. A step is one indivisible edit."""
    n = len(order)
    if method == "swap":
        for i in range(n - 1):
            yield (*order[:i], order[i + 1], order[i], *order[i + 2 :])
        return
    if method not in ("move", "block"):
        raise ValueError(method)
    upper = n if method == "block" else 2
    for k in range(1, upper):
        for i, j in product(range(n - k + 1), repeat=2):
            if i == j:
                continue
            block = order[i : i + k]
            rest = order[:i] + order[i + k :]
            yield rest[:j] + block + rest[j:]


def component(start, allowed, method):
    if start not in allowed:
        raise ValueError("absent initial order")
    component = {start}
    pending = [start]
    while pending:
        for neighbor in moves(pending.pop(), method):
            if neighbor in allowed and neighbor not in component:
                component.add(neighbor)
                pending.append(neighbor)
    return component


def stable(start, earlier, later):
    if earlier >= later:
        raise ValueError("must request a reversal")
    pos = start.index(earlier)
    pivot = start.index(later)
    return start[:pos] + start[pos + 1 : pivot + 1] + (earlier,) + start[pivot + 1 :]


def distance(order):
    return sum(x > y for i, x in enumerate(order) for y in order[i + 1 :])
