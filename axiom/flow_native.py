"""Checked LLVM implementation of bounded row transitions. No user pointers or dynamic calls."""

from pathlib import Path

from .core import BOUNDS, Fault
from .flow import MAX_FRAME, parse_flow
from .flow_verify import verify_flow
from .module_native import require_call
from .native import Lower, deliver, emit, integer, ir, link_with, target_machine

DRIVER = Path(__file__).with_name("flow_driver.c")


def w(n):
    return integer(32, n)


def ptr(b, base, i):
    ix = integer(64, i) if isinstance(i, int) else b.zext(i, ir.IntType(64))
    return b.gep(base, [ix])


def pack(b, x):
    return x if x.type.width == 32 else b.zext(x, ir.IntType(32))


def word_function(module, name, params):
    return ir.Function(module, ir.FunctionType(ir.IntType(32), params), name)


def private_state(module, words):
    """Single-threaded executable store. Its address never crosses the native boundary."""
    count = max(1, words)
    ty = ir.ArrayType(ir.IntType(32), count)
    rows = ir.GlobalVariable(module, ty, name="ax_private_rows")
    rows.linkage = "internal"
    rows.initializer = ir.Constant(ty, None)
    rows.align = 4
    return rows


def observe(module, rows):
    """Reset to the proved initial state or copy out. Neither accepts replacement rows."""
    for copy in (False, True):
        params = [ir.IntType(32).as_pointer()] if copy else []
        signature = ir.FunctionType(ir.VoidType(), params)
        fn = ir.Function(module, signature, "ax_owned_copy" if copy else "ax_owned_reset")
        entry = fn.append_basic_block("entry")
        body = fn.append_basic_block("body")
        done = fn.append_basic_block("done")
        b = ir.IRBuilder(entry)
        b.branch(body)
        b.position_at_end(body)
        pos = b.phi(ir.IntType(32))
        pos.add_incoming(w(0), entry)
        here = b.gep(rows, [w(0), pos])
        if copy:
            b.store(b.load(here, align=4), ptr(b, fn.args[0], pos), align=4)
        else:
            b.store(w(0), here, align=4)
        next_pos = b.add(pos, w(1))
        pos.add_incoming(next_pos, body)
        b.cbranch(b.icmp_unsigned("<", next_pos, w(rows.value_type.count)), body, done)
        b.position_at_end(done)
        b.ret_void()


class Step(Lower):
    def __init__(self, module, flow, reduced, proved, rows):
        self.proved = proved
        word = ir.IntType(32).as_pointer()
        owned = rows is not None
        self.fn = fn = (
            word_function(module, "ax_owned_step", [word, word])
            if owned
            else word_function(module, "ax_step", [word, word, word])
        )
        self.builder = b = ir.IRBuilder(fn.append_basic_block("entry"))
        if owned:
            state = b.gep(rows, [w(0), w(0)])
            values, out = fn.args
        else:
            state, values, out = fn.args
        self.env = []
        for i, (_, t) in enumerate(flow.event):
            raw = b.load(ptr(b, values, i), align=4)
            self.env.append(self.narrow(self.extend(raw), t, 12))
        if flow.text:
            length, chars, h = self.env[-3:]
            self.guard(b.icmp_unsigned("<=", length, w(flow.text)), 13)
            self.guard(b.icmp_unsigned("<=", chars, length), 13)
            self.guard(b.icmp_unsigned("<=", length, b.mul(chars, w(4))), 13)
            self.guard(
                b.or_(b.icmp_unsigned("!=", length, w(0)), b.icmp_unsigned("==", h, w(2166136261))),
                13,
            )
        self.guard(self.expr(flow.requires, "requires"), 14)
        # One distinct allocation range per table. Indices cannot escape this function.
        pointers = []
        base = 0
        for i, t in enumerate(flow.tables):
            k = self.expr(t.key, f"table/{i}/key")
            self.guard(b.icmp_unsigned("<", k, w(t.rows)), 15)
            offset = b.mul(k, w(len(t.fields)))
            for j in range(len(t.fields)):
                pointers.append(ptr(b, state, b.add(offset, w(base + j))))
            base += t.rows * len(t.fields)
        old = []
        for p, (_, t) in zip(pointers, flow.cells, strict=True):
            raw = b.load(p, align=4)
            old.append(self.narrow(self.extend(raw), t, 16))
        # A caller-provided row always requires validation. Private rows are
        # zero or a result of a previous, inductively proved transition.
        if not (owned and reduced):
            self.rows(flow, old, "old")
        self.env.extend(old)
        for i, (_, expr) in enumerate(flow.lets):
            self.env.append(self.expr(expr, f"let/{i}"))
        inputs = self.env
        for j, r in enumerate(flow.rules):
            self.env = inputs
            path = f"rule/{j}"
            if j < len(flow.rules) - 1:
                take = fn.append_basic_block("take")
                later = fn.append_basic_block("later")
                b.cbranch(self.expr(r.guard, path + "/when"), take, later)
                b.position_at_end(take)
            updated = old.copy()
            for pos, expr in r.writes:
                updated[pos] = self.expr(expr, path + "/set/" + flow.cells[pos][0])
            if not reduced:
                self.rows(flow, updated, path)
            self.env = inputs + updated
            result = [
                self.expr(expr, path + "/emit/" + name)
                for expr, (name, _) in zip(r.emits, flow.outputs, strict=True)
            ]
            self.env.extend(result)
            if not reduced:
                self.guard(self.expr(flow.ensures, path + "/ensures"), 17)
            # All guards dominate the first commit store. Result and state cannot alias.
            for pos, _ in r.writes:
                b.store(pack(b, updated[pos]), pointers[pos], align=4)
            for i, v in enumerate(result):
                b.store(pack(b, v), ptr(b, out, i), align=4)
            b.ret(w(0))
            if j < len(flow.rules) - 1:
                b.position_at_end(later)

    def rows(self, flow, cells, prefix):
        previous = self.env
        start = 0
        for i, t in enumerate(flow.tables):
            self.env = cells[start : start + len(t.fields)]
            self.guard(self.expr(t.invariant, f"{prefix}/table/{i}/invariant"), 16)
            start += len(t.fields)
        self.env = previous


