"""Check programs against interfaces. Only verified groups can close assumptions."""

import hashlib
import time
from functools import lru_cache
from pathlib import Path

from .core import Fault, digest
from .modules import execute
from .store import policy
from .verify import Budget, Encoder, domain, variable, verify, z


@lru_cache(maxsize=1)
def module_policy():
    files = [
        Path(__file__),
        Path(__file__).with_name("modules.py"),
        Path(__file__).with_name("revision.py"),
    ]
    return digest(
        "modular-policy", [policy(), *[hashlib.sha256(p.read_bytes()).hexdigest() for p in files]]
    )


class Failure(Exception):
    def __init__(self, result):
        self.result = result


def obligations(module, name, timeout_ms):
    routine = module.units[name]
    d = routine.signature
    if not routine.steps and not routine.tail:
        return verify(routine.as_scalar(), timeout_ms)
    if z is None:
        return {"status": "unsupported", "code": "solver_missing", "solver_calls": 0}
    budget = Budget(timeout_ms)
    proved = []
    enc = Encoder(d)
    given = [enc.domain]
    summaries = []

    def prove(at, code, condition):
        model = budget.query(*given, z.Not(condition))
        if model is not None:
            args = enc.concrete(model, enc.x)
            evidence = dict(witness=dict(zip(d.names, args, strict=True)), at=at, code=code)
            try:
                execute(module, args, name)
            except Fault as e:
                if e.code == code:
                    raise Failure(
                        {**evidence, "status": "refuted", "replayed": True, "observed": e.json()}
                    ) from e
                if not summaries:
                    raise Failure(
                        {
                            **evidence,
                            "status": "inconsistent",
                            "code": "replay_mismatch",
                            "observed": e.json(),
                        }
                    ) from e
                raise Failure(
                    {
                        **evidence,
                        "status": "refuted",
                        **e.json(),
                        "replayed": True,
                        "symbolic": {"code": code, "at": at},
                    }
                ) from e
            if not summaries:
                raise Failure({**evidence, "status": "inconsistent", "code": "replay_mismatch"})
            # A legal implementation could behave this way under the published
            # interface. The concrete program did not. Never claim a concrete bug.
            outputs = enc.concrete(model, [v for _, v in summaries])
            raise Failure(
                {
                    **evidence,
                    "status": "unknown",
                    "code": "insufficient_contract",
                    "obligation": code,
                    "replayed": False,
                    "abstract_results": dict(zip((k for k, _ in summaries), outputs, strict=True)),
                }
            )
        proved.append({"at": at, "kind": code, "status": "proved"})

    def checked(e, env, at, active=True):
        value = enc.expr(e, env, at, active)
        for goal in enc.goals:
            prove(goal.path, goal.code, goal.condition)
        enc.goals.clear()
        return value

    def call(step, env, at, active=True, tail=False):
        target = module.units[step.target].signature
        args = tuple(checked(e, env, f"{at}/{j}", active) for j, e in enumerate(step.args))
        pre = checked(target.pre, args, at + "/pre", active)
        prove(at + "/pre", "precondition", z.Implies(active, pre))
        if tail:
            prove("tail/0", "decrease", z.Implies(active, args[0] < enc.x[0]))
        result = variable("output_" + str(len(summaries)), step.ret)
        summaries.append((at, result))
        post = enc.expr(target.post, (*args, result), at + "/post")
        relation = z.And(domain(result, step.ret), *[g.condition for g in enc.goals], post)
        enc.goals.clear()
        given.append(z.Implies(active, relation))
        return result

    try:
        pre = checked(d.pre, enc.x, "pre")
        given.append(pre)
        if budget.query(*given) is None:
            raise Failure({"status": "refuted", "code": "vacuous", "at": "pre"})
        proved.append({"at": "pre", "kind": "nonempty", "status": "proved"})
        env = enc.x
        for i, step in enumerate(routine.steps):
            env = (*env, call(step, env, f"let/{i}"))
        if routine.tail:
            take = checked(routine.guard, env, "guard")
            nxt = call(routine.tail, env, "tail", take, tail=True)
            result = z.If(take, nxt, checked(routine.body, env, "body", z.Not(take)))
        else:
            result = checked(routine.body, env, "body")
        post = checked(d.post, (*enc.x, result), "post")
        prove("post", "postcondition", post)
        outcome = {"status": "proved"}
    except Failure as err:
        outcome = err.result
    except Fault as err:
        outcome = {"status": "unknown", **err.json()}
    except z.Z3Exception:
        outcome = {"status": "unknown", "code": "solver_error"}
    return {
        **outcome,
        "scope": "modular",
        "solver_calls": budget.calls,
        "ms": budget.elapsed_ms,
        "obligations": proved,
        "assumed_interfaces": [step.interface for step in routine.steps]
        + ([routine.tail.interface] if routine.tail else []),
    }


class Engine:
    """Process-local proof set. No serialized status, supplied hash or solver result is trusted."""

    def __init__(self, timeout_ms=3000):
        self.timeout_ms = timeout_ms
        self._proved = frozenset()

    def verify(self, module, *, deadline=None):
        start = time.monotonic()
        checks = hits = calls = 0
        complete = set()
        policy_id = module_policy()
        keys = {}

        def report(status, **more):
            return {
                "status": status,
                "snapshot": module.snapshot,
                "linked": module.identity,
                "units": len(module.units),
                "checked": checks,
                "reused": hits,
                "solver_calls": calls,
                "policy": policy_id,
                "ms": round(1000 * (time.monotonic() - start), 3),
                **more,
            }

        if z is None:
            return report("unsupported", code="solver_missing")
        for name in module.order:
            unit = module.units[name]
            key = digest("modular-proof", [policy_id, unit.identity, self.timeout_ms])
            if key in self._proved or key in complete:
                hits += 1
            else:
                timeout = self.timeout_ms
                if deadline is not None:
                    timeout = min(timeout, int((deadline - time.monotonic()) * 1000))
                    if timeout <= 0:
                        return report("unknown", code="timeout", binding=name)
                result = obligations(module, name, timeout)
                calls += result.get("solver_calls", 0)
                checks += 1
                if result["status"] != "proved":
                    return report(
                        result["status"],
                        code=result.get("code", "unverified"),
                        binding=name,
                        detail=result,
                    )
            complete.add(key)
            keys[name] = key
        # Every ordinary assumption is backed by the pinned callee. All tail
        # members check their induction steps before the group can be accepted.
        self._proved = frozenset(complete)
        return report("proved", key=digest("linked-proof", [module.snapshot, keys]), proofs=keys)
