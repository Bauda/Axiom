"""Entitlements and access, four unrelated requirement changes in pairs."""

from .corpus import Api, Feature, Project, add, cap, ceiling, divide, modulo, scale, shift


def passes(n, member):
    guest = 1 + n // 12
    club = 2 + min(10, n // 6)
    price = club if member else guest
    return (
        guest,
        club,
        price,
        (0 if n == 0 else price),
        (max(guest, club) if member else min(guest, 5)),
    )


def cabinet(n, staff):
    public = min(40, max(n - 7, 0))
    archive = (n + 4) // 5
    days = archive if staff else public
    return (
        public,
        archive,
        days,
        (public if staff and n < 25 else days),
        (0 if n >= 200 else max(3, days)),
    )


def booth(n, host):
    walkin = (n // 4) % 6
    hosted = (n % 24) // 3
    previous = hosted if host else walkin
    return (
        walkin,
        hosted,
        previous,
        (hosted if host or n % 4 == 0 else walkin),
        (previous + 1 if previous == 0 else previous),
    )


def workshop(n, paid):
    visitor = 2 * min(n, 8)
    sponsor = 4 * min(n, 11) + 2
    slots = sponsor if paid else visitor
    return (
        visitor,
        sponsor,
        slots,
        (min(20, slots) if n >= 6 else slots),
        (sponsor - visitor if paid else 0),
    )


def cases():
    yield Project(
        "passes",
        "access",
        "A museum kiosk assigns guest passes. n is the number of stamps. flag marks a club member.",
        Api("guest", "1 + n // 12", "1 + n / 12", 22),
        Api("club", "min(n, 60) // 6 + 2", "n.min(60) / 6 + 2", 12),
        (
            divide("dozens", 12),
            divide("pairs", 2),
            add("opening", 1, 21),
            cap("season", 60),
            divide("books", 6, 60),
            add("extra", 2, 10),
        ),
        ("dozens opening", "season books extra"),
        (
            Feature(
                "Stop issuing passes when the stamp count is zero, including for members. Keep every other decision.",
                "0 if n == 0 else (club if flag else guest)",
                "if n == 0 { 0 } else if flag { club } else { guest }",
            ),
            Feature(
                "Give members whichever pass allowance is larger. Limit a nonmember's guest allowance to five.",
                "max(guest, club) if flag else min(guest, 5)",
                "if flag { guest.max(club) } else { guest.min(5) }",
            ),
        ),
        passes,
    )

    yield Project(
        "cabinet",
        "access",
        "A local media cabinet sets a document checkout duration. n is its age in days. flag marks staff.",
        Api("public", "min(max(n, 7) - 7, 40)", "n.saturating_sub(7).min(40)", 40),
        Api("archive", "0 if n == 0 else (n-1) // 5 + 1", "n.div_ceil(5)", 51),
        (
            cap("limit", 40),
            shift("embargo", 7),
            divide("weeks", 7),
            ceiling("bundles", 5),
            shift("grace", 5),
        ),
        ("embargo limit", "bundles"),
        (
            Feature(
                "Staff must use the public duration until a document is 25 days old. Leave all other durations alone.",
                "archive if flag and n >= 25 else public",
                "if flag && n >= 25 { archive } else { public }",
            ),
            Feature(
                "No checkouts for documents aged 200 days or more. Otherwise ensure at least three days on the current duration.",
                "0 if n >= 200 else max(3, archive if flag else public)",
                "if n >= 200 { 0 } else if flag { archive.max(3) } else { public.max(3) }",
            ),
        ),
        cabinet,
    )

    yield Project(
        "booth",
        "access",
        "A rehearsal space assigns a booking desk. n is a ticket number. flag means an artist has a host.",
        Api("walkin", "(n // 4) % 6", "(n / 4) % 6", 5),
        Api("hosted", "(n % 24) // 3", "(n % 24) / 3", 7),
        (
            modulo("cycle", 24),
            divide("part", 3, 23),
            divide("team", 4),
            modulo("desk", 6),
            modulo("wing", 5),
        ),
        ("team desk", "cycle part"),
        (
            Feature(
                "At the start of every four-ticket block, including zero, use the hosted desk even for an unhosted artist. Keep the rest.",
                "hosted if flag or n % 4 == 0 else walkin",
                "if flag || n % 4 == 0 { hosted } else { walkin }",
            ),
            Feature(
                "Desk zero has closed. Route only the customers assigned to zero to desk one instead.",
                "max(1, hosted if flag else walkin)",
                "if flag { hosted.max(1) } else { walkin.max(1) }",
            ),
        ),
        booth,
    )

    yield Project(
        "workshop",
        "access",
        "A tool library grants booking slots. n is the number of completed inductions. flag denotes a sponsor.",
        Api("visitor", "min(n, 8) * 2", "n.min(8) * 2", 16),
        Api("sponsor", "min(n, 11) * 4 + 2", "n.min(11) * 4 + 2", 46),
        (
            cap("standard", 8),
            scale("pairs", 2, 8),
            cap("extended", 11),
            scale("tables", 4, 11),
            add("welcome", 2, 44),
        ),
        ("standard pairs", "extended tables welcome"),
        (
            Feature(
                "For six or more inductions, keep the current number of slots up to a ceiling of twenty. Leave earlier bookings unchanged.",
                "min(sponsor, 20) if flag and n >= 6 else (sponsor if flag else visitor)",
                "if flag && n >= 6 { sponsor.min(20) } else if flag { sponsor } else { visitor }",
            ),
            Feature(
                "Report only the additional sponsor slots beyond the visitor allowance. Return zero for visitors and never return a negative value.",
                "max(sponsor, visitor) - visitor if flag else 0",
                "if flag { sponsor.saturating_sub(visitor) } else { 0 }",
            ),
        ),
        workshop,
    )
