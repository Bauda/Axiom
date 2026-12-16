"""One record of an already verified local batch, with aligned visible observations."""

from dataclasses import dataclass

from .batch import ELEMENT, maximum
from .batch_runtime import transform
from .core import TRUE, Definition, Fault
from .verify import Encoder, domain, from_bits, has_bits, word, z

STORED = ("take", "unique", "scan", "reduce")


@dataclass(frozen=True)
class Cell:
    value: object
    present: object


@dataclass(frozen=True)
class Step:
    state: dict
    emits: object
    value: object


def equal_value(a, b):
    # At observable positions both values fit u32 by the two independent proofs.
    # A projected relation can still be defined modulo 2^32 off the reachable set.
    if has_bits(a) or has_bits(b):
        return word(a, 32) == word(b, 32)
    return a == b


def equal_output(left, right):
    return z.And(
        left.emits == right.emits, z.Implies(left.emits, equal_value(left.value, right.value))
    )


def observed(batch, values):
    """Concrete hints for finding affine relations. Never used as proof assumptions."""
    state = {}
    stream = list(values)
    for i, stage in enumerate(batch.stages):
        prior = stream
        stream = transform(stage, prior, f"stage/{i}")
        if stage.op == "unique":
            state[i] = prior[-1] if prior else None
        elif stage.op == "take":
            state[i] = len(stream)
        elif stage.op in ("scan", "reduce"):
            state[i] = stream[-1] if stream else stage.argument
    return state


def unsigned_image(value):
    """Expose an existing 32-bit unsigned image, never truncate an intermediate."""
    if from_bits(value) and value.arg(0).size() == 32:
        return value.arg(0)
    if z.is_int_value(value) and 0 <= value.as_long() < 2**32:
        return z.BitVecVal(value.as_long(), 32)
    return None


def less_equal(a, b):
    x, y = unsigned_image(a), unsigned_image(b)
    if x is None or y is None:
        return a <= b
    return z.ULE(x, y)


def choose(condition, a, b):
    x, y = unsigned_image(a), unsigned_image(b)
    if x is None or y is None:
        return z.If(condition, a, b)
    # Exact for the two unsigned images on either branch. No range assumption
    # about the incoming state is needed. See bench.sequence_lemmas.
    if z.eq(condition, a < b):
        condition = z.ULT(x, y)
    elif z.eq(condition, a > b):
        condition = z.UGT(x, y)
    return z.BV2Int(z.If(condition, x, y))


class ImageEncoder(Encoder):
    """Local postprocessing for the paired, already safety-checked transition."""

    def expr(self, e, env, at, active=True, bit_consumer=False):
        result = super().expr(e, env, at, active, bit_consumer)
        if e.ty != "u32":
            return result
        if e.op in ("min", "max", "if") and z.is_app_of(result, z.Z3_OP_ITE):
            return choose(*result.children())
        if e.op == "mod" and e.args[1].op == "lit" and z.is_sub(result):
            divisor = e.args[1].value
            if 1 < divisor < 2**32 and divisor & (divisor - 1) == 0:
                a = result.arg(0)
                x = unsigned_image(a)
                if x is not None and z.eq(result, a - (a / divisor) * divisor):
                    return z.BV2Int(x & (divisor - 1))
        return result


class Machine:
    def __init__(self, batch, side, bits, images=False):
        self.batch = batch
        self.slots = {i: s for i, s in enumerate(batch.stages) if s.op in STORED}
        self.bits = bits
        self.start = {}
        self.symbols = {}
        self.choose = choose if images else z.If
        encoder = ImageEncoder if images else Encoder
        self.enc = encoder(Definition("item", ELEMENT, "bool", TRUE, TRUE, TRUE))
        for i, s in self.slots.items():
            first = s.argument if s.op in ("scan", "reduce") else 0
            name = f"{side}_{i}"
            raw = z.BV2Int(z.BitVec(name, 32)) if bits and s.op != "take" else z.Int(name)
            flag = z.Bool(name + "_seen") if s.op == "unique" else z.BoolVal(True)
            self.start[i] = Cell(z.IntVal(first), z.BoolVal(s.op != "unique"))
            self.symbols[i] = Cell(raw, flag)

    def valid(self, state):
        facts = []
        for i, s in self.slots.items():
            cell = state[i]
            value = cell.value
            if s.op == "take":
                facts.extend((value >= 0, value <= s.value))
            else:
                facts.append(domain(value, "u32"))
            if s.op != "unique":
                facts.append(cell.present)
            if s.op in ("scan", "reduce"):
                facts.append(self.term(s.invariant, value))
        return z.And(*facts)

    def term(self, expression, *args):
        # Both safety proofs are required before comparison. The scalar encoding
        # on unreachable arguments is only an extension of a predicate. No such
        # argument may serve as a reported input without a complete replay.
        self.enc.goals.clear()
        return self.enc.expr(expression, args, "item")

    def step(self, state, raw):
        live = z.BoolVal(True)
        value = raw
        updates = {}
        for i, s in enumerate(self.batch.stages):
            match s.op:
                case "map":
                    value = self.term(s.value, value)
                case "where":
                    live = z.And(live, self.term(s.value, value))
                case "unique":
                    last = state[i]
                    different = z.Or(z.Not(last.present), z.Not(equal_value(value, last.value)))
                    updates[i] = Cell(
                        self.choose(live, value, last.value), z.Or(live, last.present)
                    )
                    live = z.And(live, different)
                case "take":
                    used = state[i].value
                    live = z.And(live, used < s.value)
                    updates[i] = Cell(z.If(live, used + 1, used), z.BoolVal(True))
                case "scan" | "reduce":
                    old = state[i].value
                    value = self.choose(live, self.term(s.value, value, old), old)
                    updates[i] = Cell(value, z.BoolVal(True))
                    if s.op == "reduce":
                        # Only the last stage can reduce. Observe the terminal
                        # value of the prefix even when its last word was skipped.
                        live = z.BoolVal(True)
                case _:
                    raise Fault("unsupported", "batch.compare")
        return Step(updates, live, value)

    def project(self, index, value):
        for stage in self.batch.stages[index + 1 :]:
            if stage.op != "map":
                break
            value = self.term(stage.value, value)
        return value

    def symbol(self, name):
        return z.BV2Int(z.BitVec(name, 32)) if self.bits else z.Int(name)

    def legal(self, x):
        top = maximum(self.batch.input)
        if self.bits:
            return z.ULE(word(x, 32), top)
        return z.And(x >= 0, x <= top)
