"""Append-only, content-addressed scalar snapshots with transactional head changes."""

import hashlib
import json
import os
import sqlite3
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

from . import VERSION
from .core import Definition, Fault, digest
from .parse import identifier, parse
from .verify import verify, z

FORMAT = 1


@lru_cache(maxsize=1)
def policy():
    here = Path(__file__).parent
    files = {
        f: hashlib.sha256((here / f).read_bytes()).hexdigest()
        for f in ("core.py", "parse.py", "evaluate.py", "verify.py")
    }
    return digest(
        "publication-policy",
        [FORMAT, VERSION, files, z.get_version_string() if z else None, "proved"],
    )


def binding(name):
    if not isinstance(name, str) or not name or len(name) > 255 or name.count(".") >= 8:
        raise Fault("bad_name", "binding")
    for item in name.split("."):
        identifier(item, "binding")
    return name


def shard(name):
    return digest("name", binding(name))[:2]


def canonical(d):
    return [d.types, d.ret, [], d.pre.key(), d.post.key()]


def projection(d):
    return {"id": d.identity, "source": d.source()}


def checked(d):
    r = verify(d)
    if r["status"] != "proved":
        raise Fault("unverified", d.name, detail=r)
    return r["key"]


@dataclass(frozen=True)
class Snapshot:
    revision: int
    root: str
    tip: str
    policy: str
    buckets: object

    def summary(self):
        return {
            "revision": self.revision,
            "snapshot": self.root,
            "event": self.tip,
            "policy": self.policy,
            "current_policy": self.policy == policy(),
        }


