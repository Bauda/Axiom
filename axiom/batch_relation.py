"""Prove local batch equivalence by checked induction over paired input prefixes."""

from dataclasses import dataclass
from itertools import combinations
from math import gcd

from . import VERSION
from .batch import GLOBAL, maximum, parse_batch
from .batch_runtime import encode, execute
from .batch_state import Machine, equal_output, equal_value, less_equal, observed
from .batch_verify import verify_batch
from .core import BITS, Expr, Fault, digest
from .verify import Budget, z

METHODS = ("state", "projection", "future", "together")
EXTENSIONS = ("bounded", "within", "word")
MAX_WORDS = 4
MAX_PROBES = 6
MAX_ROUNDS = 48


def yes(model, predicate):
    value = model.eval(predicate, model_completion=True)
    if not z.is_true(value) and not z.is_false(value):
        raise Fault("solver_unknown")
    return z.is_true(value)


def slope(xs, ys):
    """Propose y - y0 = (a/b) * (x - x0). The solver must prove this independently."""
    points = [(x, y) for x, y in zip(xs, ys, strict=True) if x is not None and y is not None]
    if len(points) < 3:
        return None
    x0, y0 = points[0]
    for x1, y1 in points[1:]:
        if x1 == x0:
            continue
        a, b = y1 - y0, x1 - x0
        g = gcd(a, b)
        a, b = a // g, b // g
        if not a or (x0 == y0 and a == b):
            return None
        if all((y - y0) * b == (x - x0) * a for x, y in points):
            return (a, b, x0, y0)
        return None
    return None


@dataclass(frozen=True)
class Atom:
    kind: str
    initial: object
    current: object
    following: object
    probe: tuple = ()


def compare_cells(x, y, left, right):
    return z.And(x.present == y.present, z.Implies(x.present, equal_value(left, right)))


