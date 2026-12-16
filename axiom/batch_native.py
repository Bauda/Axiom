"""LLVM loops over bounded, disjoint slices. Only sort and group materialize a sequence."""

import re
from pathlib import Path

from .batch import FORMATS, GLOBAL, maximum, parse_batch
from .batch_verify import verify_batch
from .core import Fault
from .native import Lower, deliver, emit, integer, ir, link_with, target_machine

DRIVER = Path(__file__).with_name("batch_driver.c")


def word(n):
    return integer(32, n)


def size(n):
    return integer(64, n)


def evidence(batch, proof):
    facts = {
        (item["at"], item["kind"]) for item in proof["obligations"] if item["status"] == "proved"
    }
    needs = {("output", "overflow"), ("ensures", "postcondition")}
    for i, stage in enumerate(batch.stages):
        if stage.op in ("reduce", "scan"):
            needs.update((f"stage/{i}/{at}", "invariant") for at in ("initial", "invariant"))
        if stage.op == "group":
            needs.add((f"stage/{i}", "batch_group"))
    if not needs <= facts:
        raise Fault("inconsistent", "batch", reason="missing stage evidence")
    return frozenset(
        (item["at"], item["op"])
        for item in proof["obligations"]
        if item["kind"] == "overflow"
        and item["status"] == "proved"
        and item.get("op") in ("add", "sub", "mul")
        and re.fullmatch(r"stage/\d+(?:/\d+)*", item["at"])
    )


