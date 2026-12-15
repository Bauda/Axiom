"""Checked native calls. Tail groups use a single bounded stack frame and explicit back edges."""

from .core import Fault
from .modular import Engine
from .native import Lower, emit, integer, ir, publish, target_machine


def alloc(builder, n):
    slot = builder.alloca(ir.IntType(64), size=integer(32, max(1, n)))
    slot.align = 8
    return slot


def ptr(builder, base, i):
    return builder.gep(base, [integer(64, i)])


def require_call(builder, fn, rc):
    ok = fn.append_basic_block("resume")
    failed = fn.append_basic_block("failure")
    builder.cbranch(builder.icmp_unsigned("==", rc, integer(32, 0)), ok, failed)
    builder.position_at_end(failed)
    builder.ret(rc)
    builder.position_at_end(ok)


class Group(Lower):
    def __init__(self, module, names, functions):
        self.proved = frozenset()
        self.fn = fn = functions[names[0]][0]
        self.builder = b = ir.IRBuilder(fn.append_basic_block("entry"))
        params = module.units[names[0]].signature.types
        recursive = module.units[names[0]].tail is not None
        values = fn.args[0]
        if recursive:
            values = alloc(b, len(params))
            for i in range(len(params)):
                b.store(b.load(ptr(b, fn.args[0], i), align=8), ptr(b, values, i), align=8)
        words = max((len(step.args) for n in names for step in module.units[n].steps), default=0)
        scratch = alloc(b, words)
        out = alloc(b, 1)
        entries = {n: fn.append_basic_block("member") for n in names}
        if len(entries) == 1:
            b.branch(entries[names[0]])
        else:
            bad = fn.append_basic_block("no_slot")
            dispatch = b.switch(fn.args[2], bad)
            for i, n in enumerate(names):
                dispatch.add_case(integer(32, i), entries[n])
            b.position_at_end(bad)
            b.ret(integer(32, 2))
        for name in names:
            b.position_at_end(entries[name])
            unit = module.units[name]
            self.env = []
            for i, ty in enumerate(params):
                self.env.append(self.narrow(b.load(ptr(b, values, i), align=8), ty, 2))
            self.guard(self.expr(unit.signature.pre, "pre"), 3)
            for i, step in enumerate(unit.steps):
                for j, e in enumerate(step.args):
                    v = self.extend(self.expr(e, f"let/{i}/{j}"))
                    b.store(v, ptr(b, scratch, j), align=8)
                target, slot = functions[step.target]
                rc = b.call(target, [scratch, out, integer(32, slot)])
                require_call(b, fn, rc)
                self.env.append(self.narrow(b.load(out, align=8), step.ret))
            if unit.tail:
                jump = fn.append_basic_block("step")
                finish = fn.append_basic_block("base")
                b.cbranch(self.expr(unit.guard, "guard"), jump, finish)
                b.position_at_end(jump)
                args = [self.expr(e, f"tail/{j}") for j, e in enumerate(unit.tail.args)]
                self.guard(b.icmp_unsigned("<", args[0], self.env[0]), 8)
                for i, v in enumerate(args):
                    b.store(self.extend(v), ptr(b, values, i), align=8)
                b.branch(entries[unit.tail.target])
                b.position_at_end(finish)
            result = self.expr(unit.body, "body")
            b.store(self.extend(result), fn.args[1], align=8)
            b.ret(integer(32, 0))


def compile_module(module, opt=3):
    proof = Engine().verify(module)
    if proof["status"] != "proved":
        raise Fault("unverified", detail=proof)
    context = target_machine(opt)
    ir_module = context[0]
    word = ir.IntType(64).as_pointer()
    status = ir.IntType(32)
    signature = ir.FunctionType(status, [word, word, status])
    functions = {}
    groups = []

    # Enumerate reachable groups from the entry in source-independent call
    # order. Local symbols depend on slots only, never on a user-supplied name.
    def include(name):
        if name in functions:
            return
        names = module.groups[name]
        fn = ir.Function(ir_module, signature, f"unit_{len(groups)}")
        fn.linkage = "internal"
        groups.append(names)
        for i, k in enumerate(names):
            functions[k] = (fn, i)
        for k in names:
            for dep in module.units[k].dependencies:
                include(dep)

    include(module.entry)
    for names in groups:
        Group(module, names, functions)
    main = ir.Function(ir_module, ir.FunctionType(status, [word, word]), "ax_eval")
    b = ir.IRBuilder(main.append_basic_block("entry"))
    target, slot = functions[module.entry]
    b.ret(b.call(target, [*main.args, integer(32, slot)]))
    return emit(
        context,
        opt,
        {
            "linked": module.identity,
            "proof": proof["key"],
            "policy": "guarded-module",
            "units": len(functions),
            "groups": len(groups),
            "visits": module.visits[module.entry],
        },
    )


def build_module(module, path, opt=3):
    return publish(module.units[module.entry].signature, compile_module(module, opt), path)
