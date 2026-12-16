"""Seeded, generated differential checks against linked, out-of-process x86-64 code."""

import argparse
import json
import os
import random
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

from axiom.core import BOUNDS, Expr, Fault
from axiom.evaluate import run
from axiom.native import compile_object
from axiom.parse import parse
from axiom.verify import verify

MODES = [(0, "guarded"), (3, "guarded"), (3, "simplify")]


def generator(seed):
    rng = random.Random(seed)
    while True:
        t = rng.choice(list(BOUNDS))
        a, b = rng.sample(["x", "y"], 2)
        hi = BOUNDS[t][1]
        for _ in range(rng.randint(1, 3)):
            c = rng.randint(2, 13)
            options = [
                f"min {a} {b}",
                f"max {a} {b}",
                f"if lt {b} {c} {a} {b}",
                f"div {a} {c}",
                f"mod {a} {c}",
                f"add div {a} 2 div {b} 2",
                f"mul mod {a} {c} mod {b} {c}",
                f"if eq {b} 0 {a} mod {c} {b}",
                f"if true {a} add {hi} 1",
                f"if eq {a} {b} {b} {a}",
            ]
            if t != "i64":
                options.extend(
                    [
                        f"if ge {a} {b} sub {a} {b} sub {b} {a}",
                        f"mod add mod {a} {c} mod {b} {c} {c}",
                        f"to_{t} min add to_i64 {a} to_i64 {b} {hi}",
                    ]
                )
            else:
                options.extend(
                    [
                        f"div {a} -{c}",
                        f"mod {a} -{c}",
                        f"if eq {a} -9223372036854775808 0 div {a} -1",
                    ]
                )
            a = rng.choice(options)
        ret = t
        if rng.randrange(4) == 0:
            ret = "bool"
            a = rng.choice(
                [f"le {a} {b}", f"or eq {b} 0 eq div 1 {b} {a}", f"and ne {a} {b} ge x y"]
            )
        pre = rng.choice(["true", "true", "true", "le x y"])
        yield parse(f"def f x:{t} y:{t} -> {ret} effects pure pre {pre} body {a}")


