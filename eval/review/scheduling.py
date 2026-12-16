"""Changes to room reservations and a shift roster."""

from .fixtures import App, change, rule

studio = App(
    "scheduling",
    "studio",
    "A rehearsal room is booked through a numbered slot. A zero deadline means empty. Commands 0 reserve through slot, 1 check in at slot, 2 cancel, 3 inspect at slot. Codes 0 done, 1 busy, 2 invalid slot, 3 missing or expired, 4 present, 5 available booking. A lead can cancel after arrival.",
    "op:3 slot:6 lead:bool",
    "deadline:6 arrived:bool",
    (
        rule("busy", "(op == 0 and deadline > 0) or (op == 2 and arrived and not lead)", 1),
        rule("invalid", "op == 0 and slot == 0", 2),
        rule("book", "op == 0", 0, deadline="slot", arrived="False"),
        rule("cancel", "op == 2", 0, deadline="0", arrived="False"),
        rule("absent", "deadline == 0 or slot > deadline", 3),
        rule("checked", "arrived", 4),
        rule("inspect", "op == 3", 5),
        rule("enter", "True", 0, arrived="True"),
    ),
    (
        change(
            "A lead may extend an unoccupied booking by reserving a strictly later slot. Keep all other busy refusals.",
            "busy",
            "(op == 0 and deadline > 0 and (not lead or arrived or slot <= deadline)) or (op == 2 and arrived and not lead)",
            (0, 2, False),
            (0, 5, True),
            keep=((0, 3, False), (1, 1, False), (0, 4, True)),
        ),
        change(
            "Refuse to cancel a missing booking with the invalid slot code 2. Preserve the priority of a busy refusal.",
            "invalid",
            "(op == 0 and slot == 0) or (op == 2 and deadline == 0)",
            (2, 1, False),
            keep=((0, 1, False), (2, 0, False)),
        ),
        change(
            "A guest check-in needs to be strictly before the deadline. Keep check-in at the deadline valid for the lead. Inspection is unchanged.",
            "absent",
            "deadline == 0 or slot > deadline or (op == 1 and not lead and slot == deadline)",
            (0, 4, False),
            (1, 4, False),
            keep=((0, 4, False), (3, 4, False)),
        ),
        change(
            "A lead repeating a valid check-in should get ordinary success even when already present. Keep the presence response on inspection.",
            "checked",
            "arrived and (not lead or op != 1)",
            (0, 5, True),
            (1, 1, True),
            (1, 3, True),
            keep=((0, 4, True), (1, 1, True), (3, 2, True)),
        ),
    ),
)

roster = App(
    "scheduling",
    "roster",
    "A roster records consecutive shifts and whether the last shift was late. Commands 0 request day, 1 request late shift, 2 take a break, 3 clear the week. Points measure break duration. A cover flag waives the day-after-late restriction. Codes 0 scheduled or cleared, 1 break too short, 2 mandatory rest, 3 weekly limit.",
    "op:3 points:4 cover:bool",
    "streak:5 late:bool",
    (
        rule("clear", "op == 3", 0, streak="0", late="False"),
        rule("brief", "op == 2 and points < 2", 1),
        rule("rest", "op == 2", 0, streak="0", late="False"),
        rule("mandatory", "op == 0 and late and not cover", 2),
        rule("limit", "streak >= 5", 3),
        rule("assign", "True", 0, streak="streak + 1", late="op == 1"),
    ),
    (
        change(
            "A break after a late shift needs at least three points. A shorter one must be refused without resetting the roster.",
            "brief",
            "op == 2 and (points < 2 or (late and points == 2))",
            (1, 0, False),
            (2, 2, True),
            keep=((0, 0, False), (2, 2, True)),
        ),
        change(
            "A one-point break now counts when cover is available. Continue rejecting zero-point breaks.",
            "brief",
            "op == 2 and (points == 0 or (points == 1 and not cover))",
            (0, 0, False),
            (2, 1, True),
            keep=((2, 0, True),),
        ),
        change(
            "Require rest before any consecutive late shift, even with cover. Keep existing day-shift exceptions.",
            "mandatory",
            "late and (op == 1 or not cover)",
            (1, 1, False),
            (1, 1, True),
            keep=((1, 0, True), (0, 0, True)),
        ),
        change(
            "Cap uncovered late shifts at four consecutive shifts in total. Day shifts and covered late shifts still use the five-shift limit.",
            "limit",
            "streak >= 5 or (streak == 4 and op == 1 and not cover)",
            (0, 0, False),
            (0, 0, False),
            (0, 0, False),
            (0, 0, False),
            (1, 0, False),
            keep=((0, 0, False), (0, 0, False), (0, 0, False), (0, 0, False), (1, 0, True)),
        ),
    ),
)
