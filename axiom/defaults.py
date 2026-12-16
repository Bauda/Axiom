"""Direct signature migration with explicit permission for new literal arguments."""

import itertools
from dataclasses import dataclass

from .components import MAX_TESTS
from .compose import MAX_PROPOSALS, seed
from .core import Fault
from .evaluate import evaluate, inputs
from .module_relation import Relation
from .modules import execute, resolve
from .retire import Migration
from .verify import Budget, Encoder, domain, parameter_bounds, variable, z

STEPS = 256
PER_PAIR = 32
QUERY_MS = 750


def validate(value, goal, library):
    """Check grants on actual serialized source, independently of sketch construction."""
    if (
        type(value) is not dict
        or set(value) != {"signature", "let", "body"}
        or value["signature"] != goal.source().rsplit("body ?", 1)[0].strip()
        or type(value["let"]) is not list
        or len(value["let"]) != 1
        or type(value["let"][0]) is not list
        or len(value["let"][0]) < 2
        or any(type(token) is not str for token in value["let"][0])
        or not 1 <= len(goal.params) <= 2
    ):
        raise Fault("roundtrip", "configured adapter")
    local, target, *args = value["let"][0]
    if (
        target not in library
        or local != value["body"]
        or local in goal.names
        or not 1 <= len(args) - len(goal.params) <= 2
        or any(args.count(k) != 1 for k in goal.names)
    ):
        raise Fault("roundtrip", "configured call")
    for arg in args:
        if arg not in goal.names:
            # Resolution checks the types separately. Require canonical
            # single literal tokens even for an equivalent expression.
            if arg in ("true", "false"):
                continue
            if (
                not arg.isascii()
                or not arg.removeprefix("-").isdigit()
                or len(arg) > 20
                or str(int(arg)) != arg
            ):
                raise Fault("roundtrip", "configured argument")


def literal(value):
    return str(value).lower()


def combine(mapping, values, settings):
    extra = iter(settings)
    return tuple(values[index] if index is not None else next(extra) for index in mapping)


@dataclass(frozen=True)
class Shape:
    name: str
    slots: tuple
    types: tuple

    def render(self, goal, values):
        args = combine(self.slots, goal.names, map(literal, values))
        local = "adapted"
        while local in goal.names:
            local += "_"
        return dict(
            signature=goal.source().rsplit("body ?", 1)[0].strip(),
            let=[[local, self.name, *args]],
            body=local,
        )


def shapes(migration, goal):
    if not 1 <= len(goal.params) <= 2:
        raise Fault("unsupported", reason="one or two original arguments required")
    for name in sorted(migration.scope.library):
        api = migration.before.units[name].signature
        size = len(api.params)
        if api.ret != goal.ret or not 1 <= size - len(goal.params) <= 2:
            continue
        for places in itertools.permutations(range(size), len(goal.params)):
            if tuple(api.types[i] for i in places) != goal.types:
                continue
            mapping = [None] * size
            for source, index in enumerate(places):
                mapping[index] = source
            extra = tuple(t for t, x in zip(api.types, mapping, strict=True) if x is None)
            yield Shape(name, tuple(mapping), extra)


