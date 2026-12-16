"""Parse a restricted familiar expression. Never evaluate model text as Python."""

import ast
import re
from dataclasses import replace

from .core import Fault
from .parse import parse
from .verify import verify

BIN = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.FloorDiv: "div", ast.Mod: "mod"}
BIT = {
    ast.BitAnd: "band",
    ast.BitOr: "bor",
    ast.BitXor: "bxor",
    ast.LShift: "shl",
    ast.RShift: "shr",
}
CMP = {ast.Lt: "lt", ast.LtE: "le", ast.Gt: "gt", ast.GtE: "ge", ast.Eq: "eq", ast.NotEq: "ne"}


def fold(op, args):
    v = args[-1]
    for a in reversed(args[:-1]):
        v = f"{op} {a} {v}"
    return v


def read_infix(text):
    if len(text) > 4096 or not text.isascii():
        raise Fault("limit", resource="infix")
    text = re.sub(r"^return[ \t]+", "", text.strip(), count=1)
    if "#" in text or "\\" in text:
        raise Fault("syntax", "body", expected="one infix expression")
    try:
        tree = ast.parse(text, mode="eval")
    except (ValueError, SyntaxError, RecursionError) as e:
        raise Fault("syntax", "body", expected="one infix expression") from e
    if sum(1 for _ in ast.walk(tree)) > 256:
        raise Fault("limit", resource="infix nodes")
    return tree.body


def project(d, node, mode, *, predicate=False):
    """Emit the same parse tree as checked core, signed machine code or exact intent."""
    names = dict(d.params)
    lift = {"checked": "", "wide": "to_i64 ", "floor": "to_i64 ", "logic": "int "}[mode]
    remaining = 1024

    def boolean(n):
        if isinstance(n, ast.Name):
            return names.get(n.id) == "bool"
        if isinstance(n, ast.Constant):
            return type(n.value) is bool
        if isinstance(n, ast.IfExp):
            return boolean(n.body) and boolean(n.orelse)
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.BitXor, ast.BitOr, ast.BitAnd)):
            return boolean(n.left) and boolean(n.right)
        return isinstance(n, (ast.Compare, ast.BoolOp)) or (
            isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not)
        )

    def truth(n):
        # Only conditional positions use numeric truth values. In value position
        # Python and/or can return operands, which are not core booleans.
        if mode == "checked":
            return go(n)
        if isinstance(n, ast.BoolOp):
            return fold("and" if isinstance(n.op, ast.And) else "or", [truth(a) for a in n.values])
        if isinstance(n, ast.IfExp):
            return f"if {truth(n.test)} {truth(n.body)} {truth(n.orelse)}"
        value = go(n)
        if boolean(n):
            return value
        return "ne " + value + (" int 0" if mode == "logic" else " 0")

    def bit_tree(n):
        nonlocal remaining
        remaining -= 1
        if remaining < 0:
            raise Fault("limit", resource="bitwise expression")
        if isinstance(n, ast.BinOp) and type(n.op) in BIT:
            if isinstance(n.op, ast.BitAnd):
                for mask, word in ((n.left, n.right), (n.right, n.left)):
                    if isinstance(mask, ast.UnaryOp) and isinstance(mask.op, ast.Invert):
                        # The uncomplemented u32 operand clears all bits above bit 31.
                        return f"band {bit_tree(word)} bxor {bit_tree(mask.operand)} 4294967295"
            return f"{BIT[type(n.op)]} {bit_tree(n.left)} {bit_tree(n.right)}"
        if isinstance(n, ast.Name) and n.id in names and names[n.id] != "bool":
            return "to_u32 " + n.id
        if isinstance(n, ast.Constant) and type(n.value) is int and 0 <= n.value < 2**32:
            return "to_u32 " + str(n.value)
        if isinstance(n, (ast.IfExp, ast.Call)) or (isinstance(n, ast.BinOp) and type(n.op) in BIN):
            # In the logical relation this is an explicit, checked narrowing from
            # the exact mathematical value. Native proposals must prove agreement.
            return "to_u32 " + go(n)
        raise Fault("syntax", "body", expected="bit operations on unsigned words")

    def go(n):
        nonlocal remaining
        remaining -= 1
        if remaining < 0:
            raise Fault("limit", resource="expanded expression")
        if isinstance(n, ast.Name):
            if n.id not in names:
                raise Fault("unbound", "body", name=n.id[:64])
            return (lift if names[n.id] != "bool" else "") + n.id
        if isinstance(n, ast.Constant):
            if type(n.value) is bool:
                return str(n.value).lower()
            if type(n.value) is int and n.value < 2**63:
                return ("int " if mode == "logic" else "") + str(n.value)
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not):
                return "not " + truth(n.operand)
            if (
                isinstance(n.op, ast.USub)
                and isinstance(n.operand, ast.Constant)
                and type(n.operand.value) is int
            ):
                return ("int " if mode == "logic" else "") + str(-n.operand.value)
        if isinstance(n, ast.BinOp) and type(n.op) in BIT:
            if boolean(n):
                a, b = go(n.left), go(n.right)
                if isinstance(n.op, ast.BitXor):
                    return f"ne {a} {b}"
                # Equality evaluates both operands, in order. When equal we can
                # return either, otherwise AND is false and OR is true.
                if len(a) + len(b) + min(len(a), len(b)) > 65520:
                    raise Fault("limit", resource="eager boolean")
                op = "and eq" if isinstance(n.op, ast.BitAnd) else "or ne"
                return f"{op} {a} {b} {min((a, b), key=len)}"
            if mode == "checked":
                return f"{BIT[type(n.op)]} {go(n.left)} {go(n.right)}"
            if (
                isinstance(n.op, (ast.LShift, ast.RShift))
                and isinstance(n.left, ast.Constant)
                and type(n.left.value) is int
                and isinstance(n.right, ast.Constant)
                and type(n.right.value) is int
                and 0 <= n.left.value < 2**63
                and 0 <= n.right.value < 63
            ):
                # A closed shift in mathematical context is an integer literal.
                v = (
                    n.left.value << n.right.value
                    if isinstance(n.op, ast.LShift)
                    else n.left.value >> n.right.value
                )
                if v < 2**63:
                    return ("int " if mode == "logic" else "") + str(v)
            return lift + bit_tree(n)
        if isinstance(n, ast.BinOp) and type(n.op) in BIN:
            op = BIN[type(n.op)]
            a, b = go(n.left), go(n.right)
            if len(a) + len(b) > 65536:
                raise Fault("limit", resource="expanded expression")
            basic = f"{op} {a} {b}"
            if mode == "floor" and op in ("div", "mod"):
                # The truncating quotient needs one correction only for a nonzero
                # remainder with opposite signs. The original safety checks stay.
                adjust = f"and ne mod {a} {b} 0 ne lt {a} 0 lt {b} 0"
                corrected = f"sub {basic} 1" if op == "div" else f"add {basic} {b}"
                return f"if {adjust} {corrected} {basic}"
            return basic
        if isinstance(n, ast.BoolOp):
            return fold("and" if isinstance(n.op, ast.And) else "or", [go(v) for v in n.values])
        if isinstance(n, ast.IfExp):
            return f"if {truth(n.test)} {go(n.body)} {go(n.orelse)}"
        if (
            isinstance(n, ast.Compare)
            and len(n.ops) == 1
            and isinstance(n.ops[0], (ast.In, ast.NotIn))
            and isinstance(n.comparators[0], (ast.Tuple, ast.List, ast.Set))
        ):
            items = n.comparators[0].elts
            if not 1 <= len(items) <= 16 or not all(
                isinstance(item, ast.Constant) and type(item.value) in (bool, int) for item in items
            ):
                raise Fault("syntax", "body", expected="one to sixteen integer or boolean literals")
            # Literal elements have no obligations. Repeating the same pure
            # operand on a path cannot introduce a new evaluation result.
            term = fold("or", [f"eq {go(n.left)} {go(item)}" for item in items])
            return "not " + term if isinstance(n.ops[0], ast.NotIn) else term
        if isinstance(n, ast.Compare) and all(type(op) in CMP for op in n.ops):
            terms = []
            for a, op, b in zip([n.left, *n.comparators[:-1]], n.ops, n.comparators, strict=True):
                terms.append(f"{CMP[type(op)]} {go(a)} {go(b)}")
            return fold("and", terms)
        if (
            isinstance(n, ast.Call)
            and not n.keywords
            and isinstance(n.func, ast.Name)
            and n.func.id not in names
        ):
            op = n.func.id
            if op in ("min", "max") and len(n.args) >= 2:
                return fold(op, [go(a) for a in n.args])
            if op == "abs" and len(n.args) == 1:
                if mode == "checked":
                    # Distance is a single familiar form. Check both endpoints
                    # and the nonnegative difference at their machine width.
                    arg = n.args[0]
                    if isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Sub):
                        a, b = go(arg.left), go(arg.right)
                    else:
                        a, b = go(arg), "0"
                    if len(a) + len(b) > 16000:
                        raise Fault("limit", resource="expanded expression")
                    return f"sub max {a} {b} min {a} {b}"
                a = go(n.args[0])
                if len(a) > 16000:
                    raise Fault("limit", resource="expanded expression")
                return f"max {a} sub 0 {a}"
        raise Fault("syntax", "body", construct=type(n).__name__)

    return truth(node) if predicate else go(node)


