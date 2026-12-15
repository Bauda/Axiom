"""Owner entry point for typed binary transformations."""

import sys
from dataclasses import replace
from pathlib import Path

from .batch import FORMATS, formula, parse_batch
from .batch_runtime import execute
from .batch_verify import verify_batch
from .core import Expr, Fault
from .flow import MAX_SOURCE
from .revision import write_new


def read(path):
    if path == "-":
        source = sys.stdin.buffer.read(MAX_SOURCE + 1)
    else:
        with Path(path).open("rb") as stream:
            source = stream.read(MAX_SOURCE + 1)
    if len(source) > MAX_SOURCE:
        raise Fault("limit", "batch", resource="source")
    return parse_batch(source.decode("utf-8-sig"))


def proved(batch):
    proof = verify_batch(batch)
    if proof["status"] != "proved":
        raise Fault("unverified", "batch", detail=proof)
    return proof


def change(batch, name, text, output=None):
    before = proved(batch)
    stages = list(batch.stages)
    pos = next((i for i, s in enumerate(stages) if s.name == name), None)
    if pos is None:
        raise Fault("unbound", "stage", name=name[:64])
    stage = stages[pos]
    if not isinstance(stage.value, Expr):
        raise Fault("permission", "stage", expected="map, where, group, scan or reduce")
    stages[pos] = replace(stage, value=formula(stage.op, text, f"stage/{pos}"))
    candidate = replace(batch, stages=tuple(stages))
    if parse_batch(candidate.source()) != candidate or batch.interface != candidate.interface:
        raise Fault("inconsistent", "batch")
    after = proved(candidate)
    receipt = {
        "status": "proved",
        "before": batch.identity,
        "after": candidate.identity,
        "before_proof": before["key"],
        "proof": after["key"],
        "interface": batch.interface,
        "stage": name,
        "sample": after["sample"],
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
            return verify_batch(read(path))
        case ["fmt", path]:
            return {"source": read(path).source()}
        case ["sample", path]:
            proof = proved(read(path))
            return {"status": "tested", "proof": proof["key"], **proof["sample"]}
        case ["edit", path, name, text] | ["edit", path, name, text, "-o", _]:
            return change(read(path), name, text, args[5] if len(args) == 6 else None)
        case ["run", path, "--stdio"] if path != "-":
            batch = read(path)
            proved(batch)
            data = sys.stdin.buffer.read(batch.limit * FORMATS[batch.input] + 1)
            result = execute(batch, data)
            if sys.stdout.buffer.write(result) != len(result):
                raise Fault("io", "output")
            sys.stdout.buffer.flush()
            return None
        case ["build", path, "-o", out] | ["build", path, "-o", out, "--guarded"]:
            from .batch_native import build_batch

            return build_batch(read(path), out, policy="guarded" if len(args) == 5 else "proved")
        case ["inspect", path, ("ir" | "optimized" | "assembly") as view, *flags] if flags in (
            [],
            ["--guarded"],
        ):
            from .batch_native import compile_batch

            obj = compile_batch(read(path), policy="guarded" if flags else "proved")
            return {
                "object": obj.metadata,
                view: {
                    "ir": obj.source_ir,
                    "optimized": obj.optimized_ir,
                    "assembly": obj.assembly,
                }[view],
            }
        case _:
            raise Fault("usage", expected="axc docs get language.batch")
