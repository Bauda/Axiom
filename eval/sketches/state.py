"""State transitions for a cache, rack inventory, playback and reader progress."""

from ..rewire.corpus import Api, App, Change
from .catalog import ADD, BOTH, EITHER, MAX, MIN, MORE, ONLY, PICK, SAME, SUB, UNLESS, ZERO

CACHE = App(
    "entryage",
    "state",
    "Should the cache evict an entry? Age counts ticks since use. Lifetime is the configured maximum age. Pinned requests protection, and dirty means the entry has unsaved changes.",
    {"age": 20, "lifetime": 12, "pinned": None, "dirty": None},
    "bool",
    (
        Api(
            "expired",
            "age lifetime",
            "age has reached or exceeded lifetime",
            "ge age lifetime",
            "age>=lifetime",
            "age>=lifetime",
            "bool",
        ),
        Api("stale", "age", "age exceeds fifteen ticks", "gt age 15", "age>15", "age>15", "bool"),
        Api(
            "extended",
            "lifetime",
            "five extra ticks, saturating",
            "if gt lifetime 250 255 add lifetime 5",
            "min(255,lifetime+5)",
            "lifetime.saturating_add(5)",
        ),
        BOTH,
        EITHER,
        UNLESS,
        MORE,
    ),
    Change(
        "Evict expired entries unless pinned.",
        "api.unless(api.expired(age, lifetime), pinned)",
        lambda a, limit, p, d: a >= limit and not p,
    ),
    (
        Change(
            "Never evict dirty entries. Otherwise keep the existing policy, except that a stale entry loses pin protection.",
            "api.unless(api.either(api.unless(api.expired(age, lifetime), pinned), api.stale(age)), dirty)",
            lambda a, limit, p, d: not d and a >= limit and (a > 15 or not p),
        ),
        Change(
            "Keep pins absolute. Evict a clean entry at expiry but allow dirty entries another five ticks before eviction.",
            "api.unless(api.either(api.unless(api.expired(age, lifetime), dirty), api.expired(age, api.extended(lifetime))), pinned)",
            lambda a, limit, p, d: not p and a >= limit + 5 * d,
        ),
    ),
)
RACK = App(
    "rack",
    "state",
    "Update the number of bins on a picking rack. Stock is the previous count, incoming and outgoing are scheduled movements. Closed means outbound picking is suspended.",
    {"stock": 12, "incoming": 6, "outgoing": 6, "closed": None},
    "u8",
    (
        Api(
            "limit",
            "x",
            "clip to the rack capacity of twelve bins",
            "min x 12",
            "min(x,12)",
            "x.min(12)",
        ),
        Api(
            "rest",
            "x",
            "bins above twelve",
            "if gt x 12 sub x 12 0",
            "max(0,x-12)",
            "x.saturating_sub(12)",
        ),
        ADD,
        SUB,
        ONLY,
        PICK,
        MIN,
    ),
    Change(
        "Add deliveries, remove outbound bins down to zero, then clip to capacity. Ignore the closed flag.",
        "api.limit(api.remove(api.combine(stock, incoming), outgoing))",
        lambda s, i, o, c: min(12, max(0, s + i - o)),
    ),
    (
        Change(
            "Ship from existing stock first, cancelling unmet demand. Skip shipping entirely when closed. Accept deliveries last up to capacity.",
            "api.limit(api.combine(api.pick(closed, stock, api.remove(stock, outgoing)), incoming))",
            lambda s, i, o, c: min(12, i + max(0, s - (0 if c else o))),
        ),
        Change(
            "Receive before shipping, discard overflow immediately, then ship down to zero. Perform both movements even when closed.",
            "api.remove(api.limit(api.combine(stock, incoming)), outgoing)",
            lambda s, i, o, c: max(0, min(s + i - o, 12 - o)),
        ),
    ),
)
PLAY = App(
    "scrubber",
    "state",
    "Compute a player's next frame on a 16-frame loop. Frame is the current index from zero. Skip is the requested distance. Backward means a reverse step. Paused normally prevents movement.",
    {"frame": 15, "skip": 7, "backward": None, "paused": None},
    "u8",
    (
        Api(
            "advance",
            "frame skip",
            "move forward, wrapping modulo sixteen",
            "band add band frame 15 band skip 15 15",
            "(frame+skip)%16",
            "((frame&15)+(skip&15))&15",
        ),
        Api(
            "retreat",
            "frame skip",
            "move backward, wrapping modulo sixteen",
            "band sub add band frame 15 16 band skip 15 15",
            "(frame-skip)%16",
            "((frame&15)+16-(skip&15))&15",
        ),
        Api(
            "keyframe",
            "frame",
            "last key frame at or before frame, every fourth frame",
            "band frame 252",
            "frame//4*4",
            "frame&252",
        ),
        Api(
            "single",
            "skip",
            "replace a zero distance by one",
            "max skip 1",
            "max(1,skip)",
            "skip.max(1)",
        ),
        ONLY,
        PICK,
        SUB,
    ),
    Change(
        "Advance unless paused. Ignore the backward flag.",
        "api.pick(paused, frame, api.advance(frame, skip))",
        lambda f, s, b, p: (f + s * (not p)) % 16,
    ),
    (
        Change(
            "Respect both direction and pause. Move by the requested distance, then snap down to a key frame. A pause must preserve the exact original frame.",
            "api.pick(paused, frame, api.keyframe(api.pick(backward, api.retreat(frame, skip), api.advance(frame, skip))))",
            lambda f, s, b, p: f if p else ((f + s * (1 - 2 * b)) % 16) // 4 * 4,
        ),
        Change(
            "Step even while paused. Move at least one frame in the requested direction, wrapping either way. No key frame snapping.",
            "api.pick(backward, api.retreat(frame, api.single(skip)), api.advance(frame, api.single(skip)))",
            lambda f, s, b, p: (f + (s or 1) * (-1 if b else 1)) % 16,
        ),
    ),
)
READ = App(
    "bookmark",
    "state",
    "Update the saved page of a document. Saved is the previous bookmark. Page is the open page and last is the last available page. All are zero based. Preview marks temporary browsing. A document may shrink.",
    {"saved": 12, "page": 12, "last": 12, "preview": None},
    "u8",
    (
        Api(
            "next_page",
            "page",
            "one page forward, capped at 255",
            "if eq page 255 255 add page 1",
            "min(page+1,255)",
            "page.saturating_add(1)",
        ),
        Api(
            "previous",
            "page",
            "one page back, stopping at zero",
            "if eq page 0 0 sub page 1",
            "max(page-1,0)",
            "page.saturating_sub(1)",
        ),
        PICK,
        MIN,
        MAX,
        MORE,
        SAME,
        ZERO,
    ),
    Change(
        "Save the current page clamped to the last available page.",
        "api.lower(page, last)",
        lambda s, p, limit, v: min(p, limit),
    ),
    (
        Change(
            "Normally remember the page after the open page and never move the bookmark backwards. In preview keep the old bookmark. Always clamp to the new last page.",
            "api.lower(last, api.pick(preview, saved, api.higher(saved, api.next_page(page))))",
            lambda s, p, limit, v: min(limit, s if v or s > p else p + 1),
        ),
        Change(
            "Keep the saved bookmark if the open page exceeds the end, otherwise step back one page from the open page for context. Clamp any retained bookmark to the last page. Apply the same rule during previews.",
            "api.pick(api.above(page, last), api.lower(saved, last), api.previous(page))",
            lambda s, p, limit, v: min(s, limit) if p > limit else max(0, p - 1),
        ),
    ),
)
STATE = (CACHE, RACK, PLAY, READ)
