"""Independent application models for 020. Never import these in the inference worker.

Version zero describes the starting point. Versions one through four each
change the original behavior independently. Return a code and the entire row.
"""


def credits(v, e, s):
    op, amount, trusted = e
    remaining, locked = s
    if op in [2, 3]:
        return 0, (remaining, op == 2)
    if locked:
        exception = (op == 0 and v == 1) or (op == 1 and v == 2 and trusted)
        if not exception:
            return 1, s
    if op == 0:
        total = remaining + amount
        if total > 6 or (v == 4 and not trusted and amount >= 4):
            return 2, s
        return 0, (total, locked)
    rest = remaining - amount
    reserve = int(v == 3 and not trusted and bool(amount))
    return (3, s) if rest < reserve else (0, (rest, locked))


def burst(v, e, s):
    op, amount, urgent = e
    used, failures = s
    if op == 1:
        if v == 3 and urgent:
            return 0, (0, 0)
        return 0, (max(0, used - amount), failures)
    if op == 2:
        return 0, (0, 0)
    threshold = 3 + int(v == 1) - int(v == 4 and not urgent)
    if failures >= threshold:
        return 2, s
    total = used + amount
    cap = 6 if v == 2 and not urgent else 7
    if total > cap:
        return 1, (used, failures + 1)
    return 0, (total, failures)


def packet(v, e, s):
    op, count, last = e
    n, active, marked = s
    if op == 0:
        return 0, (0, True, False)
    if op == 3:
        if v == 3 and not active:
            return 1, s
        return 0, (0, False, False)
    if not active:
        return 1, s
    if op == 2:
        allowed = marked or (v == 2 and n == 8)
        return (0, (n, False, marked)) if allowed else (4, s)
    if marked or (not count and not (v == 1 and last)):
        return 2, s
    cap = 7 if v == 4 and not last else 8
    return (3, s) if n + count > cap else (0, (n + count, active, last))


def sequence(v, e, s):
    op, number, tolerant = e
    cursor, checkpoint = s
    if op == 1:
        return 0, (cursor, cursor)
    if op == 2:
        upper = 7 if v == 3 and tolerant else cursor
        return (0, (number, checkpoint)) if checkpoint <= number <= upper else (4, s)
    delta = number - cursor
    if delta < 0:
        return (1 if v == 4 and number == checkpoint else 2), s
    if delta == 0:
        return (0 if v == 1 and tolerant else 1), s
    width = 2 if tolerant and v == 2 else 1
    return (0, (number, checkpoint)) if delta <= width else (3, s)


def review(v, e, s):
    op, draft, internal = e
    revision, votes, published = s
    if op == 3:
        if v == 3 and not published:
            return 2, s
        return 0, (revision, votes, False)
    if published:
        return 1, s
    if op == 0:
        ok = draft > revision or (draft == revision and draft != 0 and v == 2)
        return (0, (draft, 0, False)) if ok else (2, s)
    if revision == 0 or draft != revision:
        return 2, s
    if op == 1:
        next_vote = votes + 1
        limit = 2 if v == 4 else 3
        return (3, s) if next_vote > limit else (0, (revision, next_vote, False))
    minimum = 1 if v == 1 and internal else 2
    return (0, (revision, votes, True)) if votes >= minimum else (4, s)


def practice(v, e, s):
    op, score, guided = e
    best, viewed, passed = s
    if op == 3:
        if v == 3 and passed and not guided:
            return 1, s
        return 0, (0, False, False)
    if op == 1 and v == 4 and guided:
        return 0, (0, False, False)
    if passed:
        return 1, s
    if op == 0:
        return 0, (best if best >= score else score, viewed, False)
    if op == 1:
        if viewed and not (v == 2 and guided):
            return 2, s
        return 0, (best, True, False)
    required = 8 if v == 1 and viewed else 6
    return (0, (best, viewed, True)) if best >= required else (3, s)


def seats(v, e, s):
    op, group, member = e
    booked, queue = s
    if op == 0:
        new = booked + group
        if new > 5 or (v == 1 and queue and not member):
            return 1, s
        return 0, (new, queue)
    if op == 1:
        rest = booked - group
        if (
            rest < 0
            or (v == 3 and group == 0)
            or (v == 4 and not member and booked > 0 and rest == 0)
        ):
            return 2, s
        return 0, (rest, queue)
    if op == 2:
        capacity = 2 if v == 2 and not member else 3
        return (0, (booked, queue + 1)) if queue < capacity else (3, s)
    if queue == 0:
        return 4, s
    return (1, s) if booked == 5 else (0, (booked + 1, queue - 1))


def carton(v, e, s):
    op, mass, fast = e
    weight, pieces, closed = s
    if op == 3:
        return 0, (0, 0, False)
    if op == 2:
        can_ship = closed or (v == 1 and fast and pieces > 0)
        return (0, (0, 0, False)) if can_ship else (4, s)
    if op == 1:
        if closed:
            return (0 if v == 4 and pieces > 0 else 1), s
        if pieces == 0 and not (v == 2 and fast):
            return 3, s
        return 0, (weight, pieces, True)
    if closed:
        return 1, s
    capacity = 3 if fast and v == 3 else 4
    if pieces + 1 > capacity or weight + mass > 9:
        return 2, s
    return 0, (weight + mass, pieces + 1, False)


def auction(v, e, s):
    op, amount, preferred = e
    high, incumbent, closed = s
    if op == 2:
        if not closed or (preferred and v == 3):
            return 0, (0, False, closed)
        return 1, s
    if closed:
        return 1, s
    if op == 1:
        allowed = high != 0 or (v == 2 and preferred)
        return (0, (high, incumbent, True)) if allowed else (4, s)
    if amount == high and not (v == 1 and amount and preferred and not incumbent):
        return 2, s
    floor = 3 if high == 0 and v == 4 else high
    if amount < floor:
        return 3, s
    return 0, (amount, preferred, False)


def rotation(v, e, s):
    op, new, backup = e
    rank, has, started = s
    if op == 3:
        return 0, s
    if op == 2:
        if v == 3 and started and backup:
            return 2, s
        return 0, (0, False, False)
    if op == 1:
        if started:
            return (0 if v == 4 else 2), s
        return (0, (rank, True, True)) if has else (1, s)
    if started:
        return 2, s
    wins = new < rank or (v == 1 and new == rank)
    if has and (not wins or (backup and v == 2)):
        return 3, s
    return 0, (new, True, False)


ORACLES = {
    f.__name__: f
    for f in (credits, burst, packet, sequence, review, practice, seats, carton, auction, rotation)
}