class Product:
    def __init__(self, a, b, budget, method, *, retry=False):
        self.budget = budget
        self.method = method
        self.future = method in ("future", "together", "bounded", "within") or retry
        self.projection = method in ("projection", "together", *EXTENSIONS)
        self.inputs = a, b
        bits = any(
            e.op in BITS
            for p in (a, b)
            for stage in p.stages
            if isinstance(stage.value, Expr)
            for _, e in stage.value.walk()
        )
        images = bits and method == "word"
        self.affine = not images or retry
        self.left = Machine(a, "left", bits, images)
        self.right = Machine(b, "right", bits, images)
        self.x = self.left.symbol("symbol")
        self.start = self.left.start, self.right.start
        self.state = self.left.symbols, self.right.symbols
        self.after, self.same = self.step(self.state, self.x)
        self.pairs = (self.start, self.state, self.after)
        self.atoms = []
        self.probes = []
        self.rejected = 0
        self.rounds = 0

    def step(self, pair, x):
        a, b = pair
        left = self.left.step(a, x)
        right = self.right.step(b, x)
        return (left.state, right.state), equal_output(left, right)

    def valid(self, pair):
        return z.And(self.left.valid(pair[0]), self.right.valid(pair[1]))

    def add(self, atom):
        if (
            not z.is_true(z.simplify(atom.initial))
            and self.budget.query(z.Not(atom.initial)) is not None
        ):
            self.rejected += 1
            return False
        self.atoms.append(atom)
        return True

    def memory(self):
        a, b = self.inputs
        if not self.left.slots or not self.right.slots:
            return
        words = [(), (0,), (1,), (maximum(a.input),), a.sample, b.sample]
        words = [xs for xs in words if len(xs) <= a.limit]
        aa = [observed(a, xs) for xs in words]
        bb = [observed(b, xs) for xs in words]
        for i, s in self.left.slots.items():
            for j, t in self.right.slots.items():
                if (s.op == "take") != (t.op == "take"):
                    continue
                links = [(ls[i], rs[j]) for ls, rs in self.pairs]
                self.add(
                    Atom(
                        f"storage/{i}/{j}",
                        *(compare_cells(x, y, x.value, y.value) for x, y in links),
                    )
                )
                scale = slope([row[i] for row in aa], [row[j] for row in bb])
                if self.affine and scale:
                    p, q, u, v = scale
                    forms = [
                        compare_cells(x, y, (x.value - u) * p, (y.value - v) * q) for x, y in links
                    ]
                    self.add(Atom(f"affine/{i}/{j}", *forms))
                if self.projection:
                    if s.op == "take":
                        if s.value == t.value:
                            continue
                        k = min(s.value, t.value)
                        forms = [
                            z.If(x.value < k, x.value, k) == z.If(y.value < k, y.value, k)
                            for x, y in links
                        ]
                    else:
                        if not any(
                            n + 1 < len(batch.stages) and batch.stages[n + 1].op == "map"
                            for batch, n in ((a, i), (b, j))
                        ):
                            continue
                        forms = [
                            compare_cells(
                                x, y, self.left.project(i, x.value), self.right.project(j, y.value)
                            )
                            for x, y in links
                        ]
                    self.add(Atom(f"projection/{i}/{j}", *forms))

    def internal(self):
        # Related memory cells of ONE program can rule out product states
        # that neither independent program invariant mentions.
        for side, machine in enumerate((self.left, self.right)):
            cells = [i for i, s in machine.slots.items() if s.op != "take"]
            for i, j in combinations(cells, 2):
                links = [(state[side][i], state[side][j]) for state in self.pairs]
                label = f"{side}/{i}/{j}"
                unique = [machine.slots[k].op == "unique" for k in (i, j)]
                if all(unique):
                    self.add(Atom(f"present/{label}", *(x.present == y.present for x, y in links)))
                elif any(unique):
                    u, v = (0, 1) if unique[0] else (1, 0)
                    initial = links[0][v].value
                    self.add(
                        Atom(
                            f"start/{label}",
                            *(
                                z.Implies(z.Not(c[u].present), equal_value(c[v].value, initial))
                                for c in links
                            ),
                        )
                    )
                for a, b in ((0, 1), (1, 0)):
                    self.add(
                        Atom(
                            f"order/{label}/{a}",
                            *(
                                z.Implies(
                                    z.And(c[a].present, c[b].present),
                                    less_equal(c[a].value, c[b].value),
                                )
                                for c in links
                            ),
                        )
                    )

    def observe(self, pair, words):
        facts = []
        for word in words:
            pair, matches = self.step(pair, z.IntVal(word))
            facts.append(matches)
        return z.And(*facts)

    def probe(self, words):
        # A proposed continuation is not evidence. Both its initial truth and
        # its preservation are checked just like any other relation.
        if (
            not self.future
            or len(self.probes) >= MAX_PROBES
            or words in self.probes
            or len(words) > min(MAX_WORDS, self.inputs[0].limit)
        ):
            return False
        self.probes.append(words)
        return self.add(
            Atom(
                "future/" + str(len(self.probes)),
                *(self.observe(pair, words) for pair in self.pairs),
                probe=words,
            )
        )

    def induction(self):
        start = self.valid(self.start)
        if not z.is_true(z.simplify(start)) and self.budget.query(z.Not(start)) is not None:
            raise Fault("replay_mismatch", "initial")
        fixed = z.And(self.valid(self.state), self.left.legal(self.x))
        post = z.And(self.valid(self.after), self.same)
        self.memory()
        if self.method in ("within", "word"):
            self.internal()
        if self.left.slots or self.right.slots:
            self.probe((0,))
        while self.rounds < MAX_ROUNDS:
            self.rounds += 1
            relation = z.And(fixed, *(a.current for a in self.atoms))
            maintains = z.And(post, *(a.following for a in self.atoms))
            model = self.budget.query(relation, z.Not(maintains))
            if model is None:
                return True
            x = model.eval(self.x, model_completion=True).as_long()
            if not yes(model, post):
                if not yes(model, self.same) and self.probe((x,)):
                    continue
                return False
            # A failed relation may come from an unreachable pair. Try a
            # longer observation before discarding a failed observer.
            retained = []
            removed = 0
            for atom in self.atoms.copy():
                if yes(model, atom.following):
                    retained.append(atom)
                elif atom.probe and self.probe((x, *atom.probe)):
                    break
                else:
                    removed += 1
            else:
                if not removed:
                    raise Fault("solver_unknown")
                self.atoms = retained
                self.rejected += removed
        return False

    def witness(self):
        # Unknown initial reachability is never sufficient for refutation.
        # Search again with both sides starting in their actual initial state.
        pair = self.start
        symbols = []
        for i in range(min(MAX_WORDS, self.inputs[0].limit)):
            x = self.left.symbol(f"input_{i}")
            symbols.append(x)
            pair, same = self.step(pair, x)
            model = self.budget.query(*(self.left.legal(v) for v in symbols), z.Not(same))
            if model is not None:
                return [model.eval(v, model_completion=True).as_long() for v in symbols]
        return None


