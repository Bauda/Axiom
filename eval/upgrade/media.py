"""Media conversion, audio levels and image layout."""

from .corpus import Api, Feature, Project, add, cap, ceiling, divide, modulo, scale, shift


def sprite(n, f):
    left = 11 * (n & 7)
    top = 11 * ((n >> 3) & 7)
    offset = top if f else left
    return left, top, offset, (offset if n < 64 else 0), (77 - top if f else left)


def mixer(n, f):
    normal = min(45, (n + 3) // 4)
    booth = 9 + n // 8
    gain = booth if f else normal
    return normal, booth, gain, (0 if n < 3 else gain), (max(0, gain - 4) if n >= 180 else gain)


def focus(n, f):
    closeup = max(0, (n - 20) // 2)
    wide = min(n // 4, 43)
    old = wide if f else closeup
    return (
        closeup,
        wide,
        old,
        (wide if f else min(closeup, wide)),
        ((closeup + wide) // 2 if n in range(90, 141) else old),
    )


def ink(n, f):
    first = 4 * (n & 31)
    second = 16 * (n >> 5) + 1
    old = second if f else first
    return first, second, old, (first if f and n >= 192 else old), (0 if old == 0 else 128 - old)


def cases():
    yield Project(
        "sprite",
        "media",
        "An icon sheet repeats a grid of 64 sprites. n is the sprite index. flag requests a vertical coordinate.",
        Api("left", "11 * (n % 8)", "11 * (n % 8)", 77),
        Api("top", "((n // 8) % 8) * 11", "((n / 8) % 8) * 11", 77),
        (
            modulo("cell", 8),
            scale("pitch", 11, 7),
            divide("row", 8),
            modulo("page", 64),
            scale("small", 9, 7),
        ),
        ("cell pitch", "row cell pitch"),
        (
            Feature(
                "The sheet now has one page. Any index outside its first 64 entries should report zero on either axis. Preserve valid coordinates.",
                "0 if n >= 64 else (top if flag else left)",
                "if n >= 64 { 0 } else if flag { top } else { left }",
            ),
            Feature(
                "Reflect the grid vertically. The top coordinate zero becomes 77 and 77 becomes zero, inverting every intermediate distance. Keep horizontal values.",
                "77 - top if flag else left",
                "if flag { 77 - top } else { left }",
            ),
        ),
        sprite,
    )

    yield Project(
        "mixer",
        "media",
        "An audio mixer chooses a gain from dial reading n. flag selects the booth output.",
        Api("normal", "min(45, 0 if n == 0 else (n-1)//4 + 1)", "n.div_ceil(4).min(45)", 45),
        Api("booth", "9 + n // 8", "9 + n / 8", 40),
        (
            ceiling("quarter", 4),
            divide("bank", 8),
            add("headroom", 9, 31),
            cap("ceiling", 45),
            divide("steps", 4),
        ),
        ("quarter ceiling", "bank headroom"),
        (
            Feature(
                "Mute dial positions zero through two on both outputs, preserving all other settings.",
                "0 if n < 3 else (booth if flag else normal)",
                "if n < 3 { 0 } else if flag { booth } else { normal }",
            ),
            Feature(
                "At dial readings of 180 and up, reduce the chosen gain by four, flooring at zero. Keep lower readings unchanged.",
                "max(4, booth if flag else normal) - 4 if n >= 180 else (booth if flag else normal)",
                "if n >= 180 { (if flag { booth } else { normal }).saturating_sub(4) } else if flag { booth } else { normal }",
            ),
        ),
        mixer,
    )

    yield Project(
        "focus",
        "media",
        "A camera computes the crop offset from a distance sample n. flag means a wide-angle lens.",
        Api("closeup", "(max(n, 20) - 20) // 2", "n.saturating_sub(20) / 2", 117),
        Api("wide", "min(n, 172) // 4", "n.min(172) / 4", 43),
        (
            shift("bias", 20),
            cap("frame", 172),
            divide("half", 2, 235),
            divide("small", 4, 172),
            shift("origin", 21),
        ),
        ("bias half", "frame small"),
        (
            Feature(
                "Clip the closeup crop to the wide-angle offset whenever closeup goes farther. Keep every wide-angle request unchanged.",
                "wide if flag else min(wide, closeup)",
                "if flag { wide } else { wide.min(closeup) }",
            ),
            Feature(
                "From distance 90 through 140 inclusive, use the average of both offsets rounded down for either lens. Outside this band keep the original offset.",
                "(closeup + wide) // 2 if 90 <= n <= 140 else (wide if flag else closeup)",
                "if n >= 90 && n <= 140 { (wide + closeup) / 2 } else if flag { wide } else { closeup }",
            ),
        ),
        focus,
    )

    yield Project(
        "ink",
        "media",
        "A display controller splits a byte n into ink channels. flag selects the accent channel.",
        Api("base", "4 * (n % 32)", "4 * (n % 32)", 124),
        Api("accent", "(n // 32) * 16 + 1", "(n / 32) * 16 + 1", 113),
        (
            modulo("sample", 32),
            divide("block", 32),
            scale("four", 4, 31),
            scale("step", 16, 7),
            add("offset", 1, 112),
        ),
        ("sample four", "block step offset"),
        (
            Feature(
                "Accent is unavailable in the highest quarter of byte codes. Route those accent requests to base. Preserve all earlier codes and base requests.",
                "accent if flag and n < 192 else base",
                "if flag && n < 192 { accent } else { base }",
            ),
            Feature(
                "Reverse the chosen ink strength by subtracting it from 128. Preserve transparent strength zero exactly.",
                "0 if (accent if flag else base) == 0 else 128 - (accent if flag else base)",
                "if flag { 128 - accent } else if base == 0 { 0 } else { 128 - base }",
            ),
        ),
        ink,
    )
