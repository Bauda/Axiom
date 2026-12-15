"""Owner-only workspace administration. These verbs are never dispatched by an edit session."""

from .core import Fault
from .parse import parse
from .store import Store


def revision(s):
    if not s.isascii() or not s.isdecimal() or len(s) > 19 or int(s) >= 2**63:
        raise Fault("revision")
    return int(s)


def administer(args, read):
    if len(args) < 2:
        raise Fault("usage", expected="store OP DB [ARGS]")
    op, path, *rest = args
    if op == "init" and rest:
        raise Fault("usage")
    with Store(path, create=op == "init") as store:
        snap = store.head()
        match [op, *rest]:
            case ["head" | "init"]:
                return snap.summary()
            case ["show", name] | ["show", name, _]:
                at = snap if len(rest) == 1 else store.checkout(revision(rest[-1]))
                d = store.read(at, name)
                return {
                    **at.summary(),
                    "binding": name,
                    "id": d.identity,
                    "interface": d.interface,
                    "source": d.source(),
                }
            case ["history"] | ["history", _]:
                return {"events": store.history(revision(rest[0]) if rest else 20)}
            case ["audit"] | ["audit", _]:
                return store.audit(expected=rest[0] if rest else None)
            case ["gc-plan"]:
                return store.audit(reprove=False)
            case ["add", rev, *pairs] if len(pairs) >= 2 and len(pairs) % 2 == 0:
                if len(set(pairs[::2])) != len(pairs) // 2:
                    raise Fault("duplicate", "binding")
                if pairs[1::2].count("-") > 1:
                    raise Fault("usage", expected="at most one stdin input")
                changes = {
                    name: parse(read(file))
                    for name, file in zip(pairs[::2], pairs[1::2], strict=True)
                }
                return store.publish(store.checkout(revision(rev)), changes, create=True).summary()
            case ["rename", rev, old, new]:
                return store.rename(store.checkout(revision(rev)), old, new).summary()
            case ["rollback", rev, target]:
                return store.restore(store.checkout(revision(rev)), revision(target)).summary()
            case ["revalidate", rev]:
                return store.restore(store.checkout(revision(rev))).summary()
            case _:
                raise Fault("usage", expected="store OP DB [ARGS]")
