"""Differential checks for verified stateful lowering, with minimized failing histories."""

import argparse
import json
import os
import random
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from axiom.flow import STDIO, resolve
from axiom.flow_cli import edit
from axiom.flow_native import build_flow
from axiom.flow_runtime import Machine
from axiom.flow_verify import verify_flow

from .applications import line

MODES = ((0, "guarded"), (3, "guarded"), (3, "proved"))


@dataclass(frozen=True)
class Program:
    bits: int
    schema: int
    cap: int
    left: int
    right: int
    forms: tuple

    def definition(self):
        ty = f"u{self.bits}"
        rules = []
        for i, (tag, value) in enumerate(self.forms):
            expr = {
                "take": "acc - min(acc, delta)",
                "top": f"max(acc,min({self.cap},delta))",
                "mix": f"min({self.cap},(acc ^ delta) & {value})",
                "shift": f"acc >> {value}",
                "divide": "acc // delta if delta != 0 else backup",
                "other": f"min({self.cap}, delta) if invert else backup",
                "plus": "acc + delta",
                "scale": f"min(acc,{self.cap // value}) * {value}",
                "swap": "backup",
            }[tag]
            test = f"op == {i}"
            if tag == "plus":
                test += " and fits"
            rules.append(
                {
                    "name": f"r{i}",
                    "when": test,
                    "set": {"acc": expr, "flag": "flag ^ invert", "backup": "acc"},
                    "emit": ["new_acc", "new_flag", "new_backup"],
                }
            )
        rules.append({"name": "read", "when": "True", "emit": ["acc", "flag", "backup"]})
        return resolve(
            {
                "flow": 1,
                "name": "machine",
                "schema": self.schema,
                "effects": list(STDIO),
                "input": f"key:u32 op:u8 delta:{ty} invert:bool",
                "output": f"value:{ty} changed:bool saved:{ty}",
                "requires": "op <= 31",
                "table": [
                    {
                        "name": "live",
                        "rows": self.left,
                        "key": "key",
                        "fields": f"acc:{ty} flag:bool",
                        "invariant": f"acc <= {self.cap}",
                    },
                    {
                        "name": "history",
                        "rows": self.right,
                        "key": f"(key + 1) % {self.right}",
                        "fields": f"backup:{ty}",
                        "invariant": f"backup <= {self.cap}",
                    },
                ],
                "let": [f"fits:bool = delta <= {self.cap} - acc"],
                "ensures": "out_value == new_acc and out_changed == new_flag and out_saved == new_backup",
                "rule": rules,
            }
        )

    def reference(self):
        limit = (1 << self.bits) - 1
        left = [(0, False)] * self.left
        right = [0] * self.right

        def step(k, op, n, flip):
            if n > limit or flip > 1:
                return b"!type\n"
            if op > 31:
                return b"!requires\n"
            if k >= self.left:
                return b"!bounds\n"
            j = (k + 1) % self.right
            a, b = left[k]
            saved = right[j]
            if op < len(self.forms):
                name, v = self.forms[op]
                if name != "plus" or a + n <= self.cap:
                    value = {
                        "take": max(0, a - n),
                        "top": min(self.cap, max(a, n)),
                        "mix": min(self.cap, (a ^ n) & v),
                        "shift": a >> v,
                        "divide": a // n if n else saved,
                        "other": min(self.cap, n) if flip else saved,
                        "plus": a + n,
                        "scale": min(a, self.cap // v) * v,
                        "swap": saved,
                    }[name]
                    left[k] = value, b != bool(flip)
                    right[j] = a
            x, flag = left[k]
            return line(x, int(flag), right[j])

        return step

    def cases(self, rng, n):
        limit = (1 << self.bits) - 1
        oracle = self.reference()
        for bad in (
            b"\n",
            line(0, 0, 0, 0, 0),
            line(self.schema, 0, b"00", 2, 0),
            line(self.schema, 0, 0, 1),
        ):
            yield bad, b"!schema\n" if bad.startswith(b"0\t") else b"!frame\n"
        for i in range(n):
            key = rng.randrange(self.left)
            op = rng.randrange(len(self.forms) + 1)
            value = rng.choice(
                (0, 1, self.cap - 1, self.cap, self.cap + 1, limit, rng.randrange(limit + 1))
            )
            flip = rng.randrange(2)
            if i % 29 == 0:
                key = rng.choice((self.left, 2**32 - 1))
            elif i % 23 == 0:
                op = 32
            elif i % 37 == 0:
                flip = 2
            yield line(self.schema, key, op, value, flip), oracle(key, op, value, flip)


def generate(seed):
    rng = random.Random(seed)
    bits = rng.choice((8, 32))
    cap = rng.randrange(11, (1 << bits) - 1)
    pool = ["take", "top", "mix", "shift", "divide", "other", "scale", "swap"]
    choices = [*rng.sample(pool, rng.randrange(2, 7)), "plus"]
    rng.shuffle(choices)
    forms = tuple(
        (
            tag,
            rng.randrange(1, bits)
            if tag == "shift"
            else rng.randrange(1, 8)
            if tag == "scale"
            else rng.randrange(1, 256),
        )
        for tag in choices
    )
    return Program(
        bits,
        rng.choice((1, 9, 10, 101, 2**32 - 1)),
        cap,
        rng.randrange(2, 15),
        rng.randrange(1, 8),
        forms,
    )


def expected(flow, events):
    m = Machine(flow)
    return b"".join(m.reply(s[:-1]) for s in events)


def actual(binary, events):
    p = subprocess.run([binary, "--stdio"], input=b"".join(events), timeout=15, capture_output=True)
    return p.returncode, p.stdout


def shrink(events, failed):
    size = len(events) // 2
    while size:
        i = 0
        while i < len(events):
            candidate = events[:i] + events[i + size :]
            if candidate and failed(candidate):
                events = candidate
            else:
                i += size
        size //= 2
    return events


def check(seed, n):
    p = generate(seed)
    flow = p.definition()
    xs, ys = zip(*p.cases(random.Random(seed ^ 10693), n), strict=True)
    want = expected(flow, xs)
    if want != b"".join(ys):
        raise RuntimeError(("independent oracle", seed))
    defective = edit(flow, flow.rules[0].name, "emit.changed", "not new_flag")
    proof = verify_flow(defective)
    if (
        proof["status"] != "refuted"
        or not proof.get("replayed")
        or proof["code"] != "postcondition"
    ):
        raise RuntimeError(("wrong output escaped", seed, proof["status"], proof.get("code")))
    with tempfile.TemporaryDirectory() as work:
        for i, (opt, policy) in enumerate(MODES):
            path = Path(work) / (f"test{i}" + (".exe" if os.name == "nt" else ""))
            build_flow(flow, path, opt, policy=policy)
            if actual(path, xs) != (0, want):

                def fails(data, binary=path):
                    return actual(binary, data) != (0, expected(flow, data))

                minimal = shrink(xs, fails)
                raise RuntimeError(("native mismatch", seed, opt, policy, minimal))
    return len(xs) * len(MODES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=228713)
    parser.add_argument("--programs", type=int, default=6)
    parser.add_argument("--events", type=int, default=256)
    args = parser.parse_args()
    if not 1 <= args.programs <= 4096 or not 1 <= args.events <= 100000:
        parser.error("invalid size")
    total = 0
    for i in range(args.programs):
        total += check(args.seed + i, args.events)
        if i % 8 == 7:
            print(i + 1, args.programs, flush=True)
    print(
        json.dumps(
            {
                "seed": args.seed,
                "programs": args.programs,
                "events": args.events,
                "mutations_rejected": args.programs,
                "native_records": total,
                "differences": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
