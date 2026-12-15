"""Independent streaming reference. Python owns the row store, the guest sees values only."""

from .core import BOUNDS, Fault
from .evaluate import evaluate
from .flow import MAX_FRAME, STDIO

FNV_OFFSET = 2166136261
FNV_PRIME = 16777619
STATUS = {
    10: "frame",
    11: "schema",
    12: "type",
    13: "text",
    14: "requires",
    15: "bounds",
    16: "invariant",
    17: "ensures",
}


class Rejected(Exception):
    """External frame rejection. Does not grant access to data or modify the machine."""

    def __init__(self, status, at=""):
        self.status = status
        self.at = at
        super().__init__(STATUS[status], at)


def text_info(text, limit):
    if len(text) > limit or any(b in text for b in (b"\t", b"\r", b"\n", b"\0")):
        raise Rejected(13)
    try:
        n = len(text.decode("utf-8", "strict"))
    except UnicodeDecodeError as e:
        raise Rejected(13) from e
    h = FNV_OFFSET
    for b in text:
        h = ((h ^ b) * FNV_PRIME) & 0xFFFFFFFF
    return len(text), n, h


def decode(flow, frame):
    """Decode exactly one record, excluding the line feed."""
    if not frame or len(frame) > MAX_FRAME:
        raise Rejected(10)
    event = []
    cursor = 0
    for i, (_, ty) in enumerate((("schema", "u32"), *flow.inputs)):
        last = i == len(flow.inputs) and not flow.text
        end = len(frame) if last else frame.find(b"\t", cursor)
        if end < 0:
            raise Rejected(10)
        value = frame[cursor:end]
        if len(value) > 10 or not value.isdigit() or (len(value) > 1 and value[0] == 48):
            raise Rejected(10)
        n = int(value)
        if n > (1 if ty == "bool" else BOUNDS[ty][1]):
            raise Rejected(12)
        if not i:
            if n != flow.schema:
                raise Rejected(11)
        else:
            event.append(bool(n) if ty == "bool" else n)
        cursor = end + 1
    if flow.text:
        event.extend(text_info(frame[cursor:], flow.text))
    return tuple(event)


def sample_frame(flow):
    frames = [str(flow.schema), *(str(int(x)) for x in flow.sample[: len(flow.inputs)])]
    if flow.text:
        frames.append(flow.sample[-1])
    return "\t".join(frames).encode()


def zero(table):
    return tuple(False if t == "bool" else 0 for n, t in table.fields)


def indices(flow, event):
    if not evaluate(flow.requires, event, "requires"):
        raise Rejected(14, "requires")
    keys = []
    for i, t in enumerate(flow.tables):
        key = evaluate(t.key, event, f"table/{i}/key")
        if not 0 <= key < t.rows:
            raise Rejected(15, f"table/{i}/key")
        keys.append(key)
    return tuple(keys)


def invariant(flow, cells, prefix):
    i = 0
    for j, t in enumerate(flow.tables):
        at = f"{prefix}/table/{j}/invariant"
        if not evaluate(t.invariant, cells[i : i + len(t.fields)], at):
            raise Rejected(16, at)
        i += len(t.fields)


def transition(flow, event, cells):
    """Evaluate simultaneous writes into new values. The caller has already checked indices."""
    invariant(flow, cells, "old")
    scope = event + cells
    for i, (_, e) in enumerate(flow.lets):
        scope += (evaluate(e, scope, f"let/{i}"),)
    for i, r in enumerate(flow.rules):
        path = f"rule/{i}"
        if evaluate(r.guard, scope, path + "/when"):
            staged = list(cells)
            for pos, e in r.writes:
                staged[pos] = evaluate(e, scope, path + "/set/" + flow.cells[pos][0])
            updated = tuple(staged)
            invariant(flow, updated, path)
            after = scope + updated
            outputs = tuple(
                evaluate(e, after, path + "/emit/" + name)
                for e, (name, _) in zip(r.emits, flow.outputs, strict=True)
            )
            if not evaluate(flow.ensures, after + outputs, path + "/ensures"):
                raise Rejected(17, path + "/ensures")
            return updated, outputs, i
    raise Fault("inconsistent", "rule")


def encode(values):
    return b"\t".join(str(int(v)).encode() for v in values) + b"\n"


def rejected(status):
    return b"!" + STATUS[status].encode() + b"\n"


class Machine:
    """An owned, zero-initialized store. A transition completes before any store is replaced."""

    def __init__(self, flow):
        self.flow = flow
        self._data = tuple([zero(t)] * t.rows for t in flow.tables)
        invariant(flow, tuple(x for t in flow.tables for x in zero(t)), "initial")

    def snapshot(self):
        return tuple(tuple(rows) for rows in self._data)

    def apply(self, frame):
        flow = self.flow
        event = decode(flow, frame)
        keys = indices(flow, event)
        cells = tuple(v for state, k in zip(self._data, keys, strict=True) for v in state[k])
        updated, outputs, i = transition(flow, event, cells)
        writes = {p for p, _ in flow.rules[i].writes}
        stores = []
        start = 0
        for t, state, k in zip(flow.tables, self._data, keys, strict=True):
            end = start + len(t.fields)
            if any(start <= j < end for j in writes):
                stores.append((state, k, updated[start:end]))
            start = end
        response = encode(outputs)
        for state, k, row in stores:
            state[k] = row
        return response

    def reply(self, frame):
        try:
            return self.apply(frame)
        except Rejected as e:
            return rejected(e.status)


def frames(chunks):
    """Yield None once per too-long or unterminated record. Discard excess up to the next LF."""
    acc = bytearray()
    over = False
    for data in chunks:
        start = 0
        while start < len(data):
            pos = data.find(b"\n", start)
            end = pos if pos >= 0 else len(data)
            if not over:
                if len(acc) + end - start > MAX_FRAME:
                    over = True
                else:
                    acc.extend(data[start:end])
            if pos < 0:
                break
            yield None if over else bytes(acc)
            acc.clear()
            over = False
            start = pos + 1
    if over or acc:
        yield None


def serve(flow, streams):
    if set(streams) != set(STDIO) or streams[STDIO[0]] is streams[STDIO[1]]:
        raise Fault("effect", "stdio", expected=STDIO)
    reader, writer = (streams[k] for k in STDIO)
    if not reader.readable() or not writer.writable():
        raise Fault("effect", "stdio", expected=STDIO)
    machine = Machine(flow)
    get_chunk = getattr(reader, "read1", reader.read)
    for frame in frames(iter(lambda: get_chunk(65536), b"")):
        response = machine.reply(frame) if frame is not None else rejected(10)
        if writer.write(response) != len(response):
            raise OSError("short write")
        writer.flush()
