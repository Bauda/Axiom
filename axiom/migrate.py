"""Checked wire migration. All input is replayed. A new copy requires full trace preservation."""

from .core import Fault
from .flow_relation import Adapter, compare_flows
from .flow_runtime import Machine, Rejected
from .journal import Tip, checksum, header, locked, packet, replay, staged


def migrate(adapter, source, out, expected=None):
    a, b = adapter.old, adapter.new
    header(a)
    root = header(b)
    if a.schema >= b.schema:
        raise Fault("flow_schema", "schema", expected="a higher schema for the target")
    proof = compare_flows(adapter)
    if proof["status"] != "proved":
        raise Fault("unverified", "migration", detail=proof)
    before, after = Machine(a), Machine(b)
    with locked(source) as stream, staged(out) as copy:
        if copy.write(root) != len(root):
            raise OSError("short header")
        current = Tip(0, len(root), checksum(b"start", root))

        def convert(frame):
            nonlocal current
            try:
                answer = before.apply(frame)
                translated = adapter.translate(frame)
                updated = after.apply(translated)
            except Rejected as e:
                raise Fault("journal_replay", record=current.count + 1) from e
            projected = b"\t".join(adapter.project(updated[:-1].split(b"\t"))) + b"\n"
            if projected != answer:
                raise Fault("inconsistent", "migration", record=current.count + 1)
            data, current = packet(current, translated, updated)
            if copy.write(data) != len(data):
                raise OSError("short entry")
            return answer

        previous, _ = replay(stream, a, convert, expected)
        check = Machine(b)
        other, _ = replay(copy, b, check.reply, current.stamp.hex())
        if (
            previous.count != other.count
            or before.snapshot() != after.snapshot()
            or check.snapshot() != after.snapshot()
        ):
            raise Fault("inconsistent", "migration")
    return {
        "status": "migrated",
        "before": a.identity,
        "after": b.identity,
        "proof": proof["key"],
        "source_tip": previous.stamp.hex(),
        **current.info(),
    }


def flags(old, new, args, *, migration):
    from .cli import argument

    defaults = {}
    condition = None
    other = "--expect" if migration else "--except"
    if len(args) % 2:
        raise Fault("usage", expected=["--default NAME=VALUE", other + " VALUE"])
    for i in range(0, len(args), 2):
        flag, v = args[i : i + 2]
        if flag == "--default":
            name, sep, value = v.partition("=")
            if not sep or name in defaults:
                raise Fault("usage", expected="unique --default NAME=VALUE")
            defaults[name] = argument(value)
        elif flag == other and condition is None and v.strip():
            condition = v
        else:
            raise Fault("usage", expected=["--default NAME=VALUE", other + " VALUE"])
    return Adapter(old, new, tuple(sorted(defaults.items()))), condition
