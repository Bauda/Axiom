"""Direct object emission for verified scalar definitions on x86-64."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import VERSION
from .core import BOUNDS, Definition, Fault, digest
from .verify import verify
from .widen import floor_operation, logical_width

try:
    import llvmlite
    from llvmlite import binding as llvm
    from llvmlite import ir
except (ImportError, OSError):
    llvm = ir = None

WIDTH = {"bool": 1, "u8": 8, "u32": 32, "i64": 64}
RUNTIME = Path(__file__).with_name("driver.c")


def integer(bits, n):
    return ir.Constant(ir.IntType(bits), n)


class Lower:
    """SSA lowering with a checked native entry and explicit branch-local traps."""

    def __init__(self, module, d, proved=frozenset()):
        self.proved = proved
        word = ir.IntType(64).as_pointer()
        signature = ir.FunctionType(ir.IntType(32), [word, word])
        self.fn = ir.Function(module, signature, "ax_eval")
        self.builder = b = ir.IRBuilder(self.fn.append_basic_block("entry"))
        self.env = []
        for i, t in enumerate(d.types):
            raw = b.load(b.gep(self.fn.args[0], [integer(64, i)]), align=8)
            self.env.append(self.narrow(raw, t, 2))
        self.precondition(d.pre)
        result = self.expr(d.body, "body")
        b.store(self.extend(result), self.fn.args[1], align=8)
        b.ret(integer(32, 0))

    logical_bits = 0

    def precondition(self, pre):
        self.logical_bits = logical_width(pre)
        self.guard(self.expr(pre, "pre"), 3)
        self.logical_bits = 0

    def guard(self, ok, status):
        b = self.builder
        yes = self.fn.append_basic_block("pass")
        no = self.fn.append_basic_block("reject")
        b.cbranch(ok, yes, no)
        b.position_at_end(no)
        b.ret(integer(32, status))
        b.position_at_end(yes)

    def extend(self, x):
        if x.type.width == 64:
            return x
        return self.builder.zext(x, ir.IntType(64))

    def narrow(self, x, ty, status=4):
        if ty == "i64":
            return x
        b = self.builder
        hi = 1 if ty == "bool" else BOUNDS[ty][1]
        # An unsigned comparison also rejects negative signed i64 inputs.
        self.guard(b.icmp_unsigned("<=", x, integer(64, hi)), status)
        return b.trunc(x, ir.IntType(WIDTH[ty]))

    def branch(self, cond, on_true, on_false):
        b = self.builder
        yes = self.fn.append_basic_block("yes")
        no = self.fn.append_basic_block("no")
        done = self.fn.append_basic_block("join")
        b.cbranch(cond, yes, no)
        b.position_at_end(yes)
        left = on_true()
        lpred = b.block
        b.branch(done)
        b.position_at_end(no)
        right = on_false()
        rpred = b.block
        b.branch(done)
        b.position_at_end(done)
        value = b.phi(left.type)
        value.add_incoming(left, lpred)
        value.add_incoming(right, rpred)
        return value

    def expr(self, e, path):
        op = e.op
        b = self.builder
        if e.ty == "int" and not self.logical_bits:
            raise Fault("native_unsupported", op="executable logical integer")
        if op == "var":
            return self.env[e.value]
        if op == "lit":
            width = self.logical_bits if e.ty == "int" else WIDTH[e.ty]
            return integer(width, int(e.value))
        x = self.expr(e.args[0], path + "/0")
        if op == "if":
            return self.branch(
                x,
                lambda: self.expr(e.args[1], path + "/1"),
                lambda: self.expr(e.args[2], path + "/2"),
            )
        if op == "and":
            return self.branch(x, lambda: self.expr(e.args[1], path + "/1"), lambda: integer(1, 0))
        if op == "or":
            return self.branch(x, lambda: integer(1, 1), lambda: self.expr(e.args[1], path + "/1"))
        if op == "not":
            return b.not_(x)
        if op == "int":
            extend = b.sext if e.args[0].ty == "i64" else b.zext
            return extend(x, ir.IntType(self.logical_bits))
        if op.startswith("to_"):
            if e.args[0].ty == "int":
                low, high = BOUNDS[e.ty]
                self.guard(
                    b.and_(
                        b.icmp_signed(">=", x, x.type(low)), b.icmp_signed("<=", x, x.type(high))
                    ),
                    4,
                )
                target = WIDTH[e.ty]
                return x if x.type.width == target else b.trunc(x, ir.IntType(target))
            return self.narrow(self.extend(x), e.ty)
        y = self.expr(e.args[1], path + "/1")
        signed = e.args[0].ty in ("i64", "int")
        compare = b.icmp_signed if signed else b.icmp_unsigned
        predicates = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}
        if op in predicates:
            return compare(predicates[op], x, y)
        if op in ("min", "max"):
            return b.select(compare("<" if op == "min" else ">", x, y), x, y)
        if op in ("band", "bor", "bxor"):
            return {"band": b.and_, "bor": b.or_, "bxor": b.xor}[op](x, y)
        if op in ("shl", "shr"):
            self.guard(compare("<", y, integer(y.type.width, y.type.width)), 7)
            if op == "shr":
                return b.lshr(x, y)
            shifted = b.shl(x, y)
            self.guard(compare("==", b.lshr(shifted, y), x), 4)
            return shifted
        if op in ("div", "mod"):
            self.guard(compare("!=", y, integer(y.type.width, 0)), 5)
            if e.ty == "int":
                return floor_operation(b, op, x, y, integer(32, self.logical_bits))
            if signed:
                self.guard(
                    b.or_(
                        compare("!=", x, integer(64, -(2**63))), compare("!=", y, integer(64, -1))
                    ),
                    4,
                )
                return b.sdiv(x, y) if op == "div" else b.srem(x, y)
            return b.udiv(x, y) if op == "div" else b.urem(x, y)
        if op in ("add", "sub", "mul"):
            if e.ty == "int":
                # logical_width bounds every such node before lowering.
                return getattr(b, op)(x, y)
            if (path, op) in self.proved:
                # Plain modular IR, without poison-producing no-wrap annotations.
                return getattr(b, op)(x, y)
            operation = getattr(b, ("s" if signed else "u") + op + "_with_overflow")
            pair = operation(x, y)
            self.guard(b.not_(b.extract_value(pair, 1)), 4)
            return b.extract_value(pair, 0)
        raise Fault("native_unsupported", op=op)


@dataclass
class Object:
    code: bytes
    source_ir: str
    optimized_ir: str
    assembly: str
    metadata: dict


def compile_object(d: Definition, opt=3, *, policy="simplify"):
    from .relate import optimize

    if policy not in ("guarded", "proved", "simplify"):
        raise Fault("usage", expected="guarded, proved or simplify")
    if opt not in (0, 3):
        raise Fault("usage", expected="optimization 0 or 3")
    if llvm is None:
        raise Fault("backend_missing")
    proof = verify(d)
    if proof["status"] != "proved":
        raise Fault("unverified", detail=proof)
    lowered, rewrite = optimize(d) if policy == "simplify" and opt else (d, None)
    exact = verify(lowered) if rewrite else proof
    if exact["status"] != "proved":
        raise Fault("unverified", detail=exact)
    proved = {
        (g["at"], g["op"])
        for g in exact["obligations"]
        if opt
        and policy != "guarded"
        and g["kind"] == "overflow"
        and g["status"] == "proved"
        and g["at"].startswith("body")
        and g["op"] in ("add", "sub", "mul")
    }
    context = target_machine(opt)
    Lower(context[0], lowered, proved)
    return emit(
        context,
        opt,
        {
            "linked": d.identity,
            "proof": proof["key"],
            "lowered": lowered.identity,
            "lowered_proof": exact["key"],
            "rewrite": rewrite,
            "policy": policy,
            "discharged": sorted(proved),
        },
    )


def target_machine(opt):
    if opt not in (0, 3):
        raise Fault("usage", expected="optimization 0 or 3")
    if llvm is None:
        raise Fault("backend_missing")
    llvm.initialize_native_target()
    llvm.initialize_native_asmprinter()
    triple = llvm.get_default_triple()
    if not triple.startswith("x86_64") or sys.platform not in ("win32", "linux"):
        raise Fault("native_unsupported", target=triple)
    machine = llvm.Target.from_triple(triple).create_target_machine(
        cpu="x86-64", opt=opt, reloc="pic", codemodel="small"
    )
    module = ir.Module(name="axiom")
    module.triple = triple
    module.data_layout = str(machine.target_data)
    return module, machine


def emit(context, opt, evidence, *, runtime=RUNTIME, abi="array64-v1"):
    module, machine = context
    triple = module.triple
    raw = str(module)
    bound = llvm.parse_assembly(raw)
    bound.verify()
    if opt:
        pto = llvm.create_pipeline_tuning_options(speed_level=opt, size_level=0)
        with llvm.create_pass_builder(machine, pto) as passes, passes.getModulePassManager() as pm:
            pm.run(bound, passes)
        bound.verify()
    ir_text = str(bound)
    assembly = machine.emit_assembly(bound)
    code = machine.emit_object(bound)
    if not code.startswith(b"\x64\x86" if os.name == "nt" else b"\x7fELF"):
        raise Fault("object_format", target=triple)
    inputs = {
        **evidence,
        "compiler": VERSION,
        "llvm": llvm.llvm_version_info,
        "binding": llvmlite.__version__,
        "target": triple,
        "cpu": "x86-64",
        "codemodel": "small",
        "opt": opt,
        "layout": module.data_layout,
        "abi": abi,
        "runtime": hashlib.sha256(runtime.read_bytes()).hexdigest(),
        "ir": hashlib.sha256(raw.encode()).hexdigest(),
    }
    return Object(
        code,
        raw,
        ir_text,
        assembly,
        {
            "inputs": inputs,
            "object_sha256": hashlib.sha256(code).hexdigest(),
            "id": digest("object", inputs),
            "bytes": len(code),
        },
    )


@lru_cache(maxsize=1)
def msvc():
    if shutil.which("cl.exe") and os.environ.get("LIB") and os.environ.get("INCLUDE"):
        return shutil.which("cl.exe"), dict(os.environ)
    program_files = Path(os.environ["PROGRAMFILES(X86)"])
    vswhere = program_files / "Microsoft Visual Studio/Installer/vswhere.exe"
    if not vswhere.is_file():
        raise Fault("linker_missing", expected="MSVC x64 tools and Windows SDK")
    location = (
        subprocess.check_output(
            [
                str(vswhere),
                "-latest",
                "-products",
                "*",
                "-requires",
                "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                "-property",
                "installationPath",
                "-utf8",
            ],
            timeout=15,
        )
        .decode("utf-8-sig")
        .strip()
    )
    if not location:
        raise Fault("linker_missing", expected="MSVC x64 tools")
    vcvars = Path(location) / "VC/Auxiliary/Build/vcvars64.bat"
    if not vcvars.is_file():
        raise Fault("linker_missing", expected="vcvars64.bat")
    # Only the trusted, fixed developer environment script is passed through cmd.exe.
    raw = subprocess.check_output(
        [
            str(Path(os.environ["SYSTEMROOT"]) / "System32/cmd.exe"),
            "/d",
            "/u",
            "/c",
            "call vcvars64.bat >nul && set",
        ],
        cwd=vcvars.parent,
        timeout=30,
    )
    env = {}
    for line in raw.decode("utf-16-le").splitlines():
        key, sep, value = line.partition("=")
        if sep and key:
            env[key.upper()] = value
    compiler = shutil.which("cl.exe", path=env.get("PATH", ""))
    if not compiler:
        raise Fault("linker_missing", expected="cl.exe")
    return compiler, env


def link(d: Definition, obj: Object, work: Path):
    flags = [
        f"AX_N={len(d.params)}",
        f"AX_BOOLS={sum((ty == 'bool') << i for i, ty in enumerate(d.types))}U",
        f"AX_RETBOOL={int(d.ret == 'bool')}",
    ]
    return link_with(obj, work, RUNTIME, flags)


def link_with(obj, work, runtime, flags):
    (work / "unit.obj").write_bytes(obj.code)
    shutil.copyfile(runtime, work / "driver.c")
    binary = work / ("program.exe" if os.name == "nt" else "program")
    env = None
    if os.name == "nt":
        compiler, env = msvc()
        args = [
            compiler,
            "/nologo",
            "/O2",
            "/MT",
            "/W4",
            *["/D" + f for f in flags],
            "driver.c",
            "unit.obj",
            "/Fe:program.exe",
            "/link",
            "/INCREMENTAL:NO",
        ]
    else:
        compiler = shutil.which("cc")
        if not compiler:
            raise Fault("linker_missing", expected="cc")
        args = [
            compiler,
            "-O2",
            "-std=c11",
            "-Wall",
            *["-D" + f for f in flags],
            "driver.c",
            "unit.obj",
            "-o",
            "program",
        ]
    p = subprocess.run(args, cwd=work, capture_output=True, env=env, timeout=60)
    if p.returncode != 0 or not binary.exists():
        raise Fault(
            "link_error",
            exit=p.returncode,
            diagnostic=(p.stdout + p.stderr).decode(errors="replace")[-1600:],
        )
    return binary


def build(d: Definition, path, opt=3, *, policy="simplify"):
    return publish(d, compile_object(d, opt, policy=policy), path)


def publish(d, obj, path):
    return deliver(obj, path, lambda work: link(d, obj, work))


def deliver(obj, path, make_binary):
    path = Path(path).absolute()
    if path.exists() or path.is_symlink():
        raise Fault("output_exists")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        binary = make_binary(Path(tmp))
        hashed = hashlib.sha256(binary.read_bytes()).hexdigest()
        # A same-volume hard link publishes a complete file and cannot clobber a concurrent writer.
        os.link(binary, path)
    return {
        "status": "built",
        "sha256": hashed,
        "size": path.stat().st_size,
        "object": obj.metadata,
    }
