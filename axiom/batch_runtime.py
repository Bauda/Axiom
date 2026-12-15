"""Materializing reference semantics, independent from fused loops and radix passes."""

import itertools
import struct

from .batch import FORMATS, maximum
from .core import Fault
from .evaluate import evaluate

WIRE = {"u8": "B", "u16le": "<H", "u16be": ">H", "u32le": "<I", "u32be": ">I"}


def encode(fmt, values):
    width = FORMATS[fmt]
    result = bytearray(width * len(values))
    pack = struct.Struct(WIRE[fmt]).pack_into
    high = maximum(fmt)
    for i, x in enumerate(values):
        if type(x) is not int or not 0 <= x <= high:
            raise Fault("overflow", "output", expected=fmt)
        pack(result, i * width, x)
    return bytes(result)


def decode(batch, data):
    width = FORMATS[batch.input]
    if len(data) > batch.limit * width:
        raise Fault("limit", "input", resource="records")
    if len(data) % width:
        raise Fault("input", "input", expected=batch.input)
    return [x for (x,) in struct.iter_unpack(WIRE[batch.input], data)]


def check_state(stage, acc, at):
    if not evaluate(stage.invariant, (acc,), at):
        raise Fault("invariant", at, acc=acc)


def transform(stage, items, at):
    op = stage.op
    match op:
        case "map":
            return [evaluate(stage.value, (x,), at) for x in items]
        case "where":
            return [x for x in items if evaluate(stage.value, (x,), at)]
        case "unique":
            return [x for x, _ in itertools.groupby(items)]
        case "take":
            return items[: stage.value]
        case "sort":
            return sorted(items, reverse=stage.value == "desc")
        case "group":

            def key(x):
                k = evaluate(stage.value, (x,), at)
                if not 0 <= k < stage.argument:
                    raise Fault("batch_group", at, key=k)
                return k

            return sorted(items, key=key)
        case "scan" | "reduce":
            acc = stage.argument
            check_state(stage, acc, at + "/initial")
            out = []
            for x in items:
                acc = evaluate(stage.value, (x, acc), at)
                check_state(stage, acc, at + "/invariant")
                if op == "scan":
                    out.append(acc)
            return [acc] if op == "reduce" else out
        case _:
            raise Fault("inconsistent", at)


def execute(batch, data):
    values = decode(batch, data)
    for i, stage in enumerate(batch.stages):
        values = transform(stage, values, f"stage/{i}")
    for x in values:
        if not evaluate(batch.ensures, (x,), "ensures"):
            raise Fault("postcondition", "ensures", x=x)
    return encode(batch.output, values)
