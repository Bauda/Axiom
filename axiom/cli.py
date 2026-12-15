"""Single-document CLI. No diagnostic logging on stdout."""

import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from . import VERSION
from .core import Fault
from .evaluate import run
from .parse import MAX_BYTES, parse


def read_source(path):
    if path == "-":
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with Path(path).open("rb") as f:
            data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise Fault("limit", resource="source")
    return data.decode("utf-8-sig")


def argument(s):
    if s in ("true", "false"):
        return s == "true"
    if re.fullmatch(r"0|-?[1-9][0-9]{0,19}", s):
        return int(s)
    raise Fault("input", "arguments")


def dispatch(args):
    match args:
        case ["version" | "--version"]:
            return {"version": VERSION}
        case [] | ["--help"]:
            from .reference import lookup

            return lookup()
        case ["docs", *parts]:
            from .reference import command

            return command(parts)
        case ["protocol"]:
            from .session import protocol

            return protocol()
        case ["batch", *parts]:
            from .batch_cli import command

            return command(parts)
        case ["flow", *parts]:
            from .flow_cli import command

            return command(parts)
        case ["module", *parts]:
            from .module_cli import command

            return command(parts, argument)
        case ["store", *parts]:
            from .workspace import administer

            return administer(parts, read_source)
        case ["check", path]:
            d = parse(read_source(path))
            return {"status": "draft" if d.holes else "typed", "holes": d.holes, "id": d.identity}
        case ["verify", path, *options]:
            finite = options[:1] == ["--enumerate"]
            if finite:
                options = options[1:]
            if options and (len(options) != 2 or options[0] != "--timeout-ms"):
                raise Fault("usage", hint="verify FILE [--enumerate] [--timeout-ms 0..60000]")
            timeout = 3000 if not options else argument(options[1])
            if type(timeout) is not int or not 0 <= timeout <= 60000:
                raise Fault("usage", hint="--timeout-ms 0..60000")
            definition = parse(read_source(path))
            if finite:
                from .exhaustive import complete

                return complete(definition, timeout)
            from .verify import verify

            return verify(definition, timeout)
        case ["fmt", path]:
            return {"source": parse(read_source(path)).source()}
        case ["solve", path] | ["solve", path, "--preserve", _]:
            from .synthesis import solve

            old = parse(read_source(args[-1])) if len(args) == 4 else None
            return solve(parse(read_source(path)), old)
        case ["compare", before, after] | ["compare", before, after, "--except", _]:
            from .relate import compare

            return compare(
                parse(read_source(before)),
                parse(read_source(after)),
                "false" if len(args) == 3 else args[-1],
            )
        case ["grammar", path]:
            from .grammar import gbnf

            d = parse(read_source(path))
            return {"format": "gbnf", "base": d.identity, "depth": 5, "grammar": gbnf(d)}
        case ["grammar", path, "--delta"]:
            from .grammar import delta_grammar

            d = parse(read_source(path))
            return {
                "format": "gbnf",
                "base": d.identity,
                "mode": "delta",
                "grammar": delta_grammar(d),
            }
        case ["put", path, mode, expression] if mode in (
            "--math",
            "--infix",
            "--prefix",
            "--function",
            "--delta",
        ):
            from .familiar import revise
            from .projection import exact, infix

            base = parse(read_source(path))
            if mode in ("--math", "--function", "--delta"):
                if mode == "--math":
                    d, evidence = exact(base, expression)
                else:
                    if expression == "-":
                        if path == "-":
                            raise Fault("usage", hint="stdin can supply only one input")
                        expression = read_source("-")
                    d, evidence = revise(base, expression, delta=mode == "--delta")
                return {
                    "status": "proved",
                    "source": d.source(),
                    "id": d.identity,
                    "evidence": evidence,
                }
            d = infix(base, expression) if mode == "--infix" else base.put(expression)
            return {
                "status": "draft" if d.holes else "typed",
                "source": d.source(),
                "id": d.identity,
                "holes": d.holes,
            }
        case ["build", path, "-o", output] | ["build", path, "-o", output, "--guarded"]:
            from .native import build

            return build(
                parse(read_source(path)), output, policy="guarded" if len(args) == 5 else "simplify"
            )
        case ["demo", name]:
            from .demo import tutorial

            return tutorial(name)
        case ["inspect", path, ("ir" | "optimized" | "assembly") as view]:
            from .native import compile_object

            obj = compile_object(parse(read_source(path)))
            return {
                "object": obj.metadata,
                view: {
                    "ir": obj.source_ir,
                    "optimized": obj.optimized_ir,
                    "assembly": obj.assembly,
                }[view],
            }
        case ["run", path, *values]:
            result = run(parse(read_source(path)), tuple(map(argument, values)))
            return {"status": "tested", "result": result}
        case _:
            raise Fault("usage", hint="axc docs start")


def main():
    args = sys.argv[1:]
    if args[-1:] == ["--json"]:
        args.pop()
    try:
        if args[:1] == ["session"]:
            from .session import serve

            return serve(args[1:], sys.stdin.buffer, sys.stdout)
        doc = dispatch(args)
        if doc is None:  # A streaming command already emitted its individual replies.
            return 0
        code = {"refuted": 3, "unsupported": 3, "unknown": 3, "inconsistent": 5}.get(
            doc.get("status"), 0
        )
        if doc.get("code") in ("solver_missing", "solver_error"):
            code = 4
    except Fault as e:
        doc, code = e.json(), 2
        if e.code in ("unverified", "intent_unproved", "contract_unproved"):
            code = 3
            if e.info["detail"].get("code") in ("solver_missing", "solver_error"):
                code = 4
        elif e.code in (
            "linker_missing",
            "link_error",
            "backend_missing",
            "native_unsupported",
            "object_format",
        ):
            code = 4
        elif e.code in ("inconsistent", "comparison"):
            code = 5
        elif e.code == "conflict":
            code = 6
        elif e.code in ("corrupt_store", "store_policy", "store_version") or e.code.startswith(
            "journal_"
        ):
            code = 4
    except subprocess.SubprocessError as e:
        doc, code = {"code": "tool_failure", "reason": type(e).__name__}, 4
    except sqlite3.Error as e:
        doc, code = {"code": "storage", "reason": getattr(e, "sqlite_errorname", "sqlite")}, 4
    except (OSError, UnicodeError) as e:
        doc, code = {"code": "io", "reason": type(e).__name__}, 4
    stream = (
        sys.stderr
        if args[:2] in (["flow", "run"], ["batch", "run"]) and "--stdio" in args
        else sys.stdout
    )
    print(json.dumps(doc, separators=(",", ":"), sort_keys=True), file=stream)
    return code
