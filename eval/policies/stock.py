"""Reservation and shipping workflows."""

from .model import Application, change, rule

seats = Application(
    "inventory",
    "seats",
    "A group allocation receives 0 book, 1 release, 2 join waiting list, 3 promote one. Codes 0 done, 1 no room, 2 impossible release, 3 queue full, 4 nobody to promote.",
    "op:3 party:5 member:bool",
    "taken:5 waiting:3",
    (
        rule("queue_full", "op == 2 and waiting == 3", 3),
        rule("join", "op == 2", 0, waiting="waiting + 1"),
        rule("too_many", "op == 1 and party > taken", 2),
        rule("release", "op == 1", 0, taken="taken - party"),
        rule("empty_queue", "op == 3 and waiting == 0", 4),
        rule("no_room", "(op == 0 and party > 5 - taken) or (op == 3 and taken == 5)", 1),
        rule("promote", "op == 3", 0, taken="taken + 1", waiting="waiting - 1"),
        rule("reserve", "True", 0, taken="taken + party"),
    ),
    (
        change(
            "Give the waiting list precedence. Refuse non-member bookings whenever anyone is waiting, even for an empty party. Member bookings and promotions still follow capacity.",
            "no_room",
            "(op == 0 and (party > 5 - taken or (waiting > 0 and not member))) or (op == 3 and taken == 5)",
            (2, 0, False),
            (0, 1, False),
        ),
        change(
            "Only members can occupy the third place on the waiting list. Keep the queue full code for refusals.",
            "queue_full",
            "op == 2 and (waiting == 3 or (waiting == 2 and not member))",
            (2, 1, True),
            (2, 1, True),
            (2, 1, False),
        ),
        change(
            "Treat a release request for zero seats as an impossible release, even if the group has a booking.",
            "too_many",
            "op == 1 and (party == 0 or party > taken)",
            (0, 3, True),
            (1, 0, True),
        ),
        change(
            "A non-member cannot release the whole nonempty booking. Keep smaller releases and member requests unchanged.",
            "too_many",
            "op == 1 and (party > taken or (party == taken and party > 0 and not member))",
            (0, 4, False),
            (1, 4, False),
        ),
    ),
)


carton = Application(
    "inventory",
    "carton",
    "A packing station receives 0 insert, 1 seal, 2 ship, 3 clear. Codes 0 done, 1 sealed, 2 over capacity, 3 cannot seal, 4 cannot ship. Each insert increases the item count, even for mass zero.",
    "op:3 mass:6 express:bool",
    "weight:9 pieces:4 sealed:bool",
    (
        rule("clear", "op == 3", 0, weight="0", pieces="0", sealed="False"),
        rule("dispatch", "op == 2 and sealed", 0, weight="0", pieces="0", sealed="False"),
        rule("no_dispatch", "op == 2", 4),
        rule("closed", "sealed", 1),
        rule("cannot_seal", "op == 1 and pieces == 0", 3),
        rule("seal", "op == 1", 0, sealed="True"),
        rule("full", "mass > 9 - weight or pieces == 4", 2),
        rule("insert", "True", 0, weight="weight + mass", pieces="pieces + 1"),
    ),
    (
        change(
            "Express shipping can dispatch an unsealed carton with at least one piece. Leave empty unsealed cartons in place.",
            "dispatch",
            "op == 2 and (sealed or (express and pieces > 0))",
            (0, 2, False),
            (2, 0, True),
        ),
        change(
            "An empty express carton may be sealed. Leave ordinary cartons subject to the empty check.",
            "cannot_seal",
            "op == 1 and pieces == 0 and not express",
            (1, 0, True),
        ),
        change(
            "Cap express inserts at three pieces. Refuse a fourth as full, even if the current weight is zero. Keep the normal cap for other inserts.",
            "full",
            "mass > 9 - weight or pieces >= (3 if express else 4)",
            (0, 0, False),
            (0, 0, False),
            (0, 0, False),
            (0, 1, True),
        ),
        change(
            "Allow a repeated seal of a sealed nonempty carton to succeed. Its weight and item count must remain intact. Other sealed inputs remain unchanged.",
            "closed",
            "sealed and (op != 1 or pieces == 0)",
            (0, 4, False),
            (1, 0, False),
            (1, 0, False),
        ),
    ),
)