class Store:
    def __init__(self, path, *, create=False):
        self.path = Path(path).absolute()
        if create:
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        self.db = sqlite3.connect(
            self.path.as_uri() + "?mode=rw", uri=True, timeout=3, isolation_level=None
        )
        try:
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("PRAGMA synchronous=FULL")
            if create:
                self.initialize()
            self.head()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def initialize(self):
        with self.transaction():
            self.db.execute(
                "CREATE TABLE blobs(key TEXT PRIMARY KEY,kind TEXT NOT NULL,body TEXT NOT NULL) WITHOUT ROWID"
            )
            self.db.execute(
                "CREATE TABLE history(rev INTEGER PRIMARY KEY,tip TEXT UNIQUE NOT NULL)"
            )
            self.db.execute(
                "CREATE TABLE head(id INTEGER PRIMARY KEY CHECK(id=1),rev INTEGER NOT NULL,tip TEXT NOT NULL)"
            )
            self.append(None, "init", {}, {})

    def put(self, kind, value):
        if not self.db.in_transaction:
            raise Fault("transaction_required")
        key = digest(kind, value)
        data = json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
        created = self.db.execute("INSERT OR IGNORE INTO blobs VALUES(?,?,?)", (key, kind, data))
        if not created.rowcount:
            row = self.db.execute("SELECT kind,body FROM blobs WHERE key=?", (key,)).fetchone()
            if row != (kind, data):
                raise Fault("corrupt_store", "blob")
        return key

    def get(self, kind, key):
        row = self.db.execute("SELECT kind,body FROM blobs WHERE key=?", (key,)).fetchone()
        if row is None or row[0] != kind:
            raise Fault("corrupt_store", kind)
        try:
            value = json.loads(row[1])
            if digest(kind, value) != key:
                raise Fault("corrupt_store", kind)
            return value
        except (ValueError, TypeError, RecursionError) as e:
            raise Fault("corrupt_store", kind) from e

    def save_definition(self, d):
        signature = self.put("interface", canonical(d))
        key = self.put("definition", [signature, d.body.key()])
        if key != d.identity:
            raise Fault("inconsistent", reason="identity")
        return self.put("projection", projection(d))

    def definition(self, key):
        value = self.get("projection", key)
        try:
            d = parse(value["source"])
        except (KeyError, TypeError, Fault) as e:
            raise Fault("corrupt_store", "source") from e
        if value != projection(d):
            raise Fault("corrupt_store", "projection")
        self.get("definition", d.identity)
        self.get("interface", d.interface)
        return d

    def event(self, rev):
        if type(rev) is not int or not 0 <= rev < 2**63:
            raise Fault("revision")
        row = self.db.execute("SELECT tip FROM history WHERE rev=?", (rev,)).fetchone()
        if row is None:
            raise Fault("revision", revision=rev)
        event = self.get("event", row[0])
        if event["revision"] != rev:
            raise Fault("corrupt_store", "event")
        return row[0], event

    def checkout(self, rev):
        tip, event = self.event(rev)
        content = self.get("snapshot", event["root"])
        if content["format"] != FORMAT:
            raise Fault("store_version")
        return Snapshot(
            rev, event["root"], tip, content["policy"], MappingProxyType(content["buckets"])
        )

    def head(self):
        row = self.db.execute(
            "SELECT rev,tip,(SELECT max(rev) FROM history) FROM head WHERE id=1"
        ).fetchone()
        if not row or row[0] != row[2]:
            raise Fault("corrupt_store", "head")
        base = self.checkout(row[0])
        if base.tip != row[1]:
            raise Fault("corrupt_store", "tip")
        return base

    def append(self, base, action, buckets, changes, *, target=None):
        root = self.put("snapshot", {"format": FORMAT, "policy": policy(), "buckets": buckets})
        rev = 0 if base is None else base.revision + 1
        entry = {
            "revision": rev,
            "parent": None if base is None else base.tip,
            "root": root,
            "action": action,
            "changes": changes,
            "target": target,
        }
        tip = self.put("event", entry)
        self.db.execute("INSERT INTO history VALUES(?,?)", (rev, tip))
        if base is None:
            self.db.execute("INSERT INTO head VALUES(1,?,?)", (rev, tip))
        else:
            writes = self.db.execute(
                "UPDATE head SET rev=?,tip=? WHERE id=1 AND rev=? AND tip=?",
                (rev, tip, base.revision, base.tip),
            )
            if writes.rowcount != 1:
                raise Fault("conflict", revision=base.revision)
        return self.checkout(rev)

    def bucket(self, snap, k):
        return self.get("bucket", snap.buckets[k]) if k in snap.buckets else {}

    def key(self, snap, name):
        return self.bucket(snap, shard(name)).get(name)

    def read(self, snap, name):
        ref = self.key(snap, name)
        if ref is None:
            raise Fault("unknown_binding", name)
        d = self.definition(ref)
        if d.name != name.split(".")[-1]:
            raise Fault("corrupt_store", "binding")
        return d

    def entries(self, snap):
        entries = {}
        for prefix in snap.buckets:
            for name, key in self.bucket(snap, prefix).items():
                if shard(name) != prefix:
                    raise Fault("corrupt_store", "shard")
                entries[name] = key
        return entries

    def validate_anchor(self, base):
        if base != self.checkout(base.revision):
            raise Fault("foreign_snapshot")
        if base.policy != policy():
            raise Fault("store_policy", hint="revalidate under the installed verifier")

    def current(self, base, reads, whole):
        self.validate_anchor(base)
        head = self.head()
        if base.tip == head.tip:
            return head
        if head.policy != base.policy or whole:
            raise Fault("conflict", revision=head.revision, reason="snapshot_changed")
        changed = {n for n in reads if self.key(base, n) != self.key(head, n)}
        # Refuse ABA for the transaction's read and write sets.
        for i in range(base.revision + 1, head.revision + 1):
            _, event = self.event(i)
            if event["action"] in ("rollback", "revalidate"):
                raise Fault("conflict", revision=head.revision, reason="root_changed")
            changed.update(reads.intersection(event["changes"]))
        if changed:
            raise Fault("conflict", revision=head.revision, bindings=sorted(changed))
        return head

    def publish(self, base, changes, *, reads=(), whole=False, create=False):
        """Install new owner definitions or verified body-only edits, never a mixture."""
        if not changes:
            raise Fault("no_change")
        proofs = {}
        for name, d in changes.items():
            binding(name)
            if (
                not isinstance(d, Definition)
                or d.name != name.split(".")[-1]
                or parse(d.source()) != d
            ):
                raise Fault("invalid_definition", name)
            ref = self.key(base, name)
            if create:
                if ref is not None:
                    raise Fault("duplicate", name)
            else:
                before = self.read(base, name)
                if (before.interface, before.params) != (d.interface, d.params):
                    raise Fault("interface_change", name)
                if d.identity == before.identity:
                    raise Fault("no_change", name)
            if d.identity not in proofs:
                proofs[d.identity] = checked(d)
        with self.transaction():
            head = self.current(base, set(reads) | set(changes), whole)
            updates = {n: (self.save_definition(d), proofs[d.identity]) for n, d in changes.items()}
            return self.update(head, "add" if create else "edit", updates)

    def update(self, head, action, updates):
        buckets = dict(head.buckets)
        grouped = defaultdict(list)
        for name in sorted(updates):
            grouped[shard(name)].append(name)
        changes = {}
        for k, names in grouped.items():
            items = self.bucket(head, k)
            for name in names:
                after, proof = updates[name]
                before = items.get(name)
                changes[name] = {"before": before, "after": after, "proof": proof}
                if after is None:
                    del items[name]
                else:
                    items[name] = after
            if items:
                buckets[k] = self.put("bucket", items)
            else:
                del buckets[k]
        return self.append(head, action, buckets, changes)

    def rename(self, base, old, new):
        binding(new)
        d = replace(self.read(base, old), name=new.split(".")[-1])
        if self.key(base, new):
            raise Fault("duplicate", new)
        proof = checked(d)
        with self.transaction():
            head = self.current(base, {old, new}, False)
            return self.update(
                head, "rename", {old: (None, None), new: (self.save_definition(d), proof)}
            )

    def restore(self, base, rev=None):
        target = self.checkout(rev) if rev is not None else base
        proofs = {}
        for key in self.entries(target).values():
            d = self.definition(key)
            if d.identity not in proofs:
                proofs[d.identity] = checked(d)
        with self.transaction():
            head = self.head()
            if head != base or target != self.checkout(target.revision):
                raise Fault("conflict", revision=head.revision)
            return self.append(
                head,
                "rollback" if rev is not None else "revalidate",
                dict(target.buckets),
                {},
                target=target.revision,
            )

    def history(self, limit=20):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise Fault("limit", resource="events")
        last = self.head().revision
        return [
            {**event, "event": tip}
            for tip, event in (self.event(rev) for rev in range(last, max(-1, last - limit), -1))
        ]

    def audit(self, *, reprove=True, expected=None):
        """Trace every retained root, check change records and count unreachable blobs."""
        self.db.execute("BEGIN")
        try:
            head = self.head()
            if expected is not None and head.tip != expected:
                raise Fault("conflict", reason="unexpected_tip")
            visited = set()
            previous = {}
            parent = None
            tested = set()
            for rev in range(head.revision + 1):
                tip, event = self.event(rev)
                if event["parent"] != parent:
                    raise Fault("corrupt_store", "event_parent")
                parent = tip
                snap = self.checkout(rev)
                visited.update([tip, snap.root, *snap.buckets.values()])
                entries = self.entries(snap)
                for name, key in entries.items():
                    if key not in visited:
                        d = self.definition(key)
                        if d.name != name.split(".")[-1]:
                            raise Fault("corrupt_store", "binding")
                        visited.update([key, d.identity, d.interface])
                        if reprove and d.identity not in tested:
                            checked(d)
                            tested.add(d.identity)
                action = event["action"]
                if action == "init":
                    if rev != 0 or entries or event["changes"]:
                        raise Fault("corrupt_store", "genesis")
                elif action in ("rollback", "revalidate"):
                    target = event["target"]
                    if (
                        not 0 <= target < rev
                        or event["changes"]
                        or self.checkout(target).buckets != snap.buckets
                    ):
                        raise Fault("corrupt_store", "restore")
                elif action in ("add", "edit", "rename"):
                    diff = {
                        k
                        for k in previous.keys() | entries.keys()
                        if previous.get(k) != entries.get(k)
                    }
                    if not diff or diff != set(event["changes"]):
                        raise Fault("corrupt_store", "changes")
                    for name, change in event["changes"].items():
                        if change["before"] != previous.get(name) or change["after"] != entries.get(
                            name
                        ):
                            raise Fault("corrupt_store", "change")
                        if action == "edit":
                            a, b = (
                                self.definition(change["before"]),
                                self.definition(change["after"]),
                            )
                            if (a.interface, a.params) != (b.interface, b.params):
                                raise Fault("corrupt_store", "interface")
                        if action == "add" and change["before"] is not None:
                            raise Fault("corrupt_store", "redefinition")
                        if change["after"] is not None and not change["proof"]:
                            raise Fault("corrupt_store", "proof")
                    if action == "rename":
                        old = [v["before"] for v in event["changes"].values() if v["before"]]
                        new = [v["after"] for v in event["changes"].values() if v["after"]]
                        if (
                            len(old) != 1
                            or len(new) != 1
                            or self.definition(old[0]).identity != self.definition(new[0]).identity
                        ):
                            raise Fault("corrupt_store", "rename")
                else:
                    raise Fault("corrupt_store", "action")
                previous = entries
            total = self.db.execute("SELECT count(*) FROM blobs").fetchone()[0]
            return {
                **head.summary(),
                "status": "audited",
                "events": head.revision + 1,
                "bindings": len(previous),
                "reproved": len(tested),
                "reachable": len(visited),
                "unreachable": total - len(visited),
                "deleted": 0,
            }
        finally:
            self.db.execute("ROLLBACK")
