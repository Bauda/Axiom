"""Offline owner interface for a closed, single-document collection of definitions."""

import json
import sys
from pathlib import Path

from .core import Fault
from .modular import Engine
from .modules import MAX_MODULE_BYTES, execute, resolve
from .session import unique


def document(path):
    if path == "-":
        data = sys.stdin.buffer.read(MAX_MODULE_BYTES + 1)
    else:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_MODULE_BYTES + 1)
    if len(data) > MAX_MODULE_BYTES:
        raise Fault("limit", resource="module bytes")
    try:
        doc = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
        return doc
    except (ValueError, RecursionError) as err:
        raise Fault("module_shape", expected="UTF-8 JSON with distinct keys") from err


def read_examples(path, module_path):
    from .session import MAX_LINE, decode

    if path == "-":
        if module_path == "-":
            raise Fault("usage", expected="only one stdin input")
        data = sys.stdin.buffer.read(MAX_LINE + 1)
    else:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_LINE + 1)
    value = decode(data.removeprefix(b"\xef\xbb\xbf"))
    if value is None:
        raise Fault("example_conflict", expected="examples")
    return value


def read(path):
    return resolve(document(path))


def report(result):
    return {k: v for k, v in result.items() if k != "proofs"}


def impact(before, after):
    engine = Engine()
    left = engine.verify(before)
    if left["status"] != "proved":
        raise Fault("unverified", "before", detail=report(left))
    right = engine.verify(after)
    names = before.units.keys() & after.units.keys()
    return {
        **report(right),
        "before": before.snapshot,
        "added": sorted(after.units.keys() - names),
        "removed": sorted(before.units.keys() - names),
        "interfaces": sorted(
            n
            for n in names
            if before.units[n].signature.interface != after.units[n].signature.interface
        ),
        "local": sorted(n for n in names if before.units[n].identity != after.units[n].identity),
        "relink": sorted(n for n in names if before.linked[n] != after.linked[n]),
    }


def command(args, argument):
    match args:
        case ["check", path]:
            m = read(path)
            return dict(
                status="typed",
                snapshot=m.snapshot,
                entry=m.entry,
                units=len(m.units),
                linked=m.identity,
                visits=m.visits[m.entry],
            )
        case ["edit", path, name, text] | ["edit", path, name, text, "-o", _]:
            from .revision import edit_formula

            return edit_formula(document(path), name, text, args[-1] if len(args) == 6 else None)
        case ["revise", path, name] | ["revise", path, name, "-o", _]:
            if path == "-":
                raise Fault("usage", expected="module revise needs a file and commands on stdin")
            from .revision import serve

            return serve(
                document(path),
                name,
                args[-1] if len(args) == 5 else None,
                sys.stdin.buffer,
                sys.stdout,
            )
        case ["retire", path, old, "--using", library, "--as", destination, *rest]:
            from .retire import retire

            defaults = rest[:1] == ["--defaults"]
            if defaults:
                rest = rest[1:]
            output = None
            if len(rest) == 2 and rest[0] == "-o":
                output = rest[1]
            elif rest:
                raise Fault(
                    "usage",
                    expected="module retire FILE OLD --using LIB --as DEST [--defaults] [-o NEW]",
                )
            return retire(document(path), old, library, destination, output, defaults=defaults)
        case ["compose", path, name] | ["compose", path, name, "-o", _]:
            from .compose import compose

            return compose(document(path), name, args[-1] if len(args) == 5 else None)
        case ["suggest", path, name, examples] | ["suggest", path, name, examples, "--hint", _]:
            from .wiring import suggest

            rows = read_examples(examples, path)
            return suggest(document(path), name, rows, hint=args[-1] if len(args) == 6 else None)
        case ["connect", path, name, expression, *rest]:
            from .wiring import connect

            rows = output = None
            if len(rest) >= 2 and rest[0] == "--examples":
                rows = read_examples(rest[1], path)
                rest = rest[2:]
            if len(rest) == 2 and rest[0] == "-o":
                output = rest[1]
            elif rest:
                raise Fault(
                    "usage", expected="module connect FILE NAME EXPR [--examples CASES] [-o NEW]"
                )
            return connect(document(path), name, expression, rows, output)
        case ["compare", before, after] if not (before == after == "-"):
            from .module_relation import compare_modules

            return compare_modules(read(before), read(after))
        case ["verify", path]:
            return report(Engine().verify(read(path)))
        case ["run", path, *values]:
            return dict(status="tested", result=execute(read(path), tuple(map(argument, values))))
        case ["impact", a, b] if not (a == b == "-"):
            return impact(read(a), read(b))
        case ["build", path, "-o", out]:
            from .module_native import build_module

            return build_module(read(path), out)
        case ["inspect", path, ("ir" | "optimized" | "assembly") as view]:
            from .module_native import compile_module

            obj = compile_module(read(path))
            return {
                "object": obj.metadata,
                view: {
                    "ir": obj.source_ir,
                    "optimized": obj.optimized_ir,
                    "assembly": obj.assembly,
                }[view],
            }
        case _:
            raise Fault(
                "usage",
                expected="module check, verify, run, impact, compare, edit, revise, compose, retire, suggest, connect, build or inspect",
            )
