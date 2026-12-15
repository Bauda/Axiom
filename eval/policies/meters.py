"""Metering applications. The expected behavior is specified independently in oracles.py."""

from .model import Application, change, rule

credits = Application(
    "metering",
    "credits",
    "A prepaid account has a balance and can be locked. Commands 0 deposit, 1 spend, 2 lock, 3 unlock. Codes 0 success, 1 locked, 2 deposit refused, 3 payment refused.",
    "op:3 units:6 trusted:bool",
    "balance:6 locked:bool",
    (
        rule("lock", "op == 2", 0, locked="True"),
        rule("unlock", "op == 3", 0, locked="False"),
        rule("blocked", "locked", 1),
        rule("excess", "op == 0 and units > 6 - balance", 2),
        rule("deposit", "op == 0", 0, balance="balance + units"),
        rule("insufficient", "units > balance", 3),
        rule("debit", "True", 0, balance="balance - units"),
    ),
    (
        change(
            "Keep accepting deposits while locked, subject to the usual capacity check. Spending remains blocked.",
            "blocked",
            "locked and op != 0",
            (2, 0, False),
            (0, 4, False),
        ),
        change(
            "A trusted payment may spend from a locked account. Apply normal balance checks. Deposits still respect the lock.",
            "blocked",
            "locked and (op != 1 or not trusted)",
            (0, 5, False),
            (2, 0, False),
            (1, 3, True),
        ),
        change(
            "Reserve one unit for ordinary spenders. Reject a positive payment that would empty the balance unless trusted. Zero payments stay valid.",
            "insufficient",
            "units > balance or (units > 0 and units == balance and not trusted)",
            (0, 2, True),
            (1, 2, False),
        ),
        change(
            "Treat a single deposit above 3 units as excess unless the sender is trusted. The storage limit still applies.",
            "excess",
            "op == 0 and (units > 6 - balance or (units > 3 and not trusted))",
            (0, 4, False),
        ),
    ),
)

burst = Application(
    "metering",
    "burst",
    "A stream throttle spends a window of capacity and counts denied calls. Commands 0 attempt, 1 replenish, 2 reset window. Codes 0 accepted, 1 rate limited, 2 quarantined.",
    "op:2 weight:4 priority:bool",
    "used:7 strikes:4",
    (
        rule("reset", "op == 2", 0, used="0", strikes="0"),
        rule("refill", "op == 1", 0, used="used - min(weight, used)"),
        rule("hold", "strikes >= 3", 2),
        rule("deny", "weight > 7 - used", 1, strikes="strikes + 1"),
        rule("consume", "True", 0, used="used + weight"),
    ),
    (
        change(
            "Wait for a fourth denial before quarantine. A call at exactly three strikes still gets normal handling.",
            "hold",
            "strikes >= 4",
            (0, 4, False),
            (0, 4, False),
            (0, 4, False),
            (0, 4, False),
            (0, 1, False),
        ),
        change(
            "Reserve the last unit of the window for priority calls. A regular attempt reaching exactly 7 used is rate limited, even for weight zero.",
            "deny",
            "weight > 7 - used or (weight == 7 - used and not priority)",
            (0, 4, True),
            (0, 3, False),
        ),
        change(
            "A priority replenishment clears the entire window, including all strikes, just like a reset.",
            "reset",
            "op == 2 or (op == 1 and priority)",
            (0, 4, False),
            (1, 2, True),
        ),
        change(
            "Quarantine attempts at 2 or more strikes for regular traffic. Priority traffic keeps its three-strike policy.",
            "hold",
            "strikes >= 3 or (strikes >= 2 and not priority)",
            (0, 4, True),
            (0, 4, True),
            (0, 4, True),
            (0, 1, False),
        ),
    ),
)
