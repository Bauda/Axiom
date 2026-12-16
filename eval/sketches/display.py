"""Wrapping, gallery columns, badges and scroll anchoring."""

from ..rewire.corpus import Api, App, Change
from .catalog import BOTH, EITHER, MAX, MIN, MORE, ONLY, PICK, SAME, SUB, UNLESS, ZERO

CAPTION = App(
    "caption",
    "display",
    "Find the number of characters of a caption to render. Length excludes the prefix. Width and prefix are character counts. Detailed mode displays the prefix, which takes space but is not part of the output count.",
    {"length": 19, "width": 13, "prefix": 5, "detailed": None},
    "u8",
    (
        Api(
            "dots",
            "room",
            "reserve three cells for an ellipsis, stopping at zero",
            "if le room 3 0 sub room 3",
            "max(room-3,0)",
            "room.saturating_sub(3)",
        ),
        Api(
            "pair", "room", "round down to an even count", "band room 254", "room//2*2", "room&254"
        ),
        MIN,
        SUB,
        ONLY,
        MORE,
        PICK,
    ),
    Change(
        "Clip caption text to width, ignoring any prefix.",
        "api.lower(length, width)",
        lambda n, w, p, d: min(n, w),
    ),
    (
        Change(
            "Account for the prefix only in detailed mode. Round the remaining space down to an even number of cells before clipping text. Never require an even text length.",
            "api.lower(length, api.pair(api.remove(width, api.only(prefix, detailed))))",
            lambda n, w, p, d: min(n, max(0, (w - p * d) // 2 * 2)),
        ),
        Change(
            "Hide the prefix in both modes. If the caption would be clipped, leave space for the ellipsis. Otherwise show it in full.",
            "api.pick(api.above(length, width), api.dots(width), length)",
            lambda n, w, p, d: n if n <= w else max(0, w - 3),
        ),
    ),
)
GALLERY = App(
    "thumbnails",
    "display",
    "Calculate gallery rows. Total counts all thumbnails, hidden counts suppressed thumbnails and dense requests the compact layout. Hidden may exceed total after a refresh.",
    {"total": 36, "hidden": 14, "dense": None},
    "u8",
    (
        Api(
            "regular",
            "n",
            "rows for three per row rounded up",
            "add div n 3 if eq mod n 3 0 0 1",
            "(n+2)//3",
            "n.div_ceil(3)",
        ),
        Api(
            "compact",
            "n",
            "rows for five per row rounded up",
            "add div n 5 if eq mod n 5 0 0 1",
            "(n+4)//5",
            "n.div_ceil(5)",
        ),
        Api(
            "reserve",
            "n",
            "add one placeholder item up to 255",
            "if eq n 255 255 add n 1",
            "min(n+1,255)",
            "n.saturating_add(1)",
        ),
        Api(
            "page", "rows", "limit to at most six rows", "min rows 6", "min(6,rows)", "rows.min(6)"
        ),
        SUB,
        PICK,
        MAX,
    ),
    Change(
        "Count rows for all thumbnails at three per row.",
        "api.regular(total)",
        lambda n, h, d: (n + 2) // 3,
    ),
    (
        Change(
            "Drop hidden items down to zero visible. In dense mode show five per row, otherwise three. Count a partial final row.",
            "api.pick(dense, api.compact(api.remove(total, hidden)), api.regular(api.remove(total, hidden)))",
            lambda n, h, d: -(-max(0, n - h) // (5 if d else 3)),
        ),
        Change(
            "Use three per row in both modes. Reserve one extra thumbnail for adding a photo even in an empty gallery. Ignore hidden thumbnails in your count. Return only the rows on the first six-row page.",
            "api.page(api.regular(api.reserve(api.remove(total, hidden))))",
            lambda n, h, d: min(6, max(n - h, 0) // 3 + 1),
        ),
    ),
)
BADGES = App(
    "byline",
    "display",
    "Show a contributor badge? Posts is the published count, rating is the helpfulness score. Guest means a temporary profile. Featured marks an editorial choice.",
    {"posts": 16, "rating": 10, "guest": None, "featured": None},
    "bool",
    (
        Api(
            "author", "posts", "at least eight posts", "ge posts 8", "posts>=8", "posts>=8", "bool"
        ),
        Api(
            "helpful",
            "rating",
            "rating of seven or above",
            "ge rating 7",
            "rating>=7",
            "rating>=7",
            "bool",
        ),
        Api("published", "posts", "at least one post", "gt posts 0", "posts>0", "posts>0", "bool"),
        BOTH,
        EITHER,
        UNLESS,
        ZERO,
    ),
    Change(
        "An author with eight posts qualifies, as does a featured contributor.",
        "api.either(api.author(posts), featured)",
        lambda p, r, g, f: p >= 8 or f,
    ),
    (
        Change(
            "Require helpfulness for everyone. Nontemporary authors with enough posts qualify. A featured contributor can bypass both the post count and guest restriction.",
            "api.both(api.helpful(rating), api.either(featured, api.unless(api.author(posts), guest)))",
            lambda p, r, g, f: r > 6 and (f or (not g and p > 7)),
        ),
        Change(
            "Hide all guest badges and require at least one post. Either editorial selection or a helpfulness score of seven or higher suffices once those checks pass.",
            "api.unless(api.both(api.published(posts), api.either(featured, api.helpful(rating))), guest)",
            lambda p, r, g, f: not g and p != 0 and (r >= 7 or f),
        ),
    ),
)
SCROLL = App(
    "anchor",
    "display",
    "Choose the first visible row in a list. Top is the current first row, focus is the active row and end is the largest permitted first row. Follow asks to track the active row. Positions are zero based.",
    {"top": 12, "focus": 15, "end": 9, "follow": None},
    "u8",
    (
        Api(
            "center",
            "row",
            "put row two places below the top, stopping at zero",
            "sub row min row 2",
            "max(row-2,0)",
            "row.saturating_sub(2)",
        ),
        Api(
            "page",
            "row",
            "align down to a five-row page boundary",
            "mul div row 5 5",
            "row//5*5",
            "row/5*5",
        ),
        Api(
            "bottom",
            "row",
            "place row last in a five-row viewport, stopping at zero",
            "sub row min row 4",
            "max(row-4,0)",
            "row.saturating_sub(4)",
        ),
        PICK,
        MIN,
        MAX,
        SAME,
    ),
    Change(
        "Clamp the current first row to the permitted end.",
        "api.lower(top, end)",
        lambda t, f, e, follow: min(t, e),
    ),
    (
        Change(
            "In follow mode place the focus two rows below the top where possible. Otherwise snap the old top down to its page boundary. In either case apply the upper limit last.",
            "api.lower(end, api.pick(follow, api.center(focus), api.page(top)))",
            lambda t, f, e, follow: min(e, max(0, f - 2) if follow else t - t % 5),
        ),
        Change(
            "Scroll only as far as necessary to bring focus into the five-row viewport, moving in either direction. Then apply the limit. Do this even if follow is off.",
            "api.lower(end, api.higher(api.bottom(focus), api.lower(top, focus)))",
            lambda t, f, e, follow: min(e, f if t > f else f - 4 if f >= t + 5 else t),
        ),
    ),
)
DISPLAY = (CAPTION, GALLERY, BADGES, SCROLL)
