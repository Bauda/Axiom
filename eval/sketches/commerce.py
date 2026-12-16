"""Deposits, fare caps, subscriptions and stock decisions."""

from ..rewire.corpus import Api, App, Change
from .catalog import ADD, BOTH, EITHER, MAX, MIN, MORE, ONLY, PICK, SUB, UNLESS, ZERO

BOTTLES = App(
    "empties",
    "commerce",
    "Credit returned bottles. Count includes any cracked bottles. The member flag belongs to the customer.",
    {"count": 21, "cracked": 10, "member": None},
    "u8",
    (
        Api(
            "refund",
            "bottles",
            "three credits per bottle, at most 60",
            "mul min bottles 20 3",
            "min(60,3*bottles)",
            "bottles.min(20)*3",
        ),
        Api(
            "trays",
            "bottles",
            "count complete trays of four",
            "div bottles 4",
            "bottles//4",
            "bottles/4",
        ),
        Api(
            "extra",
            "credit",
            "two extra credits, capped at 255",
            "if gt credit 253 255 add credit 2",
            "min(255,credit+2)",
            "credit.saturating_add(2)",
        ),
        SUB,
        ONLY,
        ADD,
        PICK,
    ),
    Change(
        "Pay a deposit for every bottle counted.",
        "api.refund(count)",
        lambda n, c, m: min(3 * n, 60),
    ),
    (
        Change(
            "Discard cracked bottles first, down to zero. Members also get one credit per complete tray of sound bottles, outside the refund cap.",
            "api.combine(api.refund(api.remove(count, cracked)), api.only(api.trays(api.remove(count, cracked)), member))",
            lambda n, c, m: min(max(3 * n - 3 * c, 0), 60) + (max(n - c, 0) // 4 if m else 0),
        ),
        Change(
            "Keep counting all bottles. After capping the refund, deduct one credit per cracked bottle for nonmembers only. Never return negative credit.",
            "api.pick(member, api.refund(count), api.remove(api.refund(count), cracked))",
            lambda n, c, m: max(0, min(60, n * 3) - (0 if m else c)),
        ),
    ),
)
RIDES = App(
    "fares",
    "commerce",
    "Return the next debit in tokens. Fare is the standard trip price and paid is what the passenger has already spent today. The youth flag selects a child account.",
    {"fare": 15, "paid": 24, "youth": None},
    "u8",
    (
        Api(
            "room",
            "paid",
            "tokens below the daily cap of 18, zero at or above the cap",
            "sub 18 min paid 18",
            "max(0,18-paid)",
            "18u8.saturating_sub(paid)",
        ),
        Api(
            "child",
            "fare",
            "half fare rounded up",
            "add div fare 2 mod fare 2",
            "(fare+1)//2",
            "fare.div_ceil(2)",
        ),
        Api(
            "transfer",
            "fare",
            "waive up to four tokens",
            "sub fare min fare 4",
            "max(0,fare-4)",
            "fare.saturating_sub(4)",
        ),
        PICK,
        MIN,
        SUB,
        MAX,
    ),
    Change(
        "Charge the standard fare up to the remaining daily allowance.",
        "api.lower(fare, api.room(paid))",
        lambda f, p, y: min(f, max(18 - p, 0)),
    ),
    (
        Change(
            "Apply the child price to youth fares before enforcing the daily cap. Leave other fares alone.",
            "api.lower(api.pick(youth, api.child(fare), fare), api.room(paid))",
            lambda f, p, y: max(0, min((f + 1) // 2 if y else f, 18 - p)),
        ),
        Change(
            "Every passenger receives a transfer waiver. For youth accounts only, count half of past spending rounded up against the cap. Charge as much of the remaining fare as the cap allows.",
            "api.lower(api.transfer(fare), api.room(api.pick(youth, api.child(paid), paid)))",
            lambda f, p, y: max(0, min(f - 4, 18 - ((p + 1) // 2 if y else p))),
        ),
    ),
)
TRIAL = App(
    "extension",
    "commerce",
    "Is a subscription eligible for an extension? Days is the number of remaining days, seats is the number of occupied seats, and grace and trial are independent account flags.",
    {"days": 18, "seats": 9, "grace": None, "trial": None},
    "bool",
    (
        Api(
            "closing", "days", "at most three days left", "le days 3", "days<=3", "days<=3", "bool"
        ),
        Api(
            "team",
            "seats",
            "at least five occupied seats",
            "ge seats 5",
            "seats>=5",
            "seats>=5",
            "bool",
        ),
        Api(
            "small",
            "seats",
            "one to four occupied seats",
            "and gt seats 0 lt seats 5",
            "0<seats<5",
            "seats>0 && seats<5",
            "bool",
        ),
        BOTH,
        EITHER,
        UNLESS,
        ZERO,
    ),
    Change(
        "Honor a grace flag or a closing subscription.",
        "api.either(grace, api.closing(days))",
        lambda d, s, g, t: g or d < 4,
    ),
    (
        Change(
            "For trials, the closing window is the only way in. Other accounts may also qualify by grace. Block teams of five or more in both cases.",
            "api.unless(api.either(api.closing(days), api.unless(grace, trial)), api.team(seats))",
            lambda d, s, g, t: s < 5 and (d <= 3 or (not t and g)),
        ),
        Change(
            "Allow all accounts with one to four seats while closing. Also allow a grace extension on the exact expiry day regardless of seats.",
            "api.either(api.both(api.small(seats), api.closing(days)), api.both(grace, api.empty(days)))",
            lambda d, s, g, t: (s in range(1, 5) and d < 4) or (d == 0 and g),
        ),
    ),
)
RESTOCK = App(
    "reorder",
    "commerce",
    "Should the warehouse place a new order? Onhand counts physical units, held counts reserved units, and target is the desired free stock. Inbound marks an open shipment.",
    {"onhand": 14, "held": 7, "target": 7, "inbound": None},
    "bool",
    (
        Api("low", "n", "fewer than three units", "lt n 3", "n<3", "n<3", "bool"),
        Api(
            "safety",
            "n",
            "target plus a two-unit buffer, capped at 255",
            "if gt n 253 255 add n 2",
            "min(n+2,255)",
            "n.saturating_add(2)",
        ),
        MORE,
        SUB,
        BOTH,
        EITHER,
        UNLESS,
    ),
    Change(
        "Reorder if the target exceeds physical stock and there is no open shipment.",
        "api.unless(api.above(target, onhand), inbound)",
        lambda n, h, t, p: t > n and not p,
    ),
    (
        Change(
            "Compare free stock with the original target unless a shipment is open. Free stock excludes reservations and cannot be negative. Always reorder if reservations exceed physical stock, even during a shipment.",
            "api.either(api.above(held, onhand), api.unless(api.above(target, api.remove(onhand, held)), inbound))",
            lambda n, h, t, p: h > n or (not p and n < t + h),
        ),
        Change(
            "With a shipment open, reorder exactly when physical stock is below three. Otherwise reorder if physical stock falls short of a target with its safety buffer. Ignore reservations.",
            "api.either(api.both(inbound, api.low(onhand)), api.unless(api.above(api.safety(target), onhand), inbound))",
            lambda n, h, t, p: n < (3 if p else t + 2),
        ),
    ),
)

COMMERCE = (BOTTLES, RIDES, TRIAL, RESTOCK)
