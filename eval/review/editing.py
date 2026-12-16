"""Changes to a video timeline and a palette editor."""

from .fixtures import App, change, rule

clip = App(
    "editing",
    "clip",
    "A video cursor ranges from 0 to the length, inclusive. Commands 0 seek, 1 load a new length, 2 trim at the cursor, 3 advance one tick. Codes 0 done, 1 outside, 2 refused trim, 3 stopped, 4 wrapped. The flag is loop mode.",
    "op:3 point:7 looped:bool",
    "cursor:7 length:7",
    (
        rule("load_clip", "op == 1", 0, cursor="0", length="point"),
        rule("outside", "op == 0 and point > length", 1),
        rule("seek", "op == 0", 0, cursor="point"),
        rule("refuse", "op == 2 and cursor == 0", 2),
        rule("cut", "op == 2", 0, length="cursor"),
        rule("stop", "cursor == length and not looped", 3),
        rule("wrap", "cursor == length", 4, cursor="0"),
        rule("advance", "True", 0, cursor="cursor + 1"),
    ),
    (
        change(
            "In loop mode, treat a seek to the exact end of a nonempty clip as outside, just like a seek past the end. Preserve seek to zero on empty clips.",
            "outside",
            "op == 0 and (point > length or (looped and point == length and length > 0))",
            (1, 5, False),
            (0, 5, True),
            keep=((0, 0, True),),
        ),
        change(
            "Allow a trim at the start if loop mode is active. The resulting clip should have zero length.",
            "refuse",
            "op == 2 and cursor == 0 and not looped",
            (1, 6, False),
            (2, 0, True),
            keep=((2, 0, False),),
        ),
        change(
            "Also refuse trims that would leave the length unchanged. This applies in either mode.",
            "refuse",
            "op == 2 and (cursor == 0 or cursor == length)",
            (1, 3, False),
            (0, 3, False),
            (2, 0, False),
            keep=((1, 3, True), (3, 0, True), (2, 0, True)),
        ),
        change(
            "While looping, wrap on the advance that would reach the end. Keep the existing behavior for an advance at the end and for ordinary playback.",
            "wrap",
            "cursor == length or (looped and cursor + 1 == length)",
            (1, 2, True),
            (3, 0, True),
            (3, 0, True),
            keep=((1, 1, False), (3, 0, False)),
        ),
    ),
    (("cursor", "length"),),
)

palette = App(
    "editing",
    "palette",
    "A swatch editor keeps the active color, a saved color and a pending flag. Commands 0 paint, 1 save, 2 restore, 3 exchange colors. Paint's override flag permits replacing unsaved paint. Codes 0 done, 1 clean, 2 duplicate, 3 pending.",
    "op:3 color:5 force:bool",
    "active:5 saved:5 pending:bool",
    (
        rule("clean", "(op == 1 or op == 2) and not pending", 1),
        rule("save", "op == 1", 0, saved="active", pending="False"),
        rule("restore", "op == 2", 0, active="saved", pending="False"),
        rule("exchange", "op == 3", 0, active="saved", saved="active", pending="True"),
        rule("duplicate", "color == active", 2),
        rule("busy", "pending and not force", 3),
        rule("paint", "True", 0, active="color", pending="True"),
    ),
    (
        change(
            "Let a forced restore copy the saved color even when clean. Do not change clean saves.",
            "clean",
            "not pending and (op == 1 or (op == 2 and not force))",
            (2, 1, True),
            keep=((1, 1, True),),
        ),
        change(
            "Treat an exchange of equal colors as a clean no-op (code 1), even when pending. Keep the current flag in that case.",
            "clean",
            "((op == 1 or op == 2) and not pending) or (op == 3 and active == saved)",
            (3, 1, False),
            keep=((0, 2, False), (3, 0, False)),
        ),
        change(
            "If the paint color matches the saved one, let it replace pending paint without force. Exact duplicates of the active color still have priority.",
            "busy",
            "pending and not force and color != saved",
            (0, 4, False),
            (0, 0, False),
            keep=((0, 4, False), (0, 1, False)),
        ),
        change(
            "A forced repaint of the active color should take the ordinary successful paint path so it becomes pending. Other duplicates are unchanged.",
            "duplicate",
            "color == active and not force",
            (0, 0, True),
            (1, 0, False),
            keep=((0, 0, False),),
        ),
    ),
)
