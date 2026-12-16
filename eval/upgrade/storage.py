"""Retention, partitioning and storage budgets."""

from .corpus import Api, Feature, Project, add, cap, ceiling, divide, modulo, scale, shift


def replica(n, f):
    local = n // 8 + 2
    remote = (n // 16 + 1) * 3
    old = remote if f else local
    return (
        local,
        remote,
        old,
        (remote + local if f and n >= 128 else old),
        (old if n % 8 != 0 else old - 1),
    )


def cache(n, f):
    recent = (n % 32) // 2 + 2
    pinned = (n % 16) * 3
    old = pinned if f else recent
    return recent, pinned, old, (max(5, pinned) if f else recent), (0 if n in (0, 255) else old)


def bucket(n, f):
    primary = (n // 5) % 10
    backup = (n // 7) % 10
    old = backup if f else primary
    return (
        primary,
        backup,
        old,
        (old if not f or primary != backup else (backup + 1) % 10),
        (9 - old if n > 199 else old),
    )


def upload(n, f):
    plain = max(n - 3, 0) // 4
    zipped = min(67, (n + 2) // 3)
    old = zipped if f else plain
    return plain, zipped, old, (min(plain, zipped) if f else plain), (max(1, old) if n != 0 else 0)


def cases():
    yield Project(
        "replica",
        "storage",
        "A replicator estimates disk blocks for n records. flag selects a remote copy.",
        Api("local", "n // 8 + 2", "n / 8 + 2", 33),
        Api("remote", "(n // 16 + 1) * 3", "(n / 16 + 1) * 3", 48),
        (
            divide("groups", 8),
            add("metadata", 2, 31),
            divide("page", 16),
            add("index", 1, 15),
            scale("copies", 3, 16),
        ),
        ("groups metadata", "page index copies"),
        (
            Feature(
                "When a remote copy holds at least 128 records, include the local copy as well. Leave smaller and local-only copies unchanged.",
                "remote + local if flag and n >= 128 else (remote if flag else local)",
                "if flag && n >= 128 { remote + local } else if flag { remote } else { local }",
            ),
            Feature(
                "A record count divisible by eight, including zero, saves one block on the chosen copy. Never go below zero. Keep other sizes.",
                "max(1, remote if flag else local) - 1 if n % 8 == 0 else (remote if flag else local)",
                "if n % 8 == 0 { (if flag { remote } else { local }).saturating_sub(1) } else if flag { remote } else { local }",
            ),
        ),
        replica,
    )

    yield Project(
        "cache",
        "storage",
        "A cache chooses an expiry interval for key byte n. flag marks a pinned key.",
        Api("recent", "(n % 32) // 2 + 2", "(n % 32) / 2 + 2", 17),
        Api("pinned", "(n % 16) * 3", "(n % 16) * 3", 45),
        (
            modulo("section", 32),
            divide("half", 2, 31),
            add("jitter", 2, 15),
            modulo("slot", 16),
            scale("triple", 3, 15),
            modulo("bank", 17),
        ),
        ("section half jitter", "slot triple"),
        (
            Feature(
                "Pinned keys now have a minimum expiry interval of five. Keep higher intervals and leave all unpinned keys alone.",
                "max(5,pinned) if flag else recent",
                "if flag { pinned.max(5) } else { recent }",
            ),
            Feature(
                "Both ends of the key range are reserved. Give the first and last possible key bytes an interval of zero whether pinned or not. Keep all other intervals.",
                "0 if n == 0 or n == 255 else (pinned if flag else recent)",
                "if n == 0 || n == 255 { 0 } else if flag { pinned } else { recent }",
            ),
        ),
        cache,
    )

    yield Project(
        "bucket",
        "storage",
        "An index places record number n in one of ten partitions numbered zero to nine. flag selects the backup location.",
        Api("primary", "(n // 5) % 10", "(n / 5) % 10", 9),
        Api("backup", "(n // 7) % 10", "(n / 7) % 10", 9),
        (
            divide("file", 5),
            divide("volume", 7),
            divide("segment", 6),
            modulo("ring", 10),
            modulo("legacy", 9),
        ),
        ("file ring", "volume ring"),
        (
            Feature(
                "When both locations coincide, move only the backup to the next partition with wraparound. Do not change any other assignment.",
                "(backup+1) % 10 if flag and primary == backup else (backup if flag else primary)",
                "if flag && primary == backup { (backup + 1) % 10 } else if flag { backup } else { primary }",
            ),
            Feature(
                "Reverse the numbering of the selected partition for records 200 and above. Record numbers below 200 stay on their original partitions.",
                "9 - (backup if flag else primary) if n >= 200 else (backup if flag else primary)",
                "if n >= 200 { 9 - (if flag { backup } else { primary }) } else if flag { backup } else { primary }",
            ),
        ),
        bucket,
    )

    yield Project(
        "upload",
        "storage",
        "A file uploader computes a chunk count from size n. flag indicates that compression is enabled.",
        Api("plain", "(max(n,3) - 3) // 4", "n.saturating_sub(3) / 4", 63),
        Api("zipped", "min(67, 0 if n == 0 else (n-1) // 3 + 1)", "n.div_ceil(3).min(67)", 67),
        (
            shift("header", 3),
            divide("chunk", 4, 252),
            ceiling("part", 3),
            cap("ceiling", 67),
            cap("maximum", 68),
        ),
        ("header chunk", "part ceiling"),
        (
            Feature(
                "With compression enabled, fall back to the plain chunk count whenever compression needs more chunks. Keep the uncompressed choice.",
                "min(plain, zipped) if flag else plain",
                "if flag { plain.min(zipped) } else { plain }",
            ),
            Feature(
                "Always count at least one chunk for a nonempty file. A zero-byte file should still use no chunks. Otherwise preserve the current choice.",
                "max(1,zipped if flag else plain) if n > 0 else 0",
                "if n == 0 { 0 } else if flag { zipped.max(1) } else { plain.max(1) }",
            ),
        ),
        upload,
    )
