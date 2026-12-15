"""Fresh evidence is mandatory, including for optimized guarded ABI boundaries."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from axiom.core import Fault
from axiom.flow import parse_flow
from axiom.flow_cli import command
from axiom.flow_native import compile_flow
from axiom.flow_verify import verify_flow
from axiom.native import deliver, link_with, llvm
from axiom.verify import z

PROGRAM = """
flow = 1
name = "ledger"
schema = 1
effects = ["read.stdin","write.stdout"]
input = "key:u32 amount:u8 enabled:bool"
text = 12
output = "balance:u8"
requires = "amount <= 100"
ensures = "out_balance == new_total and new_total >= total"
[[table]]
name = "accounts"
rows = 2
key = "key"
fields = "total:u8 locked:bool"
invariant = "not locked or total == 0"
[[rule]]
name = "increase"
when = "enabled and not locked and amount <= 255 - total"
set.total = "total + amount"
emit = ["new_total"]
[[rule]]
name = "unchanged"
when = "True"
emit = ["total"]
"""

HOST = r"""
#include <stdint.h>
#include <string.h>
extern uint32_t ax_step(uint32_t *,const uint32_t *,uint32_t *);
extern uint32_t ax_frame(uint32_t *,const uint8_t *,uint32_t,uint32_t *);
static int reject(uint32_t *s, uint32_t *event, uint32_t code) {
    uint32_t before[4], out = 927;
    memcpy(before,s,sizeof before);
    return ax_step(s,event,&out)==code && out==927 && !memcmp(s,before,sizeof before);
}
int main(void) {
    uint32_t state[4]={13,0,254,0}, event[6]={1,1,1,0,0,2166136261u}, out=0;
    if (ax_step(state,event,&out) || state[2]!=255 || out!=255 || state[0]!=13) return 1;
    if (ax_step(state,event,&out) || state[2]!=255 || out!=255) return 2;
    event[0]=UINT32_MAX;
    if (!reject(state,event,15)) return 3;
    event[0]=0;
    event[1]=256;
    if (!reject(state,event,12)) return 4;
    event[1]=101;
    if (!reject(state,event,14)) return 5;
    event[1]=2;
    event[2]=2;
    if (!reject(state,event,12)) return 6;
    event[2]=1;
    event[3]=13;
    if (!reject(state,event,13)) return 7;
    event[3]=0;
    event[5]=0;
    if (!reject(state,event,13)) return 8;
    event[5]=2166136261u;
    state[1]=1;
    if (!reject(state,event,16)) return 9;
    const uint8_t row[]="1\t0\t2\t1\tx";
    if (ax_frame(state,row,sizeof row-1,&out)!=16 || state[0]!=13 || out!=255) return 10;
    state[1]=2;
    if (!reject(state,event,16)) return 11;
    state[1]=0;
    state[0]=256;
    if (!reject(state,event,16)) return 12;
    state[0]=9;
    if (ax_frame(state,row,sizeof row-1,&out) || state[0]!=11 || out!=11) return 13;
    return 0;
}
"""


@unittest.skipIf(llvm is None or z is None, "native and solver extras")
class StreamPolicy(unittest.TestCase):
    def test_external_guards(self):
        flow = parse_flow(PROGRAM)
        with tempfile.TemporaryDirectory() as work:
            host = Path(work) / "boundary.c"
            host.write_text(HOST, encoding="ascii")
            for opt, policy in ((0, "proved"), (3, "guarded"), (3, "proved")):
                obj = compile_flow(flow, opt, policy=policy)
                version = obj.metadata["inputs"]
                active = opt == 3 and policy == "proved"
                self.assertEqual(version["discharged"]["assertions"], 4 if active else 0)
                self.assertEqual(len(version["discharged"]["arithmetic"]), 2 if active else 0)
                self.assertEqual("llvm.uadd.with.overflow" in obj.source_ir, not active)
                self.assertEqual("ret i32 17" in obj.source_ir, not active)
                for flag in (" nuw ", " nsw ", " noalias ", " inbounds ", " undef ", "unreachable"):
                    self.assertNotIn(flag, obj.source_ir)
                dest = Path(work) / (policy + str(opt) + (".exe" if os.name == "nt" else ""))
                deliver(obj, dest, lambda p, unit=obj: link_with(unit, p, host, []))
                subprocess.run([dest], timeout=10, check=True)

    def test_only_complete_fresh_evidence(self):
        flow = parse_flow(PROGRAM)
        proof = verify_flow(flow)
        self.assertEqual(proof["status"], "proved")
        proof["obligations"] = [r for r in proof["obligations"] if r["at"] != "rule/0/ensures"]
        with (
            patch("axiom.flow_native.verify_flow", return_value=proof),
            self.assertRaisesRegex(Fault, "inconsistent"),
        ):
            compile_flow(flow)
        for policy in ("guarded", "proved"):
            for unsafe in (
                PROGRAM.replace("new_total >= total", "new_total > total"),
                PROGRAM.replace(" and amount <= 255 - total", ""),
                PROGRAM.replace("enabled and not locked", "enabled"),
            ):
                with self.assertRaisesRegex(Fault, "unverified"):
                    compile_flow(parse_flow(unsafe), policy=policy)
        with self.assertRaisesRegex(Fault, "usage"):
            compile_flow(flow, policy="unchecked")

    def test_modes(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work) / "ledger.axf"
            p.write_text(PROGRAM, encoding="ascii")
            for flags, policy in (([], "proved-rows"), (["--guarded"], "guarded-rows")):
                info = command(["inspect", str(p), "ir", *flags])
                self.assertEqual(info["object"]["inputs"]["policy"], policy)
            with self.assertRaisesRegex(Fault, "usage"):
                command(["inspect", str(p), "ir", "--unchecked"])
