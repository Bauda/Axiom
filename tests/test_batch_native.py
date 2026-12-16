"""Build the real ABI and exercise unaligned byte spans, fresh evidence and failure paths."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.batch import parse_batch
from axiom.batch_cli import command, read
from axiom.batch_native import DRIVER, build_batch, compile_batch
from axiom.batch_runtime import encode, execute
from axiom.batch_verify import verify_batch
from axiom.core import Fault
from axiom.native import deliver, link_with, llvm
from axiom.verify import z

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "batches"
SUFFIX = ".exe" if os.name == "nt" else ""
PROGRAM = """
batch = 1
name = "grouped"
input = "u16be"
output = "u8"
limit = 24
effects = ["write.stdout","alloc.temp","read.stdin"]
ensures = "x > 0"
sample = [0,2,2,254,1,1,65535,255]
[[stage]]
name = "bounded"
where = "x < 255"
[[stage]]
name = "descending"
sort = "desc"
[[stage]]
name = "distinct"
unique = true
[[stage]]
name = "increment"
map = "x + 1"
[[stage]]
name = "evens_first"
group = "x % 2"
groups = 2
"""

PRELUDE = r"""
#include <stdlib.h>
static int remaining = 100;
static void *forced(void *p, size_t n) {
    if (remaining-- == 0) return NULL;
    return realloc(p, n);
}
static void *forced_zero(size_t count, size_t width) {
    if (remaining-- == 0) return NULL;
    return calloc(count, width);
}
#define AX_REALLOC forced
#define AX_CALLOC forced_zero
#define ax_ranks real_ranks
#define AX_NO_DRIVER
#define AX_GROUP
#define AX_SORT
"""

HOST = r"""
#undef ax_ranks
static int bad_rank;
uint32_t ax_ranks(uint32_t *keys, uint64_t n, uint32_t groups) {
    uint32_t result = real_ranks(keys,n,groups);
    if (!result && bad_rank && n) keys[0]=(uint32_t)n;
    return result;
}
extern uint32_t ax_batch(const uint8_t *, uint64_t, uint8_t *, uint64_t,
                         uint32_t *, uint64_t, uint64_t *);
