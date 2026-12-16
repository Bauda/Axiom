"""Scheduling projects, including delayed and cyclic start times."""

from .corpus import Api, Feature, Project, add, cap, ceiling, divide, modulo, scale, shift


def venue(n, f):
    setup = 5 * (n // 16)
    reset = 3 * ((n + 15) // 16)
    minutes = reset if f else setup
    return (
        setup,
        reset,
        minutes,
        (minutes + 10 if n > 100 else minutes),
        (max(reset, setup) if f else abs(setup - reset)),
    )


def transit(n, f):
    bus = (n % 60) // 10
    rail = (n % 60) // 12 + 1
    gate = rail if f else bus
    return bus, rail, gate, (0 if n % 60 >= 50 else gate), (rail if f and rail != bus else bus + 1)


def rehearsal(n, f):
    warm = min(54, max(0, n - 12)) + 6
    show = min(n // 3, 60)
    start = show if f else warm
    return warm, show, start, (max(show, warm) if f else warm), (start if n else 0)


def reminders(n, f):
    quiet = 2 * (n % 7)
    loud = 3 * (n % 5)
    delay = loud if f else quiet
    return (
        quiet,
        loud,
        delay,
        (delay if delay <= 8 else 8),
        (quiet + loud if f and n % 2 == 1 else delay),
    )


def cases():
    yield Project(
        "venue",
        "agenda",
        "A venue allocates work minutes from a chair count n. flag is set for a reset after the event.",
        Api("setup", "(n // 16) * 5", "(n / 16) * 5", 75),
        Api("reset", "(0 if n == 0 else (n - 1) // 16 + 1) * 3", "n.div_ceil(16) * 3", 48),
        (
            divide("rows", 16),
            ceiling("teams", 16),
            scale("cleanup", 3, 16),
            scale("open", 5, 15),
            divide("aisles", 15),
        ),
        ("rows open", "teams cleanup"),
        (
            Feature(
                "Include ten extra minutes for either job when there are more than one hundred chairs. Keep smaller jobs unchanged.",
                "(reset if flag else setup) + (10 if n > 100 else 0)",
                "(if flag { reset } else { setup }) + (if n > 100 { 10 } else { 0 })",
            ),
            Feature(
                "For resets reserve the longer of both durations. For setup reserve only the absolute difference between setup and reset.",
                "max(reset, setup) if flag else abs(setup - reset)",
                "if flag { reset.max(setup) } else { setup.abs_diff(reset) }",
            ),
        ),
        venue,
    )

    yield Project(
        "transit",
        "agenda",
        "A transfer board selects a gate from n minutes past the start of service. flag denotes a rail transfer.",
        Api("bus", "(n % 60) // 10", "(n % 60) / 10", 5),
        Api("rail", "(n % 60) // 12 + 1", "(n % 60) / 12 + 1", 5),
        (
            modulo("minute", 60),
            divide("stop", 10, 59),
            divide("station", 12, 59),
            add("next", 1, 4),
            divide("service", 15, 59),
        ),
        ("minute stop", "minute station next"),
        (
            Feature(
                "For the final ten minutes of each hour show gate zero for all passengers. Leave the other departures on their current gates.",
                "0 if n % 60 >= 50 else (rail if flag else bus)",
                "if n % 60 >= 50 { 0 } else if flag { rail } else { bus }",
            ),
            Feature(
                "Move bus transfers one gate higher. Keep the existing rail gate except when it equals the original bus gate, in which case move rail up one too.",
                "rail if flag and rail != bus else bus + 1",
                "if flag && rail != bus { rail } else { bus + 1 }",
            ),
        ),
        transit,
    )

    yield Project(
        "rehearsal",
        "agenda",
        "A studio chooses a start offset using track duration n. flag selects the public show instead of the warm-up.",
        Api("warm", "min(max(12,n) - 12, 54) + 6", "n.saturating_sub(12).min(54) + 6", 60),
        Api("show", "min(n // 3, 60)", "(n / 3).min(60)", 60),
        (
            shift("trim", 12),
            cap("short", 54),
            add("prelude", 6, 54),
            divide("third", 3),
            cap("hour", 60),
            shift("intro", 6),
        ),
        ("trim short prelude", "third hour"),
        (
            Feature(
                "The public show must never start before the warm-up offset. Move it later when needed and leave the warm-up alone.",
                "max(show, warm) if flag else warm",
                "if flag { show.max(warm) } else { warm }",
            ),
            Feature(
                "A duration of zero means the track was removed. Use offset zero in that case, preserving all other choices.",
                "0 if n == 0 else (show if flag else warm)",
                "if n == 0 { 0 } else if flag { show } else { warm }",
            ),
        ),
        rehearsal,
    )

    yield Project(
        "reminder",
        "agenda",
        "A calendar assigns a reminder delay based on day number n. flag marks a high-priority reminder.",
        Api("quiet", "2 * (n % 7)", "2 * (n % 7)", 12),
        Api("loud", "3 * (n % 5)", "3 * (n % 5)", 12),
        (
            modulo("weekday", 7),
            modulo("workday", 5),
            scale("pair", 2, 6),
            scale("triplet", 3, 4),
            modulo("offset", 6),
        ),
        ("weekday pair", "workday triplet"),
        (
            Feature(
                "No reminder may be delayed by more than eight. Shorten only delays that exceed this limit.",
                "min(8, loud if flag else quiet)",
                "if flag { loud.min(8) } else { quiet.min(8) }",
            ),
            Feature(
                "On odd-numbered days add the ordinary delay to the high-priority one for high-priority reminders only. Keep the rest.",
                "quiet + loud if flag and n % 2 == 1 else (loud if flag else quiet)",
                "if flag && n % 2 == 1 { quiet + loud } else if flag { loud } else { quiet }",
            ),
        ),
        reminders,
    )
