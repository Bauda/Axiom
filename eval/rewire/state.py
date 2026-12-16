"""One transition in a work queue and one in a lending cabinet."""

from .corpus import Api, App, Change

QUEUE = App(
    "dispatch",
    "state",
    "Should the queue dispatch a job? Age is ticks since enqueue. Depth counts waiting jobs including any held jobs. Priority and held are flags for this job.",
    {"age": 15, "depth": 8, "priority": None, "held": None},
    "bool",
    (
        Api("ready", "age", "age is at least 3", "ge age 3", "age>=3", "age>=3", "bool"),
        Api("urgent", "age", "age exceeds 9", "gt age 9", "age>9", "age>9", "bool"),
        Api(
            "busy",
            "depth",
            "queue depth is at least 6",
            "ge depth 6",
            "depth>=6",
            "depth>=6",
            "bool",
        ),
        Api("present", "n", "nonzero count", "ne n 0", "n!=0", "n!=0", "bool"),
        Api(
            "unless",
            "allow:bool veto:bool",
            "allow and no veto",
            "and allow not veto",
            "allow and not veto",
            "allow && !veto",
            "bool",
        ),
        Api(
            "require",
            "left:bool right:bool",
            "both flags must be true",
            "and left right",
            "left and right",
            "left && right",
            "bool",
        ),
        Api(
            "either",
            "left:bool right:bool",
            "at least one flag is true",
            "or left right",
            "left or right",
            "left || right",
            "bool",
        ),
    ),
    Change(
        "Dispatch ready jobs unless held.",
        "api.unless(api.ready(age), held)",
        lambda a, d, p, h: a >= 3 and not h,
    ),
    (
        Change(
            "Priority bypasses the wait for readiness. Holds still veto every job, regardless of depth.",
            "api.unless(api.either(api.ready(age), priority), held)",
            lambda a, d, p, h: (a > 2 or p) and not h,
        ),
        Change(
            "Only dispatch with at least one queued job. Demand priority or urgency. A hold always blocks dispatch.",
            "api.unless(api.require(api.present(depth), api.either(priority, api.urgent(age))), held)",
            lambda a, d, p, h: d > 0 and (p or a >= 10) and not h,
        ),
        Change(
            "While busy, only urgent jobs may pass. Otherwise allow any ready job. Always respect holds.",
            "api.unless(api.either(api.urgent(age), api.unless(api.ready(age), api.busy(depth))), held)",
            lambda a, d, p, h: (a > 9 if d >= 6 else a >= 3) and not h,
        ),
        Change(
            "A job must be ready. Priority jobs can now bypass a hold, other jobs cannot. Ignore queue depth.",
            "api.require(api.ready(age), api.either(priority, api.unless(api.ready(age), held)))",
            lambda a, d, p, h: a >= 3 and (not h or p),
        ),
    ),
)

LOCKERS = App(
    "lockers",
    "state",
    "A cabinet tracks open loans. Outstanding is the count before this batch. Incoming is the number of items brought to the desk. Return the updated count or the requested statistic.",
    {"outstanding": 15, "incoming": 10, "returning": None, "closed": None},
    "u8",
    (
        Api(
            "take",
            "n k",
            "increase n by k, saturate at 255",
            "if gt k sub 255 n 255 add n k",
            "min(n+k,255)",
            "n.saturating_add(k)",
        ),
        Api(
            "give",
            "n k",
            "decrease n by k with a floor of zero",
            "if gt k n 0 sub n k",
            "max(n-k,0)",
            "n.saturating_sub(k)",
        ),
        Api("ceiling", "n", "cap at the 12-loan limit", "min n 12", "min(n,12)", "n.min(12)"),
        Api(
            "choose",
            "flag:bool yes no",
            "yes for a true flag, no otherwise",
            "if flag yes no",
            "yes if flag else no",
            "if flag {yes} else {no}",
        ),
        Api(
            "freeze",
            "closed:bool count",
            "zero when closed, count otherwise",
            "if closed 0 count",
            "0 if closed else count",
            "if closed {0} else {count}",
        ),
        Api("smaller", "n k", "smaller count", "min n k", "min(n,k)", "n.min(k)"),
        Api(
            "room",
            "n",
            "free capacity under the 12-loan limit, never negative",
            "sub 12 min n 12",
            "max(0,12-n)",
            "12_u8.saturating_sub(n)",
        ),
    ),
    Change(
        "Treat every batch as new loans and report the total.",
        "api.take(outstanding, incoming)",
        lambda n, k, r, c: n + k,
    ),
    (
        Change(
            "Subtract incoming items when returning, with a zero floor. Otherwise accept new loans only while open. Do not impose a ceiling.",
            "api.choose(returning, api.give(outstanding, incoming), api.take(outstanding, api.freeze(closed, incoming)))",
            lambda n, k, r, c: max(0, n - k) if r else n + (0 if c else k),
        ),
        Change(
            "Audit mode. Report remaining room after a hypothetical return of the incoming count, even while closed. Ignore the returning flag.",
            "api.room(api.give(outstanding, incoming))",
            lambda n, k, r, c: max(0, 12 - max(0, n - k)),
        ),
        Change(
            "Report how many new requests can be accepted. Never exceed the free room or incoming count. Closed cabinets accept none. Ignore returning.",
            "api.freeze(closed, api.smaller(api.room(outstanding), incoming))",
            lambda n, k, r, c: 0 if c else max(0, min(12 - n, k)),
        ),
        Change(
            "Always process both directions. Cap the final open loans at twelve even if the opening balance was higher. Ignore closed.",
            "api.ceiling(api.choose(returning, api.give(outstanding, incoming), api.take(outstanding, incoming)))",
            lambda n, k, r, c: min(12, max(0, n - k if r else n + k)),
        ),
    ),
)

STATE = (QUEUE, LOCKERS)
