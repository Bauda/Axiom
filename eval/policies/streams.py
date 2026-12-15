"""Chunk processing and sequence windows."""

from .model import Application, change, rule

packet = Application(
    "streams",
    "packet",
    "A message assembler accepts 0 start, 1 append, 2 finish, 3 discard. Codes 0 done, 1 inactive, 2 invalid segment, 3 too long, 4 still pending. A finish normally needs a marked final segment.",
    "op:3 size:5 is_final:bool",
    "length:8 opened:bool complete:bool",
    (
        rule("begin_packet", "op == 0", 0, length="0", opened="True", complete="False"),
        rule("discard", "op == 3", 0, length="0", opened="False", complete="False"),
        rule("inactive", "not opened", 1),
        rule("pending", "op == 2 and not complete", 4),
        rule("close", "op == 2", 0, opened="False"),
        rule("reject", "complete or size == 0", 2),
        rule("oversize", "size > 8 - length", 3),
        rule("append_part", "True", 0, length="length + size", complete="is_final"),
    ),
    (
        change(
            "Permit a zero-byte final segment to mark the end, provided the message is not already complete.",
            "reject",
            "complete or (size == 0 and not is_final)",
            (0, 0, False),
            (1, 0, True),
        ),
        change(
            "Finishing an open message at the full length of 8 needs no final marker.",
            "pending",
            "op == 2 and not complete and length != 8",
            (0, 0, False),
            (1, 5, False),
            (1, 3, False),
            (2, 0, False),
        ),
        change(
            "Discard on an inactive assembler should return inactive and leave length untouched. Existing discards still clear open messages.",
            "discard",
            "op == 3 and opened",
            (0, 0, False),
            (1, 2, True),
            (2, 0, False),
            (3, 0, False),
        ),
        change(
            "Reserve room for another byte unless this segment is final. A nonfinal append that exactly fills the capacity must now return too long.",
            "oversize",
            "size > 8 - length or (not is_final and size == 8 - length)",
            (0, 0, False),
            (1, 4, False),
            (1, 4, False),
        ),
    ),
)


sequence = Application(
    "streams",
    "sequence",
    "A sequence window receives 0 record, 1 checkpoint and 2 rewind. Committed records cannot be rewound. Codes 0 accepted, 1 duplicate, 2 late, 3 gap, 4 outside rewind range.",
    "op:2 serial:7 tolerant:bool",
    "seen:7 saved:7",
    (
        rule("checkpoint", "op == 1", 0, saved="seen"),
        rule("protected_prefix", "op == 2 and (serial < saved or serial > seen)", 4),
        rule("rewind", "op == 2", 0, seen="serial"),
        rule("duplicate", "serial == seen", 1),
        rule("earlier", "serial < seen", 2),
        rule("gap", "serial > seen + 1", 3),
        rule("record_next", "True", 0, seen="serial"),
    ),
    (
        change(
            "Treat a tolerant retransmission of the latest serial as accepted. Keep older records late.",
            "duplicate",
            "serial == seen and not tolerant",
            (0, 1, False),
            (0, 1, True),
        ),
        change(
            "A tolerant receiver may skip one missing serial, but never two. Strict input still requires the immediate successor.",
            "gap",
            "serial > seen + (2 if tolerant else 1)",
            (0, 2, True),
        ),
        change(
            "In tolerant mode alone, allow jumping forward on a rewind command. Keep the saved lower bound.",
            "protected_prefix",
            "op == 2 and (serial < saved or (serial > seen and not tolerant))",
            (0, 1, False),
            (1, 0, False),
            (2, 4, True),
        ),
        change(
            "Return duplicate instead of late for a serial that matches the saved checkpoint, even when newer records have arrived.",
            "duplicate",
            "serial == seen or serial == saved",
            (0, 1, False),
            (1, 0, False),
            (0, 2, False),
            (0, 1, False),
        ),
    ),
    ordered=(("saved", "seen"),),
)