class Observations:
    def __init__(self, owner, old, stats):
        self.owner = owner
        self.old = old
        self.stats = stats
        self.goal = d = owner.before.units[old].signature
        self.rows = {}
        self.visited = set()
        for xs in seed(d):
            self.add(xs)
        if not self.rows:
            enc = Encoder(d)
            model = owner.budget.query(enc.domain, enc.expr(d.pre, enc.x, "pre"))
            if model is None:
                raise Fault("replay_mismatch", "configured domain")
            self.add(enc.concrete(model, enc.x))
        first = next(iter(self.rows))
        for i, bounds in enumerate(parameter_bounds(d)):
            for v in bounds or (False, True):
                xs = (*first[:i], v, *first[i + 1 :])
                inputs(d, xs)
                if evaluate(d.pre, xs, "pre"):
                    self.add(xs)

    def label(self, xs):
        self.owner.remaining()
        self.stats["old_calls"] += 1
        return execute(self.owner.before, xs, self.old)

    def add(self, xs, value=None):
        if xs in self.rows:
            return
        if len(self.rows) >= MAX_TESTS:
            raise Fault("limit", resource="settings tests")
        self.rows[xs] = self.label(xs) if value is None else value
        self.stats["examples"] = len(self.rows)

    def adjacent(self):
        """Refine a disagreement into two neighboring legal inputs. No monotonicity needed."""
        anchors = sorted(self.rows)
        pairs = []
        for a, b in itertools.combinations(anchors, 2):
            if self.rows[a] == self.rows[b] or (a, b) in self.visited:
                continue
            diff = [i for i in range(len(a)) if a[i] != b[i]]
            if len(diff) != 1:
                continue
            i = diff[0]
            if type(a[i]) is bool or b[i] - a[i] <= 1:
                continue
            pairs.append((a[i] - b[i], i, a, b))
        for _, i, a, b in sorted(pairs):
            if len(self.rows) > MAX_TESTS - 6 or self.stats["probes"] >= STEPS:
                return
            self.visited.add((a, b))
            left, right = self.rows[a], self.rows[b]
            for _ in range(PER_PAIR):
                if b[i] - a[i] <= 1 or self.stats["probes"] >= STEPS:
                    break
                mid = (*a[:i], (a[i] + b[i]) // 2, *a[i + 1 :])
                if not evaluate(self.goal.pre, mid, "pre"):
                    break
                self.stats["probes"] += 1
                value = self.label(mid)
                if value == left:
                    a = mid
                else:
                    b, right = mid, value
            if b[i] - a[i] == 1:
                self.add(a, left)
                self.add(b, right)
                self.stats["boundaries"] += 1


def fix(term, variables, values):
    pairs = []
    for symbol, value in zip(variables, values, strict=True):
        literal = z.BoolVal(value) if type(value) is bool else z.IntVal(value)
        pairs.append((symbol, literal))
    return z.substitute(term, *pairs)


class Constraint:
    """Behavior of one possible call, before choosing its literal arguments."""

    def __init__(self, owner, obs, shape):
        graph = owner.before
        rel = Relation(graph, graph, owner.remaining(), "callers")
        self.enc = enc = Encoder(obs.goal)
        self.settings = tuple(variable(f"setting{i}", t) for i, t in enumerate(shape.types))
        self.typed = tuple(domain(v, t) for v, t in zip(self.settings, shape.types, strict=True))
        self.given = z.And(enc.domain, rel.expression(enc, obs.goal.pre, enc.x))
        args = combine(shape.slots, enc.x, self.settings)
        # Both endpoints were verified in the original graph. Their equivalence
        # only matters on legal old inputs. The replacement must also admit those
        # inputs after the new arguments are supplied.
        api = graph.units[shape.name].signature
        admitted = rel.expression(enc, api.pre, args)
        memo = {}
        original = rel.expand(graph, obs.old, enc.x, enc, memo)
        changed = rel.expand(graph, shape.name, args, enc, memo)
        self.claim = z.And(admitted, original == changed)

    def examples(self, rows):
        return [fix(self.claim, self.enc.x, xs) for xs in rows]

    def difference(self, owner, values):
        model = owner.budget.query(self.given, z.Not(fix(self.claim, self.settings, values)))
        if model is not None:
            return self.enc.concrete(model, self.enc.x)
        return None


class Configured(Migration):
    """Infer a single call with extra arguments, then recheck the complete migration."""

    validator = staticmethod(validate)
    probe = True

    def constraints(self, formula, obs):
        return formula.examples(obs.rows)

    def candidates(self, obs):
        stats = obs.stats
        pending = [(s, None) for s in shapes(self, obs.goal)]
        while pending:
            retry = []
            for shape, formula in pending:
                if formula is None:
                    stats["shapes"] += 1
                    formula = Constraint(self, obs, shape)
                terms = self.constraints(formula, obs)
                budget = Budget(min(QUERY_MS, self.remaining()))
                try:
                    model = budget.query(*formula.typed, *terms)
                except Fault as e:
                    if e.code not in ("timeout", "solver_unknown"):
                        raise
                    stats["inconclusive"] += 1
                    self.events.append(
                        dict(target=obs.old, api=shape.name, code=e.code, phase="fit")
                    )
                    continue
                finally:
                    self.proof_calls += budget.calls
                if model is None:
                    continue
                values = formula.enc.concrete(model, formula.settings)
                # Revisit a call shape only if the failed proposal furnished
                # another concrete example that rules out its former solution.
                previous = len(obs.rows)
                yield shape, values, formula
                if len(obs.rows) > previous:
                    retry.append((shape, formula))
            pending = retry

    def matches(self, shape, settings, xs, expected, stats):
        args = combine(shape.slots, xs, settings)
        signature = self.before.units[shape.name].signature
        inputs(signature, args)
        stats["trials"] += 1
        if not evaluate(signature.pre, args, "pre"):
            return False
        return execute(self.before, args, shape.name) == expected

    def search(self, old, new):
        stats = self.stats[old] = dict(
            proposals=0,
            abstract=0,
            differences=0,
            examples=0,
            old_calls=0,
            probes=0,
            boundaries=0,
            shapes=0,
            inconclusive=0,
            examined=0,
            trials=0,
        )
        obs = Observations(self, old, stats)
        if self.probe:
            obs.adjacent()
        for shape, values, formula in self.candidates(obs):
            self.remaining()
            if stats["proposals"] >= MAX_PROPOSALS:
                raise Fault("limit", resource="settings proposals")
            stats["proposals"] += 1
            replacement = shape.render(obs.goal, values)
            self.validator(replacement, obs.goal, self.scope.library)
            witness = formula.difference(self, values)
            if witness is not None:
                label = obs.label(witness)
                if witness in obs.rows or self.matches(shape, values, witness, label, stats):
                    raise Fault("replay_mismatch", "configured witness")
                stats["differences"] += 1
                self.events.append(
                    dict(
                        target=old,
                        api=shape.name,
                        code="behavior_change",
                        inputs=witness,
                        replayed=True,
                    )
                )
                obs.add(witness, label)
                if self.probe:
                    obs.adjacent()
                continue
            candidate = resolve(
                dict(format=1, entry=new, bindings={**self.library, new: replacement})
            )
            proof = self.verify(candidate)
            if proof["status"] == "proved":
                return dict(status="proved", adapter=replacement)
            detail = proof.get("detail", {})
            if proof.get("binding") == new and detail.get("code") == "insufficient_contract":
                stats["abstract"] += 1
                self.events.append(dict(target=old, api=shape.name, code="insufficient_contract"))
                continue
            return proof
        return dict(status="unknown", code="search_exhausted")


class Fallback(Configured):
    """Preserve the previous work and deadline on restarting the fit."""

    restart_at = None

    def constraints(self, formula, obs):
        terms = super().constraints(formula, obs)
        if self.restart_at is not None:
            terms.append(z.ForAll(formula.enc.x, z.Implies(formula.given, formula.claim)))
        return terms

    def candidates(self, obs):
        for proposal in super().candidates(obs):
            if obs.stats["proposals"] + (self.restart_at or 0) >= MAX_PROPOSALS:
                raise Fault("limit", resource="settings proposals")
            yield proposal

    def search(self, old, new):
        self.probe = True
        self.restart_at = None
        try:
            result = super().search(old, new)
            if result.get("code") != "search_exhausted":
                return result
        except Fault as e:
            if e.code != "limit" or e.info.get("resource") != "settings tests":
                raise
            result = {"status": "unknown", **e.json()}
        previous = self.stats[old]
        if previous["proposals"] >= MAX_PROPOSALS:
            return result
        self.restart_at = previous["proposals"]
        self.probe = False
        try:
            return super().search(old, new)
        finally:
            stats = self.stats[old]
            stats["restarted"] = 1
            for key, count in previous.items():
                if key == "examples":
                    stats[key] = max(stats[key], count)
                else:
                    stats[key] += count
