"""Direct models of requested outcomes. Keep these out of model context."""


def clip(v, e, s):
    op, n, loop = e
    here, end = s
    if op == 0:
        last = end - int(v == 1 and loop and end != 0)
        return (0, (n, end)) if n in range(last + 1) else (1, s)
    if op == 1:
        return 0, (0, n)
    if op == 2:
        if here == 0:
            return (0, (0, 0)) if v == 2 and loop else (2, s)
        if v == 3 and end == here:
            return 2, s
        return 0, (here, here)
    if loop and here + (v == 4) >= end:
        return 4, (0, end)
    if here < end:
        return 0, (here + 1, end)
    return 3, s


def palette(v, e, s):
    op, requested, force = e
    active, saved, dirty = s
    if op == 0:
        if active == requested and not (v == 4 and force):
            return 2, s
        can_paint = force or not dirty or (v == 3 and requested == saved)
        return (0, (requested, saved, True)) if can_paint else (3, s)
    if op == 3:
        if v == 2 and saved == active:
            return 1, s
        return 0, (saved, active, True)
    if not dirty and not (v == 1 and op == 2 and force):
        return 1, s
    color = saved if op == 2 else active
    return 0, (color, color, False)


def studio(v, e, s):
    command, requested, lead = e
    end, in_room = s
    if command == 0:
        extend = v == 1 and lead and not in_room and end < requested
        if end and not extend:
            return 1, s
        return (0, (requested, False)) if requested else (2, s)
    if command == 2:
        if in_room and not lead:
            return 1, s
        return (2, s) if v == 2 and not end else (0, (0, False))
    visit = command == 1
    last = end - int(v == 3 and visit and not lead)
    if not end or requested > last:
        return 3, s
    if not visit:
        return (4 if in_room else 5), s
    if in_room and (v != 4 or not lead):
        return 4, s
    return 0, (end, True)


def roster(v, e, s):
    shift, duration, covered = e
    run, last_late = s
    if shift >= 2:
        minimum = 2 + int(v == 1 and last_late) - int(v == 2 and covered)
        return (1, s) if shift == 2 and duration < minimum else (0, (0, False))
    late = shift == 1
    needs_rest = v == 3 if late else not covered
    if last_late and needs_rest:
        return 2, s
    ceiling = 4 if late and not covered and v == 4 else 5
    return (0, (run + 1, late)) if run < ceiling else (3, s)


def shelf(v, e, s):
    action, n, librarian = e
    out, total = s
    if action == 3:
        return (1, s) if out or (v == 4 and total == 0) else (0, (0, 0))
    if action == 0:
        minimum = total if v == 3 and not librarian else out
        return (0, (out, n)) if n >= minimum else (1, s)
    if not n and not (v == 2 and action == 2 and librarian):
        return 2, s
    if action == 2:
        remaining = out - n
        return (0, (remaining, total)) if remaining >= 0 else (4, s)
    new = out + n
    reserve = int(v == 1 and not librarian)
    return (3, s) if new + reserve > total else (0, (new, total))


def recording(v, e, s):
    command, tag, allowed = e
    old, closed, on_show = s
    if command == 3:
        return 0, (old, False, on_show)
    if closed and (not allowed or (v, command) not in ((1, 0), (4, 2))):
        return 1, s
    if command == 2:
        return 0, (old, True, False)
    if command == 1:
        if old == 0 and not (v == 3 and allowed):
            return 2, s
        return (3, s) if on_show else (0, (old, closed, True))
    limited = not tag or (v == 2 and old != tag)
    return (4, s) if limited and on_show and not allowed else (0, (tag, closed, on_show))


def pages(v, e, s):
    size, title, explicit = e
    n, waiting = s
    if size == 0 and not (v == 4 and explicit):
        return 2, s
    spare = 6 - n - size
    if waiting:
        refuse = spare < 0
        if explicit and v in (1, 2):
            refuse = v == 1
        if refuse:
            return 3, s
    force_title = v == 3 and n != 0 and title and not spare
    if force_title or explicit or spare < 0:
        return 1, (size, title)
    return 0, (n + size, title)


def samples(v, e, s):
    x, limit, clear = e
    previous, seen = s
    if seen and not clear and not (v == 2 and not x):
        delta = x - previous
        if delta == 0 and (v != 3 or limit):
            return 1, s
        if delta < -int(v == 1 and limit):
            return 3, s
        if limit and delta > (1 if v == 4 and previous >= 5 else 2):
            return 2, s
    return 0, (x, True)


def rally(v, e, s):
    home_won, replay, restart = e
    first, second = s
    gap = abs(first - second)
    if restart and (v != 2 or gap != 0):
        return 3, (0, 0)
    if v == 3 and replay:
        return 2, s
    if 4 in s or (v == 1 and gap >= 3):
        return 1, s
    if replay and (v != 4 or s != (3, 3)):
        return 2, s
    return 0, (first + int(home_won), second + int(not home_won))


def trail(v, e, s):
    advance, save, go_back = e
    start, saved = s
    moved = start > saved
    if save and not (v == 1 and moved and go_back):
        return 1, (start, start)
    if go_back and (v != 2 or moved):
        return 2, (saved, saved)
    if not advance:
        return (2, (saved, saved)) if moved and v == 3 else (4, s)
    capacity = min(7, saved + 4) if v == 4 else 7
    end = start + advance
    return (3, s) if end > capacity else (0, (end, saved))
