"""Pointwise refinement and inductive accumulator checks for bounded pipelines."""

from . import VERSION
from .batch import ELEMENT, maximum
from .batch_runtime import encode, execute, transform
from .core import TRUE, Definition, Fault, digest
from .evaluate import evaluate
from .verify import Budget, Encoder, domain, from_bits, z


class Proof:
    def __init__(self, batch, items, budget):
        self.batch = batch
        self.items = items
        self.budget = budget
        self.enc = Encoder(Definition("element", ELEMENT, "bool", TRUE, TRUE, TRUE))
        self.domain = z.And(self.enc.domain, self.enc.x[0] <= maximum(batch.input))

    def prove(self, at, kind, condition, env, replay):
        item = {"at": at, "kind": kind, "status": "unknown"}
        self.items.append(item)
        model = self.budget.query(self.domain, z.Not(condition))
        if model is not None:
            values = self.enc.concrete(model, env)
            try:
                failed = replay(values)
            except Fault as e:
                failed = (e.at, e.code) == (at, kind)
            if not failed:
                item["status"] = "inconsistent"
                raise Fault("replay_mismatch", at, kind=kind)
            item["status"] = "refuted"
            raise Fault(kind, at, witness=values, replayed=True, reachable="unknown")
        item["status"] = "proved"

    def term(self, expr, at, *env):
        value = self.enc.expr(expr, env, at)

        def replay(args):
            evaluate(expr, args, at)
            return False

        for goal in self.enc.goals:
            self.prove(goal.path, goal.code, goal.condition, env, replay)
            self.items[-1]["op"] = goal.op
        self.enc.goals.clear()
        return value

    def accumulator(self, i, stage, x):
        at = f"stage/{i}"
        acc = z.Int(f"acc_{i}")
        self.domain = z.And(self.domain, domain(acc, "u32"))
        valid = self.term(stage.invariant, at + "/old", acc)
        self.prove(
            at + "/initial",
            "invariant",
            z.substitute(valid, (acc, z.IntVal(stage.argument))),
            (z.IntVal(stage.argument),),
            lambda args: not evaluate(stage.invariant, args),
        )
        self.domain = z.And(self.domain, valid)
        updated = self.term(stage.value, at, x, acc)
        holds = self.term(stage.invariant, at + "/invariant", updated)
        self.prove(
            at + "/invariant",
            "invariant",
            holds,
            (updated,),
            lambda args: not evaluate(stage.invariant, args),
        )
        if stage.op == "reduce":
            # The final state may be the initial value even with no incoming element.
            # Forget the step and every restriction on the preceding stream.
            self.domain = z.And(domain(acc, "u32"), valid)
            return acc
        return updated

    def witnesses(self):
        """Concrete survivors prove existence only. A failing example can refute a claim."""
        values = list(self.batch.sample)
        observed = {}
        for i, stage in enumerate(self.batch.stages):
            try:
                values = transform(stage, values, f"stage/{i}")
            except Fault:
                # The symbolic path will diagnose arithmetic or invariant failures.
                return observed
            if stage.op == "where" and values:
                observed[i] = values[0]
        observed["final"] = values
        return observed

    def word_fact(self, x, value):
        # Unsigned BV2Int on at most 32 bits is intrinsically in [0, 2^32).
        # Preserve that fact explicitly when binding the fresh integer alias.
        if from_bits(value) and value.arg(0).size() <= 32:
            self.domain = z.And(self.domain, domain(x, "u32"))

    def retain(self, fits):
        # This fresh theorem only applies to the very same output variable.
        self.domain = z.And(self.domain, fits)

    def verify(self):
        batch = self.batch
        observed = self.witnesses()
        x = self.enc.x[0]
        for i, stage in enumerate(batch.stages):
            at = f"stage/{i}"
            if stage.op == "where":
                self.domain = z.And(self.domain, self.term(stage.value, at, x))
                ok = i in observed or self.budget.query(self.domain) is not None
                self.items.append(
                    {
                        "at": at,
                        "kind": "abstract_feasibility",
                        "basis": "sample" if i in observed else "solver",
                        "status": "proved" if ok else "refuted",
                    }
                )
                if not ok:
                    raise Fault("vacuous", at)
            elif stage.op == "group":
                key = self.term(stage.value, at, x)
                self.prove(
                    at,
                    "batch_group",
                    z.And(key >= 0, key < stage.argument),
                    (key,),
                    lambda args, n=stage.argument: not 0 <= args[0] < n,
                )
            elif stage.op in ("map", "scan", "reduce"):
                value = (
                    self.term(stage.value, at, x)
                    if stage.op == "map"
                    else self.accumulator(i, stage, x)
                )
                # Keep the expression DAG small across repeated updates.
                x = z.Int(f"value_{i}")
                self.domain = z.And(self.domain, x == value)
                self.word_fact(x, value)
            # Sorting, grouping and subsequences preserve element facts.
        high = maximum(batch.output)
        fits = z.And(x >= 0, x <= high)
        self.prove(
            "output",
            "overflow",
            fits,
            (x,),
            lambda args: not 0 <= args[0] <= high,
        )
        self.retain(fits)
        post = self.term(batch.ensures, "ensures", x)
        for value in observed.get("final", ()):
            if not evaluate(batch.ensures, (value,), "ensures"):
                self.items.append(
                    {
                        "at": "ensures",
                        "kind": "postcondition",
                        "status": "refuted",
                        "basis": "sample",
                    }
                )
                raise Fault(
                    "postcondition", "ensures", witness=(value,), replayed=True, reachable="sample"
                )
        self.prove(
            "ensures", "postcondition", post, (x,), lambda args: not evaluate(batch.ensures, args)
        )
        data = encode(batch.input, batch.sample)
        try:
            result = execute(batch, data)
        except Fault as e:
            raise Fault("replay_mismatch", "sample", observed=e.json()) from e
        if not result:
            raise Fault("vacuous", "sample", expected="sample with nonempty output")
        return {"input_hex": data.hex(), "output_hex": result.hex()}


def verify_batch(batch, timeout_ms=10000):
    budget = Budget(timeout_ms)
    items = []
    solver = z.get_version_string() if z else None
    key = digest("batch-proof-v1", [batch.identity, batch.sample, VERSION, solver, timeout_ms])

    def finish(status, **extra):
        return {
            "status": status,
            "key": key,
            "solver": solver,
            "solver_calls": budget.calls,
            "ms": budget.elapsed_ms,
            "timeout_ms": timeout_ms,
            "scope": "scalar safety, grouping keys, accumulator invariants and each emitted value",
            "assumptions": [
                "well-framed bounded input or rejection",
                "trusted sequence operations and private nonoverlapping buffers",
                "allocation may fail before output",
            ],
            "obligations": items,
            **extra,
        }

    if z is None:
        return finish("unsupported", code="solver_missing")
    try:
        sample = Proof(batch, items, budget).verify()
        return finish("proved", sample=sample)
    except Fault as e:
        status = "refuted"
        if e.code == "replay_mismatch":
            status = "inconsistent"
        elif e.code in ("solver_unknown", "timeout"):
            status = "unknown"
        return finish(status, **e.json())
    except z.Z3Exception:
        return finish("unknown", code="solver_error")
