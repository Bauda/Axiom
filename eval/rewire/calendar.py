"""Clock arithmetic and reserving reading-room slots."""

from .corpus import Api, App, Change

RADIO = App(
    "radio",
    "scheduling",
    "Schedule a replay in whole hours on a 24-hour clock. East is a nonnegative time-zone offset. Late selects the delayed feed.",
    {"hour": 23, "east": 11, "late": None},
    "u8",
    (
        Api(
            "shift",
            "hour offset",
            "add hours modulo 24",
            "mod add mod hour 24 mod offset 24 24",
            "(hour+offset)%24",
            "((hour%24)+(offset%24))%24",
            post="lt result 24",
        ),
        Api(
            "utc",
            "local east",
            "subtract east hours modulo 24",
            "mod sub add mod local 24 24 mod east 24 24",
            "(local-east)%24",
            "(local%24+24-east%24)%24",
        ),
        Api(
            "delay",
            "hour late:bool",
            "if late add five hours modulo 24, otherwise keep hour",
            "if late mod add mod hour 24 5 24 hour",
            "(hour+5)%24 if late else hour",
            "if late {(hour%24+5)%24} else {hour}",
        ),
        Api(
            "start",
            "hour",
            "round down to the start of the six-hour block",
            "mul div hour 6 6",
            "hour//6*6",
            "hour/6*6",
        ),
        Api(
            "next_block",
            "hour",
            "start of the following six-hour block, wrapping at midnight",
            "mod add mul div mod hour 24 6 6 6 24",
            "((hour//6+1)*6)%24",
            "(hour%24/6*6+6)%24",
        ),
        Api(
            "morning",
            "hour",
            "clip hour into the inclusive 6 through 11 window",
            "min 11 max 6 hour",
            "max(6,min(hour,11))",
            "hour.clamp(6,11)",
        ),
    ),
    Change(
        "Convert from UTC to local time.", "api.shift(hour, east)", lambda h, e, late: (h + e) % 24
    ),
    (
        Change(
            "Treat hour as UTC. Find the start of its six-hour block and convert that instant to local time. No feed delay.",
            "api.shift(api.start(hour), east)",
            lambda h, e, late: (h - h % 6 + e) % 24,
        ),
        Change(
            "Delay the UTC airing for a late feed. Report the first six-hour boundary strictly after the resulting local time.",
            "api.next_block(api.shift(api.delay(hour, late), east))",
            lambda h, e, late: (6 * ((h + e + 5 * late) // 6 + 1)) % 24,
        ),
        Change(
            "Treat hour as local time, clip it to the morning window, and return UTC for that scheduled hour. Ignore late.",
            "api.utc(api.morning(hour), east)",
            lambda h, e, late: (max(6, min(11, h)) - e) % 24,
        ),
        Change(
            "Convert the UTC schedule to local time. Clip to morning first. Delay that scheduled time only for the late feed.",
            "api.delay(api.morning(api.shift(hour, east)), late)",
            lambda h, e, late: (min(11, max(6, (h + e) % 24)) + 5 * late) % 24,
        ),
    ),
)

LIBRARY = App(
    "reading",
    "scheduling",
    "A reading-room reservation starts at tick start and lasts span ticks. The room closes at tick 24. A hold requests a two-tick buffer. Return a tick.",
    {"start": 23, "span": 8, "hold": None},
    "u8",
    (
        Api(
            "end",
            "start length",
            "start plus length, each limited to 100",
            "add min start 100 min length 100",
            "min(start,100)+min(length,100)",
            "start.min(100)+length.min(100)",
        ),
        Api("close", "tick", "cap at tick 24", "min tick 24", "min(tick,24)", "tick.min(24)"),
        Api(
            "buffer",
            "tick hold:bool",
            "when hold add two ticks, saturating",
            "if hold add min tick 253 2 tick",
            "min(255,tick+2) if hold else tick",
            "if hold {tick.saturating_add(2)} else {tick}",
        ),
        Api(
            "align",
            "tick",
            "round up to a multiple of four. Saturate at 252",
            "mul div add min tick 252 3 4 4",
            "min((tick+3)//4*4,252)",
            "tick.min(252).div_ceil(4)*4",
        ),
        Api(
            "length",
            "a b",
            "nonnegative length from a up to b",
            "if gt b a sub b a 0",
            "max(b-a,0)",
            "b.saturating_sub(a)",
        ),
        Api("one", "n", "at least one tick", "max 1 n", "max(1,n)", "n.max(1)"),
        Api(
            "mid",
            "a b",
            "floor average",
            "to_u8 div add to_u32 a to_u32 b 2",
            "(a+b)//2",
            "((a as u16+b as u16)/2) as u8",
        ),
    ),
    Change(
        "Return the uncapped end without a buffer.", "api.end(start, span)", lambda a, b, h: a + b
    ),
    (
        Change(
            "Return the end, charging at least one tick of duration and adding a buffer on hold. Never go past closing.",
            "api.close(api.buffer(api.end(start, api.one(span)), hold))",
            lambda a, b, h: min(24, a + max(1, b) + 2 * h),
        ),
        Change(
            "Report usable duration, excluding any time past closing. Ignore holds.",
            "api.length(start, api.close(api.end(start, span)))",
            lambda a, b, h: min(b, 24 - a),
        ),
        Change(
            "Round the start up to a four-tick boundary before booking. Keep the requested duration, clip the end at closing, and ignore holds.",
            "api.close(api.end(api.align(start), span))",
            lambda a, b, h: min(24, a + (-a) % 4 + b),
        ),
        Change(
            "Return the midpoint of the actual booking after clipping the end at closing. Round toward the start. Ignore holds.",
            "api.mid(start, api.close(api.end(start, span)))",
            lambda a, b, h: a + min(24 - a, b) // 2,
        ),
    ),
)

SCHEDULING = (RADIO, LIBRARY)