def infix(d, text):
    return d.put(project(d, read_infix(text), "checked"))


def exact(d, text, timeout_ms=3000):
    """Compile explicit mathematical intent. Prove agreement and original guarantees separately."""
    root = read_infix(text)
    ideal = project(d, root, "logic")
    lhs = "result" if d.ret == "bool" else "int result"
    attempts = []
    for mode in ("wide", "floor"):
        wide = project(d, root, mode)
        if d.ret != "bool":
            wide = f"to_{d.ret} {wide}"
        implementation = d.put(wide)
        # Construct the extra proof in a separate context. Never replace the authorized contract.
        checked_source = implementation.source().split("\n")
        checked_source[3] = f"post eq {lhs} {ideal}"
        goal = parse("\n".join(checked_source))
        if replace(goal, post=d.post) != implementation:
            raise Fault("inconsistent", reason="roundtrip")
        evidence = verify(goal, timeout_ms)
        if evidence["status"] == "proved":
            break
        if (
            mode == "wide"
            and evidence.get("code") in ("postcondition", "overflow")
            and any(isinstance(n, (ast.FloorDiv, ast.Mod)) for n in ast.walk(root))
        ):
            attempts.append(evidence)
            continue
        raise Fault("intent_unproved", detail=evidence, prior=attempts)
    original = verify(implementation, timeout_ms)
    if original["status"] != "proved":
        raise Fault("contract_unproved", detail=original)
    return implementation, {
        "intent": evidence,
        "contract": original,
        "lowering": mode,
        "prior": attempts,
    }
