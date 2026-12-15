"""Independent application oracles. No compiler, interpreter, verifier or model imports."""

import random
from collections import defaultdict
from dataclasses import dataclass

MAX = 2**32 - 1
APPS = ("totals", "kv", "alerts")


def line(*fields):
    return b"\t".join(v if isinstance(v, bytes) else str(v).encode() for v in fields) + b"\n"


@dataclass
class Entry:
    time: int = 0
    revision: int = 0
    serial: int = 0
    command: tuple = ()
    payload: int | None = None
    expires: int = 0


class Map:
    def __init__(self):
        self.items = defaultdict(Entry)

    def send(self, op, key, seq, value, expect, now, until):
        if (
            op > 3
            or (op == 0 and any([seq, value, expect, until]))
            or (op != 0 and not seq)
            or (op == 1 and expect != 0)
            or (op == 2 and any([value, expect, until]))
        ):
            return b"!requires\n"
        if key >= 4096:
            return b"!bounds\n"
        row = self.items[key]
        rev = row.revision
        if row.time > now:
            return line(6, rev, 0)
        row.time = now
        if row.expires and now >= row.expires:
            row.payload = None
        if op == 0:
            return line(int(row.payload is None), rev, row.payload or 0)
        message = op, seq, value, expect, until
        if row.serial >= seq:
            return line(0 if row.command == message else 3, rev, 0)
        if 0 < until <= now:
            return line(5, rev, 0)
        if op in (2, 3) and row.payload is None:
            return line(1, rev, 0)
        if op == 3 and rev != expect:
            return line(2, rev, 0)
        row.payload = None if op == 2 else value
        row.serial = seq
        row.expires = until
        row.revision += 1
        row.command = message
        return line(0, row.revision, 0)


@dataclass
class Job:
    end: int
    next_at: int
    attempts: int = 0
    leased: bool = False
    sent: bool = False

    def state(self, now):
        if self.sent:
            return 3
        if now >= self.end:
            return 4
        return 2 if self.leased else 1


class Planner:
    def __init__(self):
        self.time = defaultdict(int)
        self.subscriptions = {}
        self.jobs = {}

    def send(self, op, account, topic, province, selection, generation, attempt, now, until):
        if (
            op > 6
            or account >= 256
            or topic >= 128
            or province >= 32
            or not generation
            or (op < 2 and bool(selection) != (op == 0))
        ):
            return b"!requires\n"
        epoch, areas = self.subscriptions.get(account, (0, set()))
        if now < self.time[account]:
            return line(7, epoch, 0, 0)
        self.time[account] = now
        if op in (0, 1):
            replacement = {i for i in range(32) if selection & 2**i}
            if generation < epoch or (generation == epoch and replacement != areas):
                return line(1, epoch, 0, 0)
            self.subscriptions[account] = (generation, replacement)
            return line(0, generation, 0, 0)
        if generation != epoch or not areas:
            return line(1, epoch, 0, 0)
        key = account, generation, topic
        job = self.jobs.get(key)

        def result(code):
            if job is None:
                return line(code, epoch, 0, 0)
            return line(code, epoch, job.state(now), job.attempts)

        if op == 2:
            if job:
                return result(2)
            if province not in areas or until <= now:
                return result(3)
            job = Job(until, now)
            self.jobs[key] = job
            return result(0)
        if op == 6:
            return result(0)
        if not job or now >= job.end or job.sent:
            return result(3)
        if op != 4:
            if job.attempts == 6:
                return result(6)
            if not now < until < job.end:
                return result(4)
        if op == 3:
            if now < job.next_at:
                return result(5)
            job.leased = True
            job.attempts += 1
            job.next_at = until
        elif job.leased and job.next_at > now and job.attempts == attempt:
            if op == 4:
                job.sent = True
            else:
                job.leased = False
                job.next_at = until
        else:
            return result(5)
        return result(0)


class Totals:
    def __init__(self):
        self.buckets = defaultdict(lambda: (0, 0, 0))

    def send(self, key, value, label):
        try:
            n = len(label.decode("utf-8"))
        except UnicodeDecodeError:
            return b"!text\n"
        if len(label) > 96 or any(c in label for c in (0, 9, 13)):
            return b"!text\n"
        if n == 0:
            return b"!requires\n"
        if key >= 4096:
            return b"!bounds\n"
        total, count, peak = self.buckets[key]
        fail = total + value > MAX or count == MAX
        if not fail:
            self.buckets[key] = (total + value, count + 1, max(peak, value))
        return line(int(fail), *self.buckets[key], n)


ORACLES = {"totals": Totals, "kv": Map, "alerts": Planner}