/* 0x0e8b2f51 is the multiplicative inverse of the slot multiplier modulo 2^32. */
static int dictionary(void) {
    uint32_t src[257], before[257];
    for (unsigned i = 0; i < 256; ++i)
        src[i] = ((i % 128u) << 23) * 0x0e8b2f51u;
    src[256] = (128u << 23) * 0x0e8b2f51u;
    memcpy(before,src,sizeof(src));
    if (few_words(src,257,0) || memcmp(src,before,sizeof(src))) return 24;
    if (few_words(src,256,0)!=1) return 25;
    for (unsigned i=1; i<256; ++i)
        if (src[i]<src[i-1] || (i%2 && src[i]!=src[i-1])) return 26;
    /* Occupy slots 511,0,1,2. A fifth distinct word in this cluster must abort. */
    for (unsigned i=0; i<257; ++i)
        src[i]=((511u << 23) | (i==256 ? 4u : i%4u)) * 0x0e8b2f51u;
    memcpy(before,src,sizeof(src));
    if (few_words(src,257,UINT32_MAX) || memcmp(src,before,sizeof(src))) return 27;
    if (few_words(src,256,UINT32_MAX)!=1) return 28;
    for (unsigned i=1; i<256; ++i) if (src[i]>src[i-1]) return 29;
    return 0;
}
int main(void) {
    int code=dictionary();
    if (code) return code;
    uint8_t p[17] = {77, 0,0, 0,2, 0,2, 0,254, 0,1, 0,1, 255,255, 0,255};
    uint8_t shadow[17], out[10];
    uint32_t scratch[18];
    uint64_t n = 314;
    memcpy(shadow,p,sizeof(p));
    memset(out,99,sizeof(out));
    memset(scratch,0x55,sizeof(scratch));
    if (ax_batch(NULL,16,out+1,8,scratch+1,16,&n)!=2 || n) return 1;
    if (ax_batch(p+1,16,NULL,8,scratch+1,16,&n)!=2 || n) return 2;
    if (ax_batch(p+1,16,out+1,8,NULL,16,&n)!=2 || n) return 3;
    if (ax_batch(p+1,16,out+1,8,scratch+1,16,NULL)!=2) return 4;
    if (ax_batch(p+1,15,out+1,8,scratch+1,16,&n)!=2 || n) return 5;
    if (ax_batch(p+1,UINT64_MAX,out+1,8,scratch+1,16,&n)!=2 || n) return 6;
    if (ax_batch(p+1,16,out+1,7,scratch+1,16,&n)!=18 || n) return 7;
    if (ax_batch(p+1,16,out+1,8,scratch+1,15,&n)!=18 || n) return 8;
    if (uses_ranks) {
        bad_rank = 1;
        if (ax_batch(p+1,16,out+1,8,scratch+1,16,&n)!=18 || n) return 20;
        bad_rank = 0;
    }
    for (int k = 0; k < (uses_ranks ? 1 : 3); ++k) {
        remaining = k;
        if (ax_batch(p+1,16,out+1,8,scratch+1,16,&n)!=20 || n) return 9;
    }
    for (int i = 0; i < 10; ++i) if (out[i]!=99) return 10;
    remaining = 100;
    if (ax_batch(p+1,16,out+1,8,scratch+1,16,&n)!=0 || n!=4) return 11;
    const uint8_t want[10] = {99,2,255,3,1,99,99,99,99,99};
    if (memcmp(out,want,10) || memcmp(p,shadow,17)) return 12;
    if (scratch[0]!=0x55555555u || scratch[17]!=0x55555555u) return 13;
    if (ax_batch(p+1,0,out+1,0,scratch+1,0,&n)!=0 || n) return 14;
    uint32_t vals[16] = {0}, keys[16] = {0};
    keys[3] = 2;
    if (ax_groups(vals,keys,16,2)!=19) return 15;
    if (ax_ranks(keys,16,2)!=19 || keys[3]!=2) return 21;
    if (ax_ranks(keys,16,0)!=2 || ax_ranks(keys,16,65537)!=2 ||
        ax_ranks(keys,UINT64_MAX,2)!=2) return 22;
    const uint32_t want_ranks[5]={0,1,2,4,3};
    if (ax_ranks(keys,5,65536) || memcmp(keys,want_ranks,sizeof(want_ranks))) return 23;
    memset(keys,0,sizeof(keys));
    for (int k = 0; k < 4; ++k) {
        remaining = k;
        if (ax_groups(vals,keys,16,1)!=20) return 16;
    }
    remaining = 100;
    if (ax_groups(vals,keys,16,1)!=0) return 17;
    if (ax_groups(vals,keys,UINT64_MAX,1)!=2 || ax_groups(vals,keys,16,0)!=2) return 18;
    if (ax_radix(vals,keys,UINT64_MAX,0)!=2 || ax_radix(vals,keys,16,2)!=2) return 19;
    return 0;
}
"""


@unittest.skipUnless(z and llvm, "requires verify and native")
class BatchNative(unittest.TestCase):
    def test_buffers(self):
        batch = parse_batch(PROGRAM)
        with tempfile.TemporaryDirectory() as work:
            host = Path(work) / "abi.c"
            for opt, policy in ((0, "proved"), (3, "guarded"), (3, "proved")):
                obj = compile_batch(batch, opt, policy=policy)
                for flag in (" nuw ", " nsw ", " noalias ", " inbounds ", " undef ", "unreachable"):
                    self.assertNotIn(flag, obj.source_ir)
                reduced = opt == 3 and policy == "proved"
                self.assertEqual("ax_ranks" in obj.source_ir, reduced)
                self.assertEqual("ax_groups" in obj.source_ir, not reduced)
                host.write_text(
                    PRELUDE
                    + DRIVER.read_text()
                    + f"\nstatic const int uses_ranks = {int(reduced)};\n"
                    + HOST,
                    encoding="ascii",
                )
                self.assertEqual(len(obj.metadata["inputs"]["arithmetic"]), int(reduced))
                self.assertEqual("llvm.uadd.with.overflow" in obj.source_ir, not reduced)
                self.assertEqual("ret i32 17" in obj.source_ir, not reduced)
                binary = Path(work) / (str(opt) + policy + SUFFIX)
                deliver(obj, binary, lambda p, unit=obj: link_with(unit, p, host, []))
                subprocess.run([binary], check=True, timeout=10)

    def test_missing_evidence(self):
        batch = parse_batch(PROGRAM)
        proof = verify_batch(batch)
        proof["obligations"] = [r for r in proof["obligations"] if r["at"] != "stage/4"]
        with (
            patch("axiom.batch_native.verify_batch", return_value=proof),
            self.assertRaisesRegex(Fault, "inconsistent"),
        ):
            compile_batch(batch)
        for policy in ("guarded", "proved"):
            with self.assertRaisesRegex(Fault, "unverified"):
                compile_batch(parse_batch(PROGRAM.replace("x < 255", "x <= 255")), policy=policy)
        with self.assertRaisesRegex(Fault, "usage"):
            compile_batch(batch, policy="unchecked")

    def test_stdio(self):
        with tempfile.TemporaryDirectory() as work:
            for name in ("highs", "peak", "transcode", "routes", "order", "readings"):
                batch = read(EXAMPLES / (name + ".axb"))
                binary = Path(work) / (name + SUFFIX)
                build_batch(batch, binary)
                self.assertEqual(subprocess.run([binary], input=b"", timeout=10).returncode, 64)
                for values in (batch.sample, (), (0, 0, 0, 2, 3, 1, 2), tuple(range(511, 0, -1))):
                    payload = encode(batch.input, values)
                    expected = execute(batch, payload)
                    p = subprocess.run(
                        [binary, "--stdio"], input=payload, capture_output=True, timeout=10
                    )
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, expected, b""))
            batch = parse_batch(PROGRAM)
            binary = Path(work) / ("grouped" + SUFFIX)
            src = Path(work) / "grouped.axb"
            src.write_text(PROGRAM, encoding="ascii")
            view = command(["inspect", str(src), "optimized", "--guarded"])
            self.assertEqual(view["object"]["inputs"]["policy"], "guarded-batch")
            command(["build", str(src), "-o", str(binary), "--guarded"])
            for payload in (b"\x00", bytes(49), bytes(50)):
                p = subprocess.run(
                    [binary, "--stdio"], input=payload, capture_output=True, timeout=10
                )
                self.assertEqual((p.returncode, p.stdout, p.stderr), (2, b"", b""))
            p = subprocess.run(
                [binary, "--stdio"],
                input=encode(batch.input, batch.sample),
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(p.stdout, bytes([2, 255, 3, 1]))