class Pipeline(Lower):
    def __init__(self, module, batch, guarded, proved):
        self.module = module
        self.batch = batch
        self.guarded = guarded
        self.proved = proved
        byte = ir.IntType(8).as_pointer()
        arena = ir.IntType(32).as_pointer()
        n = ir.IntType(64)
        signature = ir.FunctionType(ir.IntType(32), [byte, n, byte, n, arena, n, n.as_pointer()])
        self.fn = fn = ir.Function(module, signature, "ax_batch")
        self.builder = b = ir.IRBuilder(fn.append_basic_block("entry"))
        self.helpers = {}
        self.src, length, self.dest, cap, self.values, words, written = fn.args
        self.pointer(written, 8)
        b.store(size(0), written, align=8)
        self.pointer(self.src, 1)
        self.pointer(self.dest, 1)
        self.pointer(self.values, 4)
        width = FORMATS[batch.input]
        self.guard(b.icmp_unsigned("<=", length, size(batch.limit * width)), 2)
        self.guard(b.icmp_unsigned("==", b.urem(length, size(width)), size(0)), 2)
        count = b.udiv(length, size(width))
        self.output_limit = size(1) if batch.reduced else count
        space = b.mul(self.output_limit, size(FORMATS[batch.output]))
        self.guard(b.icmp_unsigned(">=", cap, space), 18)
        self.guard(b.icmp_unsigned(">=", words, b.mul(count, size(batch.planes))), 18)
        self.temp = b.gep(self.values, [count]) if batch.planes else None
        self.first = True
        parts = []
        for i, stage in enumerate(batch.stages):
            if stage.op in GLOBAL:
                final_group = (
                    stage.op == "group" and i + 1 == len(batch.stages) and not self.guarded
                )
                from_input = final_group and i == 0
                count = self.segment(count, parts, (i, stage), keep_values=not from_input)
                if final_group:
                    self.first = from_input
                    self.scatter(stage, count)
                    b.store(b.mul(count, size(FORMATS[batch.output])), written, align=8)
                    b.ret(word(0))
                    return
                self.reorder(stage, count)
                self.first = False
                parts = []
            else:
                parts.append((i, stage))
        final = self.segment(count, parts, None)
        b.store(b.mul(final, size(FORMATS[batch.output])), written, align=8)
        b.ret(word(0))

    def pointer(self, p, alignment):
        b = self.builder
        address = b.ptrtoint(p, ir.IntType(64))
        self.guard(b.icmp_unsigned("!=", address, size(0)), 2)
        if alignment > 1:
            self.guard(b.icmp_unsigned("==", b.and_(address, size(alignment - 1)), size(0)), 2)

    def evaluate(self, expr, path, *env):
        self.env = env
        return self.expr(expr, path)

    def reorder(self, stage, count):
        if stage.op == "sort":
            helper = "ax_radix"
            flag = int(stage.value == "desc")
        else:
            helper = "ax_groups"
            flag = stage.argument
        self.invoke(helper, [self.values, self.temp, count, word(flag)])

    def scatter(self, stage, count):
        """For a final grouping, emit each value directly at its stable rank."""
        b = self.builder
        self.invoke("ax_ranks", [self.temp, count, word(stage.argument)])
        start = b.block
        loop = self.fn.append_basic_block("scatter")
        body = self.fn.append_basic_block("copy")
        done = self.fn.append_basic_block("finish")
        b.branch(loop)
        b.position_at_end(loop)
        index = b.phi(ir.IntType(64))
        index.add_incoming(size(0), start)
        b.cbranch(b.icmp_unsigned("<", index, count), body, done)
        b.position_at_end(body)
        offset = self.extend(b.load(b.gep(self.temp, [index]), align=4))
        self.guard(b.icmp_unsigned("<", offset, count), 18)
        self.write(offset, self.read(index))
        index.add_incoming(b.add(index, size(1)), b.block)
        b.branch(loop)
        b.position_at_end(done)

    def invoke(self, helper, args):
        b = self.builder
        if helper not in self.helpers:
            fn = ir.FunctionType(ir.IntType(32), [arg.type for arg in args])
            self.helpers[helper] = ir.Function(self.module, fn, helper)
        result = b.call(self.helpers[helper], args)
        ok = self.fn.append_basic_block("reordered")
        fail = self.fn.append_basic_block("failed")
        b.cbranch(b.icmp_unsigned("==", result, word(0)), ok, fail)
        b.position_at_end(fail)
        b.ret(result)
        b.position_at_end(ok)

    def address(self, p, index, fmt):
        b = self.builder
        ty = ir.IntType(FORMATS[fmt] * 8)
        return b.gep(b.bitcast(p, ty.as_pointer()), [index])

    def read(self, index):
        b = self.builder
        if not self.first:
            return b.load(b.gep(self.values, [index]), align=4)
        fmt = self.batch.input
        v = b.load(self.address(self.src, index, fmt), align=1)
        if fmt.endswith("be"):
            v = b.bswap(v)
        return b.zext(v, ir.IntType(32)) if v.type.width < 32 else v

    def write(self, index, x):
        b = self.builder
        if self.guarded:
            self.guard(b.icmp_unsigned("<", index, self.output_limit), 18)
            self.guard(self.evaluate(self.batch.ensures, "ensures", x), 17)
        fmt = self.batch.output
        if FORMATS[fmt] < 4:
            self.guard(b.icmp_unsigned("<=", x, word(maximum(fmt))), 4)
            x = b.trunc(x, ir.IntType(FORMATS[fmt] * 8))
        if fmt.endswith("be"):
            x = b.bswap(x)
        b.store(x, self.address(self.dest, index, fmt), align=1)

    def slot(self, value):
        b = self.builder
        ptr = b.alloca(value.type)
        b.store(value, ptr)
        return ptr

    def keep(self, ok, skip):
        b = self.builder
        yes = self.fn.append_basic_block("keep")
        b.cbranch(ok, yes, skip)
        b.position_at_end(yes)

    def segment(self, count, parts, barrier, *, keep_values=True):
        """Fuse element-local producers and consumers up to the next permutation."""
        b = self.builder
        src = self.slot(size(0))
        dst = self.slot(size(0))
        slots = {}
        reduction = None
        for i, stage in parts:
            if stage.op in ("scan", "reduce"):
                initial = word(stage.argument)
                slots[i] = self.slot(initial)
                if self.guarded:
                    self.guard(self.evaluate(stage.invariant, f"stage/{i}/initial", initial), 16)
                if stage.op == "reduce":
                    reduction = slots[i]
            elif stage.op in ("take", "unique"):
                # The sentinel above u32 cannot equal the first element.
                slots[i] = self.slot(size(1 << 32 if stage.op == "unique" else 0))
        head, body, advance, done = (
            self.fn.append_basic_block(s) for s in ("head", "element", "advance", "done")
        )
        b.branch(head)
        b.position_at_end(head)
        index = b.load(src)
        b.cbranch(b.icmp_unsigned("<", index, count), body, done)
        b.position_at_end(body)
        x = self.read(index)
        for i, stage in parts:
            at = f"stage/{i}"
            match stage.op:
                case "map":
                    x = self.evaluate(stage.value, at, x)
                case "where":
                    self.keep(self.evaluate(stage.value, at, x), advance)
                case "take":
                    used = b.load(slots[i])
                    self.keep(b.icmp_unsigned("<", used, size(stage.value)), advance)
                    b.store(b.add(used, size(1)), slots[i])
                case "unique":
                    previous = b.load(slots[i])
                    current = self.extend(x)
                    b.store(current, slots[i])
                    self.keep(b.icmp_unsigned("!=", previous, current), advance)
                case "scan" | "reduce":
                    x = self.evaluate(stage.value, at, x, b.load(slots[i]))
                    if self.guarded:
                        self.guard(self.evaluate(stage.invariant, at + "/invariant", x), 16)
                    b.store(x, slots[i])
                case _:
                    raise Fault("inconsistent", at)
        if reduction is None:
            pos = b.load(dst)
            if barrier:
                # The write cursor never passes the read cursor. Read the word first.
                if self.guarded:
                    self.guard(b.icmp_unsigned("<=", pos, index), 18)
                j, step = barrier
                if step.op == "group":
                    key = self.evaluate(step.value, f"stage/{j}", x)
                    self.guard(b.icmp_unsigned("<", key, word(step.argument)), 19)
                    b.store(key, b.gep(self.temp, [pos]), align=4)
                if keep_values:
                    b.store(x, b.gep(self.values, [pos]), align=4)
            else:
                self.write(pos, x)
            b.store(b.add(pos, size(1)), dst)
        b.branch(advance)
        b.position_at_end(advance)
        b.store(b.add(index, size(1)), src)
        b.branch(head)
        b.position_at_end(done)
        if reduction is not None:
            self.write(size(0), b.load(reduction))
            return size(1)
        return b.load(dst)