def total_events():
    for value, raw in (
        (MAX, b"z"),
        (1, b"too many"),
        (0, b"max"),
        (8, b"\\"),
        (0, b"\xed\xa0\x80"),
        (7, b"hello\tthere"),
        (0, b""),
        (1, b"ab\r"),
    ):
        yield (0, value, raw)
    yield (4096, 7, b"x")
    yield (4095, 2, "🍊é".encode())
    yield (4095, 8, b"x" * 96)
    yield (4095, 9, b"x" * 97)


def map_events():
    yield (0, 1, 0, 0, 0, 0, 0)
    yield (1, 1, 2, 42, 0, 3, 7)
    yield (1, 1, 2, 42, 0, 4, 7)
    yield (1, 1, 2, 46, 0, 4, 7)
    yield (3, 1, 3, 43, 9, 5, 0)
    yield (0, 1, 0, 0, 0, 6, 0)
    yield (0, 1, 0, 0, 0, 7, 0)
    yield (0, 1, 0, 0, 0, 5, 0)
    yield (1, 1, 2, 42, 0, 9, 7)
    yield (1, 1, 3, 44, 0, 9, 9)
    yield (2, 1, 4, 0, 0, 10, 0)
    yield (1, 1, 4, 0, 0, 11, 0)
    yield (3, 1, 5, 90, 2, 12, 0)
    yield (2, 1, 6, 0, 0, 12, 0)
    yield (2, 1, 6, 0, 0, 13, 0)
    yield (1, 1, 4, 1, 0, 13, 0)
    yield (0, 1, 0, 0, 0, 13, 0)
    yield (1, 4095, MAX, MAX, 0, MAX, 0)
    yield (0, 4095, 0, 0, 0, MAX, 0)
    yield (0, 4096, 0, 0, 0, 0, 0)
    yield (4, 1, 0, 0, 0, 0, 0)


def alert_events():
    # A single subscription spans two provinces including the highest bit.
    def event(op, now, until=0, attempt=0, province=0, mask=0, generation=1, topic=127):
        return op, 255, topic, province, mask, generation, attempt, now, until

    yield event(0, 1, mask=1 + 2**31)
    yield event(0, 2, mask=1 + 2**31)
    yield event(0, 2, mask=7)
    yield event(2, 3, 70, province=1)
    yield event(2, 3, 70, province=31)
    yield event(2, 4, 70, province=0)
    yield event(3, 5, 70)
    yield event(3, 6, 15)
    yield event(3, 7, 10)
    yield event(5, 7, 12, 1)
    yield event(3, 11, 20)
    yield event(3, 12, 20)
    yield event(4, 13, 0, 1)
    yield event(4, 13, 0, 2)
    yield event(6, 14)
    yield event(2, 13, 90)
    yield event(2, 15, 20, topic=126)
    yield event(6, 20, topic=126)
    yield event(2, 22, 80, topic=125)
    yield event(3, 23, 25, topic=125)
    yield event(1, 24, generation=2)
    yield event(4, 24, 0, 1, topic=125)
    yield event(0, 25, mask=1, generation=3)
    yield event(6, 26, generation=3)
    yield event(2, 27, 90, generation=3)
    for t in range(28, 35):
        yield event(3, t, t + 1, generation=3)
    yield event(6, 36, generation=3)
    yield event(6, 36, generation=3, province=32)


EDGES = {"totals": total_events, "kv": map_events, "alerts": alert_events}


def random_events(app, n, seed):
    rng = random.Random(seed)
    choose = rng.choice
    for i in range(n):
        if app == "totals":
            yield (
                rng.randrange(4096),
                choose([rng.randrange(2000), MAX, 0, 1]),
                choose([b"abc", b"x" * 96, "café".encode(), "🌊".encode(), b"", b"\x80"]),
            )
        elif app == "kv":
            op = choose([0, 0, 1, 1, 1, 2, 3])
            key = rng.randrange(24)
            seq = i + 1 if op else 0
            value = rng.getrandbits(32) if op in (1, 3) else 0
            expect = rng.randrange(6) if op == 3 else 0
            until = choose([0, i + 3, i + 40, i]) if op in (1, 3) else 0
            yield op, key, seq, value, expect, i, until
        elif app == "alerts":
            epoch = 1 + i // 100
            op = choose([0, 2, 2, 3, 3, 4, 5, 6, 6])
            yield (
                op,
                rng.randrange(4),
                rng.randrange(6),
                rng.randrange(5),
                31 if not op else 0,
                epoch,
                choose([0, 1, 2, 3]),
                i,
                i + (100 if op == 2 else 6),
            )
        else:
            raise ValueError(app)


def cases(app, n=0, seed=61043):
    from itertools import chain

    oracle = ORACLES[app]()
    yield b"\n", b"!frame\n"
    yield b"2\t0\t0\n", b"!schema\n"
    for event in chain(EDGES[app](), random_events(app, n, seed)):
        yield line(1, *event), oracle.send(*event)
    yield b"1\t0", b"!frame\n"