def inputs(d, seed, random_count):
    lo, hi = BOUNDS[d.types[0]]
    rng = random.Random(seed)
    edges = sorted({lo, lo + 1, 0, 1, 2, 7, hi // 2, hi - 1, hi, max(lo, -1)})
    rows = [(a, b) for a in edges for b in edges] + [
        (rng.randint(lo, hi), rng.randint(lo, hi)) for _ in range(random_count)
    ]
    for endpoint in (lo - 1, hi + 1):
        if -(2**63) <= endpoint < 2**63:
            rows.append((endpoint, 1))
    return rows


def expected(d, values):
    try:
        return 0, int(run(d, values))
    except Fault as e:
        if e.code not in ("precondition", "input"):
            raise
        return (3 if e.code == "precondition" else 2), 0


def compile_batch(programs, work, modes=MODES):
    objects = []
    assembly = []
    for d in programs:
        for opt, mode in modes:
            obj = compile_object(d, opt=opt, policy=mode)
            name = "f" + str(len(objects))
            path = work / (name + ".o")
            path.write_bytes(obj.code)
            subprocess.run(
                ["objcopy", "--redefine-sym", "ax_eval=" + name, str(path)], check=True, timeout=10
            )
            assembly.append(f"extern int {name}(const int64_t*,int64_t*);")
            objects.append(str(path))
    text = (
        """#include <inttypes.h>
#include <stdio.h>
"""
        + "\n".join(assembly)
        + "\nstatic int (*const functions[])(const int64_t*, int64_t*)={"
        + ",".join(f"f{i}" for i in range(len(objects)))
        + """
};
int main(void){
    int index;
    int64_t a[2], result;
    while(scanf("%d %" SCNd64 " %" SCNd64, &index, &a[0], &a[1])==3){
        if(index<0 || (size_t)index>=sizeof(functions)/sizeof(functions[0])) return 2;
        result=0;
        int rc=functions[index](a,&result);
        printf("%d %" PRId64 "\\n",rc,result);
    }
    return ferror(stdin)||ferror(stdout);
}
"""
    )
    (work / "caller.c").write_text(text)
    binary = work / "differential"
    subprocess.run(
        [
            "cc",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-O2",
            str(work / "caller.c"),
            *objects,
            "-o",
            str(binary),
        ],
        check=True,
        timeout=60,
    )
    return binary


def separate(programs, corpus, modes=MODES):
    """Use the platform linker without renaming COFF symbols or requiring binutils."""
    from axiom.native import link_with

    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        driver = root / "oracle.c"
        driver.write_text(
            r"""#include <inttypes.h>
#include <stdio.h>
extern int ax_eval(const int64_t*,int64_t*);
int main(void){
    int64_t a[2], result;
    while(scanf("%" SCNd64 " %" SCNd64, &a[0], &a[1])==2){
        result=0;
        int rc=ax_eval(a,&result);
        printf("%d %" PRId64 "\n",rc,result);
    }
    return ferror(stdin)||ferror(stdout);
}
""",
            encoding="ascii",
        )
        for i, (d, rows) in enumerate(zip(programs, corpus, strict=True)):
            data = "".join(f"{a} {b}\n" for a, b in rows)
            expected_rows = [expected(d, v) for v in rows]
            for j, (opt, policy) in enumerate(modes):
                unit = root / f"u{i}_{j}"
                unit.mkdir()
                obj = compile_object(d, opt=opt, policy=policy)
                binary = link_with(obj, unit, driver, [])
                proc = subprocess.run(
                    [binary], input=data, text=True, capture_output=True, timeout=60, check=True
                )
                for v, want, line in zip(
                    rows, expected_rows, proc.stdout.splitlines(), strict=True
                ):
                    actual = tuple(map(int, line.split()))
                    if actual != want:
                        return i, modes[j], v, want, actual
    return None


def compare(programs, corpus, modes=MODES):
    if os.name == "nt":
        return separate(programs, corpus, modes)
    with tempfile.TemporaryDirectory() as work:
        binary = compile_batch(programs, Path(work), modes)
        jobs = []
        for i, (d, rows) in enumerate(zip(programs, corpus, strict=True)):
            for values in rows:
                want = expected(d, values)
                for j in range(len(modes)):
                    jobs.append((i, j, values, want))
        data = "".join(f"{i * len(modes) + j} {x} {y}\n" for i, j, (x, y), _ in jobs)
        proc = subprocess.run(
            [binary], input=data, text=True, capture_output=True, timeout=60, check=True
        )
        for job, line in zip(jobs, proc.stdout.splitlines(), strict=True):
            i, j, values, want = job
            actual = tuple(map(int, line.split()))
            if actual != want:
                return i, modes[j], values, want, actual
    return None


def smaller(e):
    if not e.args:
        return
    yield Expr("lit", e.ty, value=False if e.ty == "bool" else 0)
    for i, child in enumerate(e.args):
        if e.ty == child.ty:
            yield child
        for part in smaller(child):
            yield replace(e, args=(*e.args[:i], part, *e.args[i + 1 :]))


def shrink(d, values, mode):
    while True:
        for body in smaller(d.body):
            try:
                candidate = d.put(body.text(d.names))
            except Fault:
                continue
            if (
                candidate.body == body
                and verify(candidate)["status"] == "proved"
                and compare([candidate], [[values]], [mode])
            ):
                d = candidate
                break
        else:
            return d


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--programs", type=int, default=128)
    parser.add_argument("--seed", type=int, default=734005)
    parser.add_argument("--inputs", type=int, default=256)
    args = parser.parse_args()
    if not 1 <= args.programs <= 2000 or not 1 <= args.inputs <= 4096:
        parser.error("outside differential budget")
    stream = generator(args.seed)
    seen = set()
    total = 0
    unknown = []
    while len(seen) < args.programs:
        batch = []
        rows = []
        while len(batch) < 16 and len(seen) < args.programs:
            d = next(stream)
            if d.identity in seen:
                continue
            seen.add(d.identity)
            if parse(d.source()) != d:
                raise RuntimeError(d.source())
            proof = verify(d)
            if proof["status"] != "proved":
                if proof["status"] != "unknown":
                    raise RuntimeError((d.source(), proof))
                unknown.append({"source": d.source(), "reason": proof["code"]})
                continue
            batch.append(d)
            rows.append(inputs(d, args.seed + len(seen), args.inputs))
        if not batch:
            continue
        result = compare(batch, rows)
        total += sum(map(len, rows)) * len(MODES)
        if result:
            i, mode, values, want, got = result
            simple = shrink(batch[i], values, mode)
            print(
                json.dumps(
                    {
                        "mismatch": batch[i].source(),
                        "simplified": simple.source(),
                        "input": values,
                        "mode": mode,
                        "want": want,
                        "got": got,
                    }
                )
            )
            return 5
    print(
        json.dumps(
            {
                "seed": args.seed,
                "programs": len(seen),
                "unknown": unknown,
                "modes": MODES,
                "evaluations": total,
                "mismatches": 0,
            }
        )
    )
    return 3 if unknown else 0


if __name__ == "__main__":
    raise SystemExit(main())