class Frame(Lower):
    def __init__(self, module, flow, step, owned):
        from .flow_codec import Decimal, Utf8

        word = ir.IntType(32).as_pointer()
        byte = ir.IntType(8).as_pointer()
        number = Decimal(module).fn
        self.fn = fn = (
            word_function(module, "ax_owned_frame", [byte, ir.IntType(32), word])
            if owned
            else word_function(module, "ax_frame", [word, byte, ir.IntType(32), word])
        )
        self.builder = b = ir.IRBuilder(fn.append_basic_block("entry"))
        if owned:
            data, length, out = fn.args
        else:
            state, data, length, out = fn.args
        cursor = b.alloca(ir.IntType(32))
        inputs = b.alloca(ir.IntType(32), size=w(len(flow.event)))
        cursor.align = inputs.align = 4
        b.store(w(0), cursor, align=4)
        self.guard(b.icmp_unsigned("<=", length, w(MAX_FRAME)), 10)
        for i, (_, ty) in enumerate((("schema", "u32"), *flow.inputs)):
            last = int(i == len(flow.inputs) and not flow.text)
            limit = 1 if ty == "bool" else BOUNDS[ty][1]
            dest = ptr(b, inputs, max(0, i - 1))
            status = b.call(number, [data, length, cursor, w(last), w(limit), dest])
            require_call(b, fn, status)
            if i == 0:
                self.guard(b.icmp_unsigned("==", b.load(dest, align=4), w(flow.schema)), 11)
        if flow.text:
            start = b.load(cursor, align=4)
            self.guard(b.icmp_unsigned("<=", start, length), 10)
            count = b.sub(length, start)
            self.guard(b.icmp_unsigned("<=", count, w(flow.text)), 13)
            text = Utf8(module).fn
            rc = b.call(text, [ptr(b, data, start), count, ptr(b, inputs, len(flow.inputs))])
            require_call(b, fn, rc)
        b.ret(b.call(step, [inputs, out] if owned else [state, inputs, out]))


def reductions(flow, proof, owned=False):
    """Match the exact success obligations of this freshly verified program."""
    required = {
        (f"rule/{i}/table/{j}/invariant", "invariant")
        for i in range(len(flow.rules))
        for j in range(len(flow.tables))
    }
    required.update((f"rule/{i}/ensures", "postcondition") for i in range(len(flow.rules)))
    facts = {(r["at"], r["kind"]) for r in proof["obligations"] if r["status"] == "proved"}
    if owned:
        required.update(
            (f"initial/table/{j}/invariant", "initial") for j in range(len(flow.tables))
        )
    if not required <= facts:
        raise Fault("inconsistent", "flow", reason="missing transition evidence")
    arithmetic = frozenset(
        (r["at"], r["op"])
        for r in proof["obligations"]
        if r["kind"] == "overflow"
        and r["status"] == "proved"
        and r.get("op") in ("add", "sub", "mul")
        and not r["at"].startswith("old/")
        and "/ensures" not in r["at"]
        and not (r["at"].startswith("rule/") and "/table/" in r["at"])
    )
    return len(required), arithmetic


def compile_flow(flow, opt=3, *, policy="proved", owned=False):
    if type(owned) is not bool or policy not in ("guarded", "proved") or opt not in (0, 3):
        raise Fault("usage", expected="guarded or proved, optimization 0 or 3")
    if parse_flow(flow.source()) != flow:
        raise Fault("inconsistent", "flow")
    proof = verify_flow(flow)
    if proof["status"] != "proved":
        raise Fault("unverified", detail=proof)
    reduced = opt == 3 and policy == "proved"
    count, arithmetic = reductions(flow, proof, owned) if reduced else (0, frozenset())
    context = target_machine(opt)
    rows = private_state(context[0], flow.words) if owned else None
    step = Step(context[0], flow, reduced, arithmetic, rows).fn
    Frame(context[0], flow, step, owned)
    if owned:
        observe(context[0], rows)
    return emit(
        context,
        opt,
        {
            "linked": flow.identity,
            "proof": proof["key"],
            "policy": "proved-rows" if reduced else "guarded-rows",
            "discharged": {
                "assertions": count,
                "arithmetic": [list(k) for k in sorted(arithmetic)],
            },
            "state_words": flow.words,
            "output_words": len(flow.outputs),
            "max_frame": MAX_FRAME,
        },
        runtime=DRIVER,
        abi="owned32-v1" if owned else "row32-v1",
    )


def build_flow(flow, path, opt=3, *, policy="proved"):
    obj = compile_flow(flow, opt, policy=policy, owned=True)
    flags = [
        "AX_OWNED=1",
        f"AX_STATE={max(1, flow.words)}",
        f"AX_OUTPUTS={len(flow.outputs)}",
        f"AX_FRAME={MAX_FRAME}",
    ]
    return deliver(obj, path, lambda work: link_with(obj, work, DRIVER, flags))
