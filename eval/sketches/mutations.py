"""Handwritten near misses. Keep the same library and pass the type checker."""

ALTERNATIVES = {
    # Swap a rule's input, drop one exception, or move a calculation across a clamp.
    "empties": (
        "api.combine(api.refund(api.remove(count, cracked)), api.only(api.trays(count), member))",
        "api.remove(api.refund(count), cracked)",
    ),
    "fares": (
        "api.pick(youth, api.child(api.lower(fare, api.room(paid))), api.lower(fare, api.room(paid)))",
        "api.transfer(api.lower(fare, api.room(api.pick(youth, api.child(paid), paid))))",
    ),
    "extension": (
        "api.unless(api.either(api.closing(days), grace), api.team(seats))",
        "api.either(api.both(api.small(seats), api.closing(days)), api.both(grace, api.closing(days)))",
    ),
    "reorder": (
        "api.unless(api.above(target, api.remove(onhand, held)), inbound)",
        "api.either(api.low(onhand), api.unless(api.above(api.safety(target), onhand), inbound))",
    ),
    "circulation": (
        "api.wait(today, api.pick(holiday, api.tomorrow(api.weekday(stop)), api.weekday(stop)))",
        "api.strict(api.wait(today, stop))",
    ),
    "handoff": (
        "api.remove(api.floor_five(api.pick(remote, api.setup(scheduled), scheduled)), late)",
        "api.pick(remote, api.remove(scheduled, late), api.guarantee(api.remove(scheduled, late)))",
    ),
    "packing": (
        "api.combine(warmup, api.service(api.first(api.batches(jobs))))",
        "api.pick(express, api.batches(jobs), api.combine(warmup, api.service(api.batches(jobs))))",
    ),
    "slots": (
        "api.both(api.short(start, finish), api.either(api.above(start, until), staff))",
        "api.both(api.same(start, until), api.either(api.short(start, finish), staff))",
    ),
    "channel": (
        "api.shade(api.quantize(api.pick(negative, api.invert(pixel), pixel)), ink)",
        "api.stretch(api.shade(api.pick(negative, api.invert(pixel), pixel), ink))",
    ),
    "flags": (
        "api.unless(api.same(api.shared(status, mask), mask), local)",
        "api.unless(api.present(api.shared(status, mask)), api.unless(api.marked(status), local))",
    ),
    "samples": (
        "api.remove(api.boost(api.pick(rising, api.remove(current, previous), api.gap(current, previous))), margin)",
        "api.higher(api.step(api.gap(previous, current)), margin)",
    ),
    "framing": (
        "api.header(api.align(api.combine(payload, api.pick(compact, api.pairs(notes), notes))))",
        "api.header(api.align(api.combine(payload, notes)))",
    ),
    "entryage": (
        "api.either(api.unless(api.expired(age, lifetime), api.either(pinned, dirty)), api.stale(age))",
        "api.unless(api.either(api.unless(api.expired(age, lifetime), dirty), api.above(age, api.extended(lifetime))), pinned)",
    ),
    "rack": (
        "api.limit(api.pick(closed, stock, api.combine(api.remove(stock, outgoing), incoming)))",
        "api.remove(api.limit(api.combine(stock, incoming)), api.only(outgoing, closed))",
    ),
    "scrubber": (
        "api.keyframe(api.pick(paused, frame, api.pick(backward, api.retreat(frame, skip), api.advance(frame, skip))))",
        "api.pick(backward, api.retreat(frame, skip), api.advance(frame, api.single(skip)))",
    ),
    "bookmark": (
        "api.pick(preview, saved, api.lower(last, api.higher(saved, api.next_page(page))))",
        "api.pick(api.above(page, last), saved, api.previous(page))",
    ),
    "caption": (
        "api.pair(api.lower(length, api.remove(width, api.only(prefix, detailed))))",
        "api.lower(length, api.dots(width))",
    ),
    "thumbnails": (
        "api.pick(dense, api.compact(total), api.regular(api.remove(total, hidden)))",
        "api.page(api.regular(api.remove(api.reserve(total), hidden)))",
    ),
    "byline": (
        "api.either(featured, api.both(api.helpful(rating), api.unless(api.author(posts), guest)))",
        "api.unless(api.either(featured, api.both(api.published(posts), api.helpful(rating))), guest)",
    ),
    "anchor": (
        "api.pick(follow, api.center(api.lower(end, focus)), api.page(api.lower(end, top)))",
        "api.lower(end, api.higher(api.center(focus), api.lower(top, focus)))",
    ),
}
