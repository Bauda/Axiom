"""Viewport layout and clipping a selection in an editor."""

from .corpus import Api, App, Change

VIEW = App(
    "viewport",
    "presentation",
    "Layout a gallery in a viewport. Width and sidebar are pixel counts. Compact enables a denser layout. Columns must be whole.",
    {"width": 63, "sidebar": 15, "compact": None},
    "u8",
    (
        Api(
            "unused",
            "width reserved",
            "remaining width, never negative",
            "if gt width reserved sub width reserved 0",
            "max(width-reserved,0)",
            "width.saturating_sub(reserved)",
        ),
        Api(
            "frame",
            "n",
            "reserve a two-pixel border on each side, floor at zero",
            "sub n min n 4",
            "max(n-4,0)",
            "n.saturating_sub(4)",
        ),
        Api(
            "columns",
            "width compact:bool",
            "fit complete columns of width 4 if compact, otherwise 8",
            "if compact div width 4 div width 8",
            "width//(4 if compact else 8)",
            "width / if compact {4} else {8}",
        ),
        Api(
            "visible", "n", "limit result to the first six items", "min 6 n", "min(n,6)", "n.min(6)"
        ),
        Api(
            "margin",
            "width",
            "reserve one eighth rounded down as blank margin, returning the remainder",
            "sub width div width 8",
            "width-width//8",
            "width-width/8",
        ),
        Api("at_least_one", "n", "force a minimum of one", "max n 1", "max(n,1)", "n.max(1)"),
    ),
    Change(
        "Fit columns using the whole viewport.",
        "api.columns(width, compact)",
        lambda w, s, c: w // (4 if c else 8),
    ),
    (
        Change(
            "Account for the sidebar and the full four-pixel frame. Report the column count using the remaining width and the current density.",
            "api.columns(api.frame(api.unused(width, sidebar)), compact)",
            lambda w, s, c: max(0, w - s - 4) // (4 if c else 8),
        ),
        Change(
            "Allow one through six visible columns. Take out only the sidebar before computing capacity, respecting compact mode.",
            "api.visible(api.at_least_one(api.columns(api.unused(width, sidebar), compact)))",
            lambda w, s, c: max(1, min(6, (w - s) // (4 if c else 8))),
        ),
        Change(
            "Reserve one eighth of the original viewport as margin, then remove the sidebar and count complete columns. No frame or visibility limits.",
            "api.columns(api.unused(api.margin(width), sidebar), compact)",
            lambda w, s, c: max(0, w - w // 8 - s) // (4 if c else 8),
        ),
        Change(
            "Reserve one eighth of the space left after the sidebar as margin. Fit columns in what remains. Keep density, omit the frame.",
            "api.columns(api.margin(api.unused(width, sidebar)), compact)",
            lambda w, s, c: (max(w - s, 0) - max(w - s, 0) // 8) // (4 if c else 8),
        ),
    ),
)

SELECTION = App(
    "selection",
    "presentation",
    "In a row of 32 cells the user drags from anchor to cursor. Positions start at zero. Reverse requests a reflected view. Report a length or a position as requested.",
    {"anchor": 31, "cursor": 31, "reverse": None},
    "u8",
    (
        Api("first", "a b", "smaller position", "min a b", "min(a,b)", "a.min(b)"),
        Api("last", "a b", "larger position", "max a b", "max(a,b)", "a.max(b)"),
        Api(
            "gap",
            "a b",
            "nonnegative distance moving right from a to b, zero if b is to the left",
            "sub b min a b",
            "max(0,b-a)",
            "b.saturating_sub(a)",
        ),
        Api(
            "advance",
            "n",
            "add one, saturating at byte limit",
            "add 1 min n 254",
            "min(n+1,255)",
            "n.saturating_add(1)",
        ),
        Api(
            "screen",
            "x reverse:bool",
            "if reversed reflect the low five bits, else preserve x",
            "if reverse sub 31 mod x 32 x",
            "31-x%32 if reverse else x",
            "if reverse {31-x%32} else {x}",
        ),
        Api(
            "snap",
            "n",
            "round down to a four-cell group boundary",
            "mul div n 4 4",
            "n//4*4",
            "n/4*4",
        ),
        Api(
            "restrict",
            "n",
            "clip values at the right edge, position 31",
            "min n 31",
            "min(n,31)",
            "n.min(31)",
        ),
    ),
    Change(
        "Report positive motion to the right in source coordinates.",
        "api.gap(anchor, cursor)",
        lambda a, b, r: max(b - a, 0),
    ),
    (
        Change(
            "Report how many cells are selected including both endpoints for either drag direction. Reflection never changes this count.",
            "api.advance(api.gap(api.first(anchor, cursor), api.last(anchor, cursor)))",
            lambda a, b, r: abs(a - b) + 1,
        ),
        Change(
            "Return the leftmost selected position on screen, then snap that screen position down to its group boundary. Honor reflection.",
            "api.snap(api.first(api.screen(anchor, reverse), api.screen(cursor, reverse)))",
            lambda a, b, r: ((31 - max(a, b)) if r else min(a, b)) // 4 * 4,
        ),
        Change(
            "Find the cell immediately to the right of the selection in source coordinates. Stay at 31 if at the edge, then apply reflection for display.",
            "api.screen(api.restrict(api.advance(api.last(anchor, cursor))), reverse)",
            lambda a, b, r: 31 - min(31, max(a, b) + 1) if r else min(31, max(a, b) + 1),
        ),
        Change(
            "Measure positive motion to the right on screen from anchor to cursor, without snapping. Honor reflection.",
            "api.gap(api.screen(anchor, reverse), api.screen(cursor, reverse))",
            lambda a, b, r: max(a - b if r else b - a, 0),
        ),
    ),
)

PRESENTATION = (VIEW, SELECTION)
