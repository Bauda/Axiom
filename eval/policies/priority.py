"""Ordering, priority and deadline decisions."""

from .model import Application, change, rule

auction = Application(
    "ordering",
    "auction",
    "An auction accepts 0 bid, 1 finish, 2 withdraw all bids. Codes 0 done, 1 closed, 2 matching offer, 3 too low, 4 missing bid. Higher offers replace the leader and record whether that bidder is a member.",
    "op:2 offer:8 member:bool",
    "high:8 favored:bool closed:bool",
    (
        rule("finished", "closed", 1),
        rule("withdraw", "op == 2", 0, high="0", favored="False"),
        rule("no_sale", "op == 1 and high == 0", 4),
        rule("finish", "op == 1", 0, closed="True"),
        rule("tie", "offer == high", 2),
        rule("too_low", "offer < high", 3),
        rule("lead", "True", 0, high="offer", favored="member"),
    ),
    (
        change(
            "Let a member replace a non-member on a positive tie. Keep zero bids and same-class ties unchanged.",
            "tie",
            "offer == high and (not member or favored or high == 0)",
            (0, 4, False),
            (0, 4, True),
        ),
        change(
            "An auction with no bids may close if the finish command is from a member. Other empty auctions still report missing bid.",
            "no_sale",
            "op == 1 and high == 0 and not member",
            (1, 0, True),
        ),
        change(
            "A member may withdraw all bids even after closing. Keep the closed flag and the original response for any other closed command.",
            "finished",
            "closed and (op != 2 or not member)",
            (0, 2, False),
            (1, 0, True),
            (2, 0, True),
        ),
        change(
            "Require the first accepted bid to reach at least 3. Report too low on a smaller positive opening offer. Keep the tie rule.",
            "too_low",
            "offer < high or (high == 0 and offer < 3)",
            (0, 1, True),
        ),
    ),
)


rotation = Application(
    "ordering",
    "rotation",
    "A shift roster has commands 0 propose a rank, 1 start a shift, 2 release the slot, 3 query. Lower numbers rank first. Codes 0 done, 1 no candidate, 2 busy, 3 outranked. Queries always succeed.",
    "op:3 rank:5 backup:bool",
    "place:5 filled:bool active:bool",
    (
        rule("inspect", "op == 3", 0),
        rule("release", "op == 2", 0, place="0", filled="False", active="False"),
        rule("occupied", "active", 2),
        rule("missing", "op == 1 and not filled", 1),
        rule("start_shift", "op == 1", 0, active="True"),
        rule("outranked", "filled and rank >= place", 3),
        rule("assign", "True", 0, place="rank", filled="True"),
    ),
    (
        change(
            "Accept equal ranks as replacements instead of reporting outranked. Keep strictly worse ranks out.",
            "outranked",
            "filled and rank > place",
            (0, 3, False),
            (0, 3, False),
        ),
        change(
            "Backup candidates can only fill an empty slot. An existing candidate outranks all backups, even when the new number is lower.",
            "outranked",
            "filled and (rank >= place or backup)",
            (0, 3, False),
            (0, 2, True),
        ),
        change(
            "Prevent a backup from releasing a slot during an active shift. Answer busy in that case. Anyone may release an inactive slot.",
            "release",
            "op == 2 and (not backup or not active)",
            (0, 2, False),
            (1, 0, False),
            (2, 0, True),
        ),
        change(
            "Make repeated start requests successful while active. Other busy responses stay the same.",
            "occupied",
            "active and op != 1",
            (0, 2, False),
            (1, 0, False),
            (1, 0, False),
        ),
    ),
    ordered=(("active", "filled"),),
)