def compile_batch(batch, opt=3, *, policy="proved"):
    if policy not in ("proved", "guarded") or opt not in (0, 3):
        raise Fault("usage", expected="proved or guarded, optimization 0 or 3")
    if parse_batch(batch.source()) != batch:
        raise Fault("inconsistent", "batch")
    proof = verify_batch(batch)
    if proof["status"] != "proved":
        raise Fault("unverified", "batch", detail=proof)
    guarded = opt == 0 or policy == "guarded"
    proved = frozenset() if guarded else evidence(batch, proof)
    context = target_machine(opt)
    program = Pipeline(context[0], batch, guarded, proved)
    return emit(
        context,
        opt,
        {
            "linked": batch.identity,
            "proof": proof["key"],
            "policy": "guarded-batch" if guarded else "proved-batch",
            "arithmetic": [list(pair) for pair in sorted(proved)],
            "helpers": sorted(program.helpers),
            "limits": batch.summary()["limits"],
        },
        runtime=DRIVER,
        abi="batch32-v1",
    )


def flags(batch):
    return [
        f"AX_LIMIT={batch.limit}",
        f"AX_INPUT={FORMATS[batch.input]}",
        f"AX_OUTPUT={FORMATS[batch.output]}",
        f"AX_PLANES={batch.planes}",
        f"AX_REDUCE={int(batch.reduced)}",
        *(f"AX_{op.upper()}" for op in GLOBAL if any(s.op == op for s in batch.stages)),
    ]


def build_batch(batch, path, opt=3, *, policy="proved"):
    obj = compile_batch(batch, opt, policy=policy)
    return deliver(obj, path, lambda work: link_with(obj, work, DRIVER, flags(batch)))