def replay(before, after, values):
    data = encode(before.input, values)
    a = execute(before, data)
    b = execute(after, data)
    if a == b:
        return None
    return dict(
        records=values, input_hex=data.hex(), before_hex=a.hex(), after_hex=b.hex(), replayed=True
    )


def compare_batches(before, after, timeout_ms=5000, *, method="together"):
    """Check ingestion and emissions, with no change to the trusted native builder."""
    if (
        method not in (*METHODS, *EXTENSIONS)
        or type(timeout_ms) is not int
        or not 1 <= timeout_ms <= 60000
    ):
        raise Fault("usage", "batch.compare")
    budget = Budget(timeout_ms)
    product = None
    solver = z.get_version_string() if z else None
    key = digest(
        "batch-compare-v1",
        [
            before.identity,
            before.sample,
            after.identity,
            after.sample,
            method,
            timeout_ms,
            VERSION,
            solver,
        ],
    )
    safety = []
    attempts = []

    def finish(status, **details):
        return dict(
            status=status,
            key=key,
            method=method,
            solver=solver,
            timeout_ms=timeout_ms,
            before=before.identity,
            after=after.identity,
            safety=safety,
            scope="same bytes for every well-framed input through the declared limit, assuming successful I/O and allocation",
            rounds=product.rounds if product else 0,
            kept=[a.kind for a in product.atoms] if product else [],
            rejected=product.rejected if product else 0,
            continuations=[list(p) for p in product.probes] if product else [],
            solver_calls=budget.calls + sum(s["solver_calls"] for s in safety),
            ms=budget.elapsed_ms,
            **({"attempts": attempts} if method in EXTENSIONS else {}),
            **details,
        )

    if z is None:
        return finish("unsupported", code="solver_missing")
    if before.interface != after.interface:
        return finish("unsupported", code="interface_change", reason="batch_interface")
    for p in (before, after):
        if parse_batch(p.source()) != p:
            return finish("inconsistent", code="roundtrip")
        if any(s.op in GLOBAL for s in p.stages):
            return finish("unsupported", code="unsupported", reason="reordering")
        if (
            len(p.stages) > 16
            or sum(s.op in ("scan", "unique", "take", "reduce") for s in p.stages) > 8
        ):
            return finish("unsupported", code="limit", resource="comparison_stages")
    try:
        for p in (before, after):
            left = int(timeout_ms - budget.elapsed_ms)
            if left <= 0:
                return finish("unknown", code="timeout")
            proof = verify_batch(p, left)
            safety.append({k: proof[k] for k in ("key", "status", "solver_calls")})
            if proof["status"] != "proved":
                return finish(
                    "inconsistent" if proof["status"] == "inconsistent" else "unknown",
                    code="unverified",
                    cause=proof.get("code", "unverified"),
                )
        witness = replay(before, after, [])
        if witness:
            return finish("refuted", witness=witness)
        bounded = method in EXTENSIONS and before.limit <= MAX_WORDS
        product = Product(before, after, budget, method)
        if not bounded:
            if product.induction():
                return finish("proved", basis="initial state and synchronized step")
            if method == "word":
                attempts.append(
                    dict(
                        rounds=product.rounds,
                        kept=[a.kind for a in product.atoms],
                        rejected=product.rejected,
                    )
                )
                product = Product(before, after, budget, method, retry=True)
                if product.induction():
                    return finish("proved", basis="initial state and synchronized step")
        values = product.witness()
        if values is not None:
            witness = replay(before, after, values)
            if witness is None:
                return finish("inconsistent", code="replay_mismatch")
            return finish("refuted", witness=witness)
        if bounded:
            return finish("proved", basis="all bounded prefix lengths", through=before.limit)
        return finish("unknown", code="unverified", cause="induction")
    except Fault as e:
        if e.code in ("timeout", "solver_unknown"):
            return finish("unknown", **e.json())
        return finish("inconsistent", **e.json())
    except z.Z3Exception:
        return finish("unknown", code="solver_error")
