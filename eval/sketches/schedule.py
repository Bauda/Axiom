"""Scheduling changes to recurrence, staffing, a batch timer and event overlap."""

from ..rewire.corpus import Api, App, Change
from .catalog import ADD, BOTH, EITHER, MAX, MIN, MORE, ONLY, PICK, SAME, SUB, UNLESS

ROTATION = App(
    "circulation",
    "scheduling",
    "A mobile library visits once per week. Day zero is Monday. Today is the current weekday. Stop is the usual weekday for the destination. Holiday means the scheduled visit moves one day later.",
    {"today": 6, "stop": 6, "holiday": None},
    "u8",
    (
        Api(
            "wait",
            "start end",
            "number of days forward from start to end modulo seven, allowing zero",
            "mod sub add mod end 7 7 mod start 7 7",
            "(end-start)%7",
            "(end%7+7-start%7)%7",
        ),
        Api(
            "tomorrow",
            "day",
            "next weekday number, wrapping Sunday to Monday",
            "mod add mod day 7 1 7",
            "(day+1)%7",
            "(day%7+1)%7",
        ),
        Api(
            "weekday",
            "day",
            "if on a weekend shift to Monday, else keep the day, all modulo seven",
            "if ge mod day 7 5 0 mod day 7",
            "day%7 if day%7<5 else 0",
            "if day%7>=5 {0} else {day%7}",
        ),
        Api(
            "strict",
            "duration",
            "seven if zero, otherwise the duration",
            "if eq duration 0 7 duration",
            "duration or 7",
            "if duration==0 {7} else {duration}",
        ),
        PICK,
        ONLY,
        MIN,
    ),
    Change(
        "Days to the usual visit, possibly today. Ignore holiday shifts.",
        "api.wait(today, stop)",
        lambda d, s, h: (s - d) % 7,
    ),
    (
        Change(
            "Account for the holiday shift and then shift any weekend visit to Monday. Report days from today, zero if the visit is today.",
            "api.wait(today, api.weekday(api.pick(holiday, api.tomorrow(stop), stop)))",
            lambda d, s, h: ((0 if (s + h) % 7 > 4 else s + h) - d) % 7,
        ),
        Change(
            "Report days to the next visit strictly after today. Apply the holiday delay, but allow weekend visits.",
            "api.strict(api.wait(today, api.pick(holiday, api.tomorrow(stop), stop)))",
            lambda d, s, h: (s + int(h) - d - 1) % 7 + 1,
        ),
    ),
)
SHIFT = App(
    "handoff",
    "scheduling",
    "Calculate paid overlap minutes for two teams. Scheduled is the planned handoff duration, late is minutes missed by the arriving team, remote indicates a video handoff.",
    {"scheduled": 30, "late": 15, "remote": None},
    "u8",
    (
        Api(
            "floor_five",
            "minutes",
            "round down to a multiple of five",
            "mul div minutes 5 5",
            "minutes//5*5",
            "minutes/5*5",
        ),
        Api(
            "setup",
            "minutes",
            "first two minutes are unpaid, stopping at zero",
            "sub minutes min minutes 2",
            "max(0,minutes-2)",
            "minutes.saturating_sub(2)",
        ),
        Api(
            "guarantee",
            "minutes",
            "pay at least eight minutes",
            "max minutes 8",
            "max(8,minutes)",
            "minutes.max(8)",
        ),
        SUB,
        MAX,
        PICK,
        MIN,
    ),
    Change(
        "Pay only actual overlap, the planned duration less the lateness down to zero.",
        "api.remove(scheduled, late)",
        lambda n, late, r: max(n - late, 0),
    ),
    (
        Change(
            "For video calls, deduct the two-minute setup from actual overlap. Round the resulting paid time down to whole five-minute blocks for everyone.",
            "api.floor_five(api.remove(api.pick(remote, api.setup(scheduled), scheduled), late))",
            lambda n, late, r: max(0, n - late - 2 * r) // 5 * 5,
        ),
        Change(
            "Pay actual overlap but guarantee eight minutes on site. Never pay more than was scheduled, including for very short shifts.",
            "api.lower(scheduled, api.pick(remote, api.remove(scheduled, late), api.guarantee(api.remove(scheduled, late))))",
            lambda n, late, r: min(n, max(n - late, 0 if r else 8)),
        ),
    ),
)
BATCH = App(
    "packing",
    "scheduling",
    "A packing lane runs in batches. Jobs is the queue length, warmup is an initial delay in ticks, express requests the faster lane. Return total ticks.",
    {"jobs": 31, "warmup": 9, "express": None},
    "u8",
    (
        Api(
            "batches",
            "jobs",
            "number of batches with four jobs each, including a partial last one",
            "add div jobs 4 if eq mod jobs 4 0 0 1",
            "(jobs+3)//4",
            "jobs.div_ceil(4)",
        ),
        Api(
            "service",
            "n",
            "two ticks per batch, capped at 255",
            "if gt n 127 255 mul n 2",
            "min(n*2,255)",
            "n.saturating_mul(2)",
        ),
        Api(
            "first",
            "n",
            "drop the first batch from the count, never negative",
            "if eq n 0 0 sub n 1",
            "max(0,n-1)",
            "n.saturating_sub(1)",
        ),
        Api(
            "occupied", "jobs", "there is at least one job", "gt jobs 0", "jobs>0", "jobs>0", "bool"
        ),
        ADD,
        ONLY,
        PICK,
    ),
    Change(
        "Charge the initial delay plus two ticks per batch even with a partial batch.",
        "api.combine(warmup, api.service(api.batches(jobs)))",
        lambda j, w, e: w + 2 * ((j + 3) // 4),
    ),
    (
        Change(
            "Run the first batch during warmup, entirely covered by the delay. Charge no time at all for an empty queue. Ignore the lane flag.",
            "api.combine(api.only(warmup, api.occupied(jobs)), api.service(api.first(api.batches(jobs))))",
            lambda j, w, e: w + 2 * ((j - 1) // 4) if j else 0,
        ),
        Change(
            "Keep charging warmup even with no jobs. Express batches cost one tick each, ordinary batches still cost two.",
            "api.combine(warmup, api.pick(express, api.batches(jobs), api.service(api.batches(jobs))))",
            lambda j, w, e: w + (2 - e) * ((j + 3) // 4),
        ),
    ),
)
EVENT = App(
    "slots",
    "scheduling",
    "Can a room reservation be accepted? Start and finish are slot boundaries for the request. Until is the first free slot after an existing booking. Staff indicates permission to waive some constraints. Times never wrap.",
    {"start": 10, "finish": 10, "until": 10, "staff": None},
    "bool",
    (
        Api(
            "setup",
            "until",
            "first slot after a one-slot cleaning break, capped at 255",
            "if eq until 255 255 add until 1",
            "min(255,until+1)",
            "until.saturating_add(1)",
        ),
        Api(
            "fits",
            "start first",
            "start is at or after first",
            "ge start first",
            "start>=first",
            "start>=first",
            "bool",
        ),
        Api(
            "short",
            "start finish",
            "a positive duration of at most three slots",
            "and lt start finish le sub finish start 3",
            "0<finish-start<=3",
            "start < finish && finish-start<=3",
            "bool",
        ),
        BOTH,
        EITHER,
        MORE,
        SAME,
        UNLESS,
    ),
    Change(
        "Accept a positive duration starting at or after the first free slot. Ignore staff status.",
        "api.both(api.above(finish, start), api.fits(start, until))",
        lambda s, f, u, o: u <= s < f,
    ),
    (
        Change(
            "Limit all bookings to three slots with positive length. Require a one-slot cleaning break before the new booking. Staff may waive that break but cannot overlap.",
            "api.both(api.short(start, finish), api.either(api.above(start, until), api.both(staff, api.same(start, until))))",
            lambda s, f, u, o: 1 <= f - s <= 3 and s >= u + int(not o),
        ),
        Change(
            "Only accept a positive duration starting exactly at the first free slot. Allow longer than three slots only on staff override.",
            "api.both(api.same(start, until), api.either(api.short(start, finish), api.both(staff, api.above(finish, start))))",
            lambda s, f, u, o: s == u and f > s and (o or f <= s + 3),
        ),
    ),
)

SCHEDULE = (ROTATION, SHIFT, BATCH, EVENT)
