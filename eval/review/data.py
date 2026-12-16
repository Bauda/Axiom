"""Changes to page layout and a streaming sample filter."""

from .fixtures import App, change, rule

pages = App(
    "data",
    "pages",
    "Lay out paragraphs in pages of six lines. Input gives line count, heading flag and a requested page break. Filled counts lines in the current page. Pending means that page ends with a heading. Codes 0 appended, 1 new page, 2 empty paragraph, 3 heading would be stranded.",
    "lines:6 heading:bool forced:bool",
    "filled:6 pending:bool",
    (
        rule("empty", "lines == 0", 2),
        rule("orphan", "pending and filled + lines > 6", 3),
        rule("start", "forced or filled + lines > 6", 1, filled="lines", pending="heading"),
        rule("append", "True", 0, filled="filled + lines", pending="heading"),
    ),
    (
        change(
            "While a heading is waiting for its body, refuse a forced break as a stranded heading even when the new paragraph would fit.",
            "orphan",
            "pending and (forced or filled + lines > 6)",
            (1, True, False),
            (2, False, True),
            keep=((1, False, False), (2, False, True)),
        ),
        change(
            "Honor a forced break despite an overflowing pending heading. Without an explicit break, keep the orphan check.",
            "orphan",
            "pending and not forced and filled + lines > 6",
            (4, True, False),
            (3, False, True),
            keep=((4, True, False), (3, False, False)),
        ),
        change(
            "Start a fresh page for a heading that would exactly fill a nonempty page, even without an explicit break. Ordinary paragraphs still fit exactly.",
            "start",
            "forced or filled + lines > 6 or (heading and filled > 0 and filled + lines == 6)",
            (4, False, False),
            (2, True, False),
            keep=((4, False, False), (2, False, False)),
        ),
        change(
            "An empty paragraph with an explicit break is a real layout event. Run the normal page logic using the given heading flag.",
            "empty",
            "lines == 0 and not forced",
            (2, False, False),
            (0, False, True),
            keep=((2, True, False), (0, False, False)),
        ),
    ),
)

samples = App(
    "data",
    "samples",
    "A filter accepts numeric samples. It stores the most recent accepted value and whether any sample exists. A reset begins a new series. Smooth mode limits upward jumps to two. Codes 0 accepted, 1 duplicate, 2 jump, 3 downwards. Non-smooth mode still refuses decreases.",
    "value:8 smooth:bool reset:bool",
    "latest:8 ready:bool",
    (
        rule("baseline", "reset or not ready", 0, latest="value", ready="True"),
        rule("duplicate", "value == latest", 1),
        rule("fall", "value < latest", 3),
        rule("jump", "smooth and value > latest + 2", 2),
        rule("accept", "True", 0, latest="value"),
    ),
    (
        change(
            "In smooth mode allow a one-unit fall, but keep rejecting larger falls and all ordinary decreases.",
            "fall",
            "value < latest and (not smooth or value + 1 < latest)",
            (4, False, False),
            (3, True, False),
            keep=((4, False, False), (2, True, False)),
        ),
        change(
            "Treat an incoming zero as an automatic reset, even when it duplicates the latest sample.",
            "baseline",
            "reset or not ready or value == 0",
            (5, False, False),
            (0, False, False),
            keep=((5, False, False), (1, False, False)),
        ),
        change(
            "A non-smooth repeat is a valid accepted sample. Keep the duplicate code for smooth repeats.",
            "duplicate",
            "value == latest and smooth",
            (4, True, False),
            (4, False, False),
            keep=((4, False, False), (4, True, False)),
        ),
        change(
            "Tighten smooth increases to one unit when the previous sample is at least five. Keep the two-unit limit below five.",
            "jump",
            "smooth and (value > latest + 2 or (latest >= 5 and value > latest + 1))",
            (5, False, False),
            (7, True, False),
            keep=((4, False, False), (6, True, False)),
        ),
    ),
)
