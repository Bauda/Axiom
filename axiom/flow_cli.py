"""Owner commands for closed row machines. Grant stream handles explicitly."""

import sys
from dataclasses import replace
from pathlib import Path

from .core import Fault
from .flow import MAX_SOURCE, STDIO, expression, names, parse_flow
from .flow_runtime import Machine, sample_frame, serve
from .flow_verify import verify_flow
from .revision import write_new


def read(path):
    if path == "-":
        data = sys.stdin.buffer.read(MAX_SOURCE + 1)
    else:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_SOURCE + 1)
    if len(data) > MAX_SOURCE:
        raise Fault("limit", "flow", resource="source")
    return parse_flow(data.decode("utf-8-sig"))


def proved(flow):
    proof = verify_flow(flow)
    if proof["status"] != "proved":
        raise Fault("unverified", "flow", detail=proof)
    return proof["key"]


def edit(flow, rule, slot, formula):
    pos = next((i for i, r in enumerate(flow.rules) if r.name == rule), None)
    if pos is None:
        raise Fault("unbound", "rule", name=rule[:64])
    r = flow.rules[pos]
    op, _, field = slot.partition(".")
    if slot == "when" and pos != len(flow.rules) - 1:
        updated = replace(r, guard=expression(formula, flow.scope, "bool", slot))
    elif op == "set" and field in names(flow.cells):
        idx = names(flow.cells).index(field)
        writes = dict(r.writes)
        if idx not in writes:
            raise Fault("permission", "set")
        writes[idx] = expression(formula, flow.scope, flow.cells[idx][1], slot)
        updated = replace(r, writes=tuple(sorted(writes.items())))
    elif op == "emit" and field in names(flow.outputs):
        idx = names(flow.outputs).index(field)
        outputs = list(r.emits)
        outputs[idx] = expression(formula, flow.committed, flow.outputs[idx][1], slot)
        updated = replace(r, emits=tuple(outputs))
    else:
        raise Fault("permission", "flow")
    candidate = replace(flow, rules=(*flow.rules[:pos], updated, *flow.rules[pos + 1 :]))
    rebuilt = parse_flow(candidate.source())
    if rebuilt != candidate or rebuilt.interface != flow.interface:
        raise Fault("inconsistent", "flow")
    return rebuilt


def change(flow, rule, slot, formula, output=None):
    before = proved(flow)
    candidate = edit(flow, rule, slot, formula)
    after = proved(candidate)
    receipt = {
        "status": "proved",
        "before": flow.identity,
        "after": candidate.identity,
        "interface": flow.interface,
        "before_proof": before,
        "proof": after,
        "rule": rule,
        "slot": slot,
    }
    if output is None:
        return {**receipt, "source": candidate.source()}
    try:
        write_new(Path(output), candidate.source().encode())
    except FileExistsError as e:
        raise Fault("output_exists") from e
    return {**receipt, "status": "saved"}


def command(args):
    match args:
        case ["check", path]:
            return {"status": "typed", **read(path).summary()}
        case ["verify", path]:
            return verify_flow(read(path))
        case ["fmt", path]:
            return {"source": read(path).source()}
        case ["sample", path]:
            flow = read(path)
            proof = proved(flow)
            data = sample_frame(flow)
            return {
                "status": "tested",
                "proof": proof,
                "input": data.decode() + "\n",
                "output": Machine(flow).apply(data).decode(),
            }
        case ["locate", path, cases]:
            from .policy_examples import locate
            from .policy_menu import MAX_LINE, load

            return locate(read(path), load(cases, MAX_LINE))
        case ["suggest", path, cases, ("--local" | "--relative") as flag] | [
            "suggest",
            path,
            cases,
            ("--local" | "--relative") as flag,
            "-o",
            _,
        ]:
            from .policy_menu import offer

            return offer(read(path), cases, args[5] if len(args) == 6 else None, strategy=flag[2:])
        case ["suggest", path, cases] | ["suggest", path, cases, "-o", _]:
            from .policy_menu import offer

            return offer(read(path), cases, args[4] if len(args) == 5 else None)
        case ["pick", path, cases, menu, index, "-o", out]:
            from .policy_menu import pick

            return pick(read(path), cases, menu, index, out)
        case ["compare", a, b, *options] if not (a == b == "-"):
            from .flow_relation import compare_flows
            from .migrate import flags

            adapter, guard = flags(read(a), read(b), options, migration=False)
            return compare_flows(adapter, guard)
        case ["migrate", a, b, log, "-o", out, *options] if not (a == b == "-"):
            from .migrate import flags, migrate

            adapter, tip = flags(read(a), read(b), options, migration=True)
            return migrate(adapter, log, out, tip)
        case ["journal", path, *parts]:
            from .durable import manage

            return manage(read(path), parts)
        case ["run", path, "--stdio", "--journal", journal, *options] if path != "-":
            from .durable import run

            native = options[:1] == ["--native"]
            if native:
                options = options[1:]
            if options and (len(options) != 2 or options[0] != "--expect"):
                raise Fault("usage", expected="axc docs get flow.run")
            streams = dict(zip(STDIO, [sys.stdin.buffer, sys.stdout.buffer], strict=True))
            run(
                read(path),
                journal,
                streams,
                native=native,
                expected=options[-1] if options else None,
            )
            return None
        case ["run", path, "--stdio"] if path != "-":
            flow = read(path)
            proved(flow)
            serve(flow, dict(zip(STDIO, [sys.stdin.buffer, sys.stdout.buffer], strict=True)))
            return None
        case ["edit", path, rule, slot, formula] | ["edit", path, rule, slot, formula, "-o", _]:
            return change(read(path), rule, slot, formula, args[-1] if len(args) == 7 else None)
        case ["build", path, "-o", out] | ["build", path, "-o", out, "--guarded"]:
            from .flow_native import build_flow

            return build_flow(read(path), out, policy="guarded" if len(args) == 5 else "proved")
        case ["inspect", path, ("ir" | "optimized" | "assembly") as view, *flags] if flags in (
            [],
            ["--guarded"],
        ):
            from .flow_native import compile_flow

            obj = compile_flow(read(path), policy="guarded" if flags else "proved", owned=True)
            return {
                "object": obj.metadata,
                view: {
                    "ir": obj.source_ir,
                    "optimized": obj.optimized_ir,
                    "assembly": obj.assembly,
                }[view],
            }
        case _:
            raise Fault("usage", expected="axc docs get language.flow")
