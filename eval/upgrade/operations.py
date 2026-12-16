"""Operations and capacity planning."""

from .corpus import Api, Feature, Project, add, cap, ceiling, divide, modulo, scale, shift


def conveyor(n, f):
    small = (n + 8) // 9
    large = (n + 14) // 15
    prior = large if f else small
    return (
        small,
        large,
        prior,
        (prior + 1 if n > 0 and n % 3 == 0 else prior),
        (large if f or n > 90 else small),
    )


def parcels(n, f):
    wrap = min(n // 5, 20) + 4
    carton = min(n // 10, 12) * 3
    old = carton if f else wrap
    return (
        wrap,
        carton,
        old,
        (wrap + carton if f else wrap),
        (min(wrap, carton) if n >= 35 and n <= 75 else old),
    )


def shelves(n, f):
    front = 2 + 7 * (n % 9)
    rear = 1 + 3 * (n % 13)
    old = rear if f else front
    return front, rear, old, (old + 1 if old % 2 == 1 else old), (abs(front - rear) if f else old)


def fleet(n, f):
    planned = max(0, n - 30) // 6
    reserve = min(26, (n + 6) // 7)
    old = reserve if f else planned
    return (
        planned,
        reserve,
        old,
        (min(32, old + 2) if f else planned),
        (reserve if n >= 240 else planned),
    )


def cases():
    yield Project(
        "conveyor",
        "operations",
        "A depot counts containers for n parts. flag means large containers are available.",
        Api("small", "0 if n == 0 else (n - 1) // 9 + 1", "n.div_ceil(9)", 29),
        Api("large", "0 if n == 0 else (n - 1) // 15 + 1", "n.div_ceil(15)", 17),
        (
            ceiling("trays", 3),
            Api("stack", "0 if n == 0 else (n - 1) // 3 + 1", "n.div_ceil(3)", 29, 85),
            Api("cases", "0 if n == 0 else (n - 1) // 5 + 1", "n.div_ceil(5)", 17, 85),
            divide("row", 9),
            divide("bulk", 15),
        ),
        ("trays stack", "trays cases"),
        (
            Feature(
                "Include one extra container if the positive part count divides exactly into groups of three. No spare for zero or incomplete groups.",
                "(large if flag else small) + (1 if n != 0 and n % 3 == 0 else 0)",
                "(if flag { large } else { small }) + (if n != 0 && n % 3 == 0 { 1 } else { 0 })",
            ),
            Feature(
                "Always use the large-container count for loads above ninety parts. Preserve the existing choice for all smaller loads including ninety.",
                "large if flag or n > 90 else small",
                "if flag || n > 90 { large } else { small }",
            ),
        ),
        conveyor,
    )

    yield Project(
        "parcels",
        "operations",
        "A packing station calculates handling time from item weight n. flag indicates a carton.",
        Api("wrap", "min(n // 5, 20) + 4", "(n / 5).min(20) + 4", 24),
        Api("carton", "min(n // 10, 12) * 3", "(n / 10).min(12) * 3", 36),
        (
            divide("group", 5),
            divide("boxes", 10),
            cap("wrap_limit", 20),
            cap("tray_limit", 12),
            add("prepare", 4, 20),
            scale("passes", 3, 12),
        ),
        ("group wrap_limit prepare", "boxes tray_limit passes"),
        (
            Feature(
                "Cartons now require wrapping as well. Include both times for cartons and only wrapping time for other items.",
                "wrap + carton if flag else wrap",
                "if flag { wrap + carton } else { wrap }",
            ),
            Feature(
                "From weight 35 through 75 inclusive use the faster of the two packing methods regardless of the flag. Keep the rest.",
                "min(wrap, carton) if 35 <= n <= 75 else (carton if flag else wrap)",
                "if n >= 35 && n <= 75 { wrap.min(carton) } else if flag { carton } else { wrap }",
            ),
        ),
        parcels,
    )

    yield Project(
        "shelves",
        "operations",
        "A warehouse assigns a shelf position to bin code n. flag selects the rear aisle.",
        Api("front", "2 + 7 * (n % 9)", "2 + 7 * (n % 9)", 58),
        Api("rear", "1 + 3 * (n % 13)", "1 + 3 * (n % 13)", 37),
        (
            modulo("narrow", 9),
            modulo("long", 13),
            scale("aisle", 7, 8),
            scale("level", 3, 12),
            add("start", 2, 56),
            add("bay", 1, 36),
        ),
        ("narrow aisle start", "long level bay"),
        (
            Feature(
                "Positions must be even. Advance each odd assigned position by one and leave even positions alone.",
                "(rear + rear % 2) if flag else (front + front % 2)",
                "if flag { rear + rear % 2 } else { front + front % 2 }",
            ),
            Feature(
                "For the rear aisle show the distance between its position and the front position, regardless of which is higher. Still show the normal position for front requests.",
                "abs(rear - front) if flag else front",
                "if flag { rear.abs_diff(front) } else { front }",
            ),
        ),
        shelves,
    )

    yield Project(
        "fleet",
        "operations",
        "A fleet dispatcher estimates vans for a passenger count n. flag requests standby service.",
        Api("planned", "(max(n, 30) - 30) // 6", "n.saturating_sub(30) / 6", 37),
        Api("reserve", "min(26, 0 if n == 0 else (n-1) // 7 + 1)", "n.div_ceil(7).min(26)", 26),
        (
            shift("seats", 30),
            divide("coach", 6, 225),
            ceiling("van", 7),
            cap("capacity", 26),
            cap("limit", 25),
        ),
        ("seats coach", "van capacity"),
        (
            Feature(
                "Include two extra vans in standby estimates with an overall ceiling of 32 for standby. Leave planned service as it is.",
                "min(32, reserve + 2) if flag else planned",
                "if flag { (reserve + 2).min(32) } else { planned }",
            ),
            Feature(
                "Disregard the standby flag and switch to the reserve estimate only once passenger count reaches 240. For every lower count use planned service.",
                "reserve if n >= 240 else planned",
                "if n >= 240 { reserve } else { planned }",
            ),
        ),
        fleet,
    )
