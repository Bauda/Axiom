"""Independent finite wire checks. Every test frame is followed by a state observation."""

import json
import re
import struct
import tempfile
from collections import Counter
from pathlib import Path

from axiom.flow import MAX_FRAME, parse_flow
from axiom.flow_runtime import Machine, rejected

from .build import HERE, LFLAGS, compile_c, run
from .check import compare, sha
from .decimal import EXPERIMENTS, compile_variant

COLUMNS = ("amount:u32", "octet:u8", "flag:bool")
MAXIMA = {"amount": 4294967295, "octet": 255, "flag": 1}
SENTINEL = {"amount": b"4294967295", "flag": b"1", "octet": b"255"}


def layout(index):
    fields = COLUMNS[index % 3 :] + COLUMNS[: index % 3]
    text = "text = 8" if index == 3 else ""
    return parse_flow(f"""
flow=1
name="toggle"
schema=7
effects=["read.stdin","write.stdout"]
input="{" ".join(fields)}"
{text}
output="prior:bool value:u32 code:u8 mark:bool"
[[table]]
name="switches"
rows=1
key="0"
fields="bit:bool"
invariant="True"
[[rule]]
name="accept"
when="True"
set.bit="not bit"
emit=["bit","amount","octet","flag"]
""")


def canonical(flow):
    return [b"7", *(SENTINEL[name] for name, _ in flow.inputs), *([b"abc"] if flow.text else [])]


def corpus(flow):
    fields = canonical(flow)
    base = b"\t".join(fields)
    yield from (base[:i] for i in range(len(base) + 1))
    yield base + b"\t"
    yield base + b"\xff"
    tokens = [
        b"",
        b" ",
        b"00",
        b"01",
        b"-1",
        b"+1",
        b" 1",
        b"1 ",
        b"2x",
        b"0\x00",
        b"\r",
        b"\n",
        b"0123456789",
        b"99999999999",
        b"10000000000",
        b"42949672959",
        b"4294967296",
        b"4294967295",
        b"4294967294",
        b"9999999999",
        b"4294967296x",
        b"\xc2\xb2",
        *(str(n).encode() for n in range(270)),
        *(bytes([n]) for n in range(256)),
        *(b"5" + bytes([n]) for n in range(256)),
        *(b"1" * n for n in range(1, 13)),
    ]
    for index in range(4):
        for token in dict.fromkeys(tokens):
            fields = canonical(flow)
            fields[index] = token
            yield b"\t".join(fields)
            # Even a valid-looking last field cannot consume the wrong separator.
            yield b"\t".join(fields[: index + 1])
    if flow.text:
        for value in (
            b"",
            b"abc\t",
            b"abc\0",
            b"abc\r",
            b"123456789",
            b"\xed\xa0\x80",
            b"\xf0\x9f\x8d\x81",
        ):
            yield b"\t".join([*canonical(flow)[:-1], value])


def reference(flow, frame):
    parts = frame.split(b"\t")
    values = {}
    for i, name in enumerate(["schema", *(k for k, _ in flow.inputs)]):
        last = i == 3 and not flow.text
        if i >= len(parts) or last != (i == len(parts) - 1):
            return 10, None
        raw = parts[i]
        if not re.fullmatch(rb"0|[1-9][0-9]{0,9}", raw):
            return 10, None
        value = int(raw)
        if value > MAXIMA.get(name, 4294967295):
            return 12, None
        if i == 0 and value != 7:
            return 11, None
        values[name] = value
    if flow.text:
        if len(parts) != 5 or len(parts[4]) > 8 or any(c in parts[4] for c in b"\0\t\r\n"):
            return 13, None
        try:
            parts[4].decode("utf-8")
        except UnicodeDecodeError:
            return 13, None
    return 0, (values["amount"], values["octet"], values["flag"])


def fixture(flow):
    inputs = bytearray()
    outputs = bytearray()
    counts = Counter()
    machine = Machine(flow)
    bit = 0
    sentinel = b"\t".join(canonical(flow))
    for example in dict.fromkeys(corpus(flow)):
        for frame in (example, sentinel):
            status, parsed = reference(flow, frame)
            counts[status] += 1
            if status:
                expected = rejected(status)
                row = (0, 0, 0, 0)
            else:
                row = (bit, *parsed)
                bit = 1 - bit
                expected = b"\t".join(str(v).encode() for v in row) + b"\n"
            if machine.reply(frame) != expected:
                raise ValueError(("oracle", frame[:64], status))
            inputs.extend(struct.pack("<I", len(frame)))
            inputs.extend(frame)
            outputs.extend(struct.pack("<5I", status, *row))
    outputs.extend(struct.pack("<I", bit))
    return counts, bytes(inputs), bytes(outputs)


def verify(work):
    results = []
    for i in range(4):
        flow = layout(i)
        counts, frames, want = fixture(flow)
        app = f"fixture{i}"
        folder = work / app
        folder.mkdir()
        caller = folder / "caller.o"
        compile_c(
            HERE / "caller.c",
            caller,
            [
                "-DAX_OWNED=1",
                "-DAX_STATE=1",
                "-DAX_OUTPUTS=4",
                f"-DAX_FRAME={MAX_FRAME}",
                f"-DAX_INPUTS={len(flow.event)}",
            ],
        )
        for policy in ("guarded", "proved"):
            for name in ("axiom", *EXPERIMENTS):
                arm = f"{name}-{policy}"
                obj = folder / (arm + ".o")
                obj.write_bytes(compile_variant(flow, name, policy).code)
                run(["cc", str(caller), str(obj), *LFLAGS, "-o", str(folder / (arm + "-kernel"))])
                compare(work, app, arm, "frame", frames, want, sum(counts.values()))
        results.append(dict(layout=i, counts=dict(counts), input=sha(frames), output=sha(want)))
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(verify(Path(work)), sort_keys=True, indent=2))
