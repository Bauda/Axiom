"""Fare rules and printing invoices, in integer account units."""

from .corpus import Api, App, Change

FARES = App(
    "rail",
    "pricing",
    "Fare for a rail pass. Stops measure distance. Zones count border crossings. Member is a rider flag.",
    {"stops": 15, "zones": 5, "member": None},
    "u8",
    (
        Api(
            "distance",
            "n",
            "twice n, up to 200",
            "mul 2 min n 100",
            "2*min(n,100)",
            "n.min(100)*2",
            post="le result 200",
        ),
        Api(
            "border",
            "n",
            "three per zone, up to 150",
            "mul 3 min n 50",
            "3*min(n,50)",
            "n.min(50)*3",
        ),
        Api(
            "boarding",
            "fare",
            "add 5, saturating",
            "add min fare 250 5",
            "min(fare+5,255)",
            "fare.saturating_add(5)",
        ),
        Api(
            "charge",
            "a b",
            "sum two charges, each capped at 120",
            "add min a 120 min b 120",
            "min(a,120)+min(b,120)",
            "a.min(120)+b.min(120)",
        ),
        Api(
            "rebate",
            "fare eligible:bool",
            "halve for eligible riders, round down",
            "if eligible div fare 2 fare",
            "fare//2 if eligible else fare",
            "if eligible {fare/2} else {fare}",
        ),
        Api("day", "fare", "cap fare at 20", "min fare 20", "min(fare,20)", "fare.min(20)"),
        Api("higher", "a b", "larger fare", "max a b", "max(a,b)", "a.max(b)"),
    ),
    Change(
        "Charge the boarding fee plus the distance fare.",
        "api.boarding(api.distance(stops))",
        lambda s, z, m: 5 + s * 2,
    ),
    (
        Change(
            "Charge for border crossings as well. Limit the whole ticket including boarding to the day cap.",
            "api.day(api.boarding(api.charge(api.distance(stops), api.border(zones))))",
            lambda s, z, m: min(20, 5 + 2 * s + 3 * z),
        ),
        Change(
            "Give members half off the distance portion alone. Keep the full boarding charge for everyone.",
            "api.boarding(api.rebate(api.distance(stops), member))",
            lambda s, z, m: 5 + (s if m else 2 * s),
        ),
        Change(
            "Charge the larger of the border and distance fares, then board. Give members half off the total, rounded down.",
            "api.rebate(api.boarding(api.higher(api.border(zones), api.distance(stops))), member)",
            lambda s, z, m: (5 + max(3 * z, 2 * s)) // (2 if m else 1),
        ),
        Change(
            "Drop boarding. Add border charges to the distance price. Apply the member rebate first and cap the result at the day limit.",
            "api.day(api.rebate(api.charge(api.distance(stops), api.border(zones)), member))",
            lambda s, z, m: min(20, (s * 2 + z * 3) // (2 if m else 1)),
        ),
    ),
)

PRINT = App(
    "press",
    "pricing",
    "Invoice a print job in credits. Pages are printed on one or both sides. A grant is a credit balance.",
    {"pages": 32, "duplex": None, "grant": 9},
    "u8",
    (
        Api(
            "paper",
            "pages duplex:bool",
            "sheets needed. With duplex use ceiling(pages/2)",
            "if duplex add div pages 2 mod pages 2 pages",
            "(pages+1)//2 if duplex else pages",
            "if duplex {pages.div_ceil(2)} else {pages}",
        ),
        Api(
            "bundles",
            "sheets",
            "started groups of four sheets",
            "add div sheets 4 if eq mod sheets 4 0 0 1",
            "(sheets+3)//4",
            "sheets.div_ceil(4)",
            post="le result 64",
        ),
        Api(
            "fee",
            "units",
            "three credits per unit. Requires units <= 85",
            "mul units 3",
            "3 * units",
            "units * 3",
            pre="le units 85",
        ),
        Api(
            "credit",
            "cost grant",
            "deduct grant, never below zero",
            "if gt cost grant sub cost grant 0",
            "max(cost-grant,0)",
            "cost.saturating_sub(grant)",
            post="le result cost",
        ),
        Api("minimum", "cost", "charge at least six", "max 6 cost", "max(6,cost)", "cost.max(6)"),
        Api(
            "setup",
            "cost",
            "add two credits, saturating",
            "add min cost 253 2",
            "min(cost+2,255)",
            "cost.saturating_add(2)",
        ),
        Api(
            "both",
            "pages",
            "assume double sided even for a single sided job",
            "add div pages 2 mod pages 2",
            "(pages+1)//2",
            "pages.div_ceil(2)",
        ),
    ),
    Change("Charge three credits per page.", "api.fee(pages)", lambda p, d, g: p * 3),
    (
        Change(
            "Charge per started four-sheet bundle using the actual sides setting. Deduct the grant from that charge.",
            "api.credit(api.fee(api.bundles(api.paper(pages, duplex))), grant)",
            lambda p, d, g: max(0, 3 * ((p + (7 if d else 3)) // (8 if d else 4)) - g),
        ),
        Change(
            "The grant covers pages, not credits. Deduct covered pages first. Bill the rest at the old rate with a six-credit minimum.",
            "api.minimum(api.fee(api.credit(pages, grant)))",
            lambda p, d, g: max(6, 3 * (p - g)),
        ),
        Change(
            "Switch to a flat two-credit setup plus the price of single-sided page bundles. The grant can pay for setup too.",
            "api.credit(api.setup(api.fee(api.bundles(pages))), grant)",
            lambda p, d, g: max(0, 2 + 3 * ((p + 3) // 4) - g),
        ),
        Change(
            "Charge one credit per physical sheet. Apply the six-credit minimum before spending the grant. No setup.",
            "api.credit(api.minimum(api.paper(pages, duplex)), grant)",
            lambda p, d, g: max(0, max(6, (p + 1) // 2 if d else p) - g),
        ),
    ),
)

PRICING = (FARES, PRINT)
