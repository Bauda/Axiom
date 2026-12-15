"""Fresh requirements-only change cases. Only the public part of a case goes to inference."""

import itertools
import random
import re
from dataclasses import dataclass, replace

from axiom.evaluate import run
from axiom.parse import parse
from axiom.projection import infix
from axiom.verify import verify

U = 2**32 - 1


@dataclass(frozen=True)
class Case:
    name: str
    family: str
    signature: str
    prior: str
    request: str
    oracle: object
    rust: str
    extra: tuple = ()

    @property
    def public(self):
        return [self.name, self.family, self.signature, self.prior, self.request]

    def base(self):
        d = parse(f"def {self.name} {self.signature} effects pure body ?")
        return infix(d, self.prior)

    def augmented(self):
        d = self.base()
        return replace(d.put("?"), params=(*d.params, ("previous", d.ret)))


def family(tag):
    def item(name, signature, prior, request, oracle, rust, *extra):
        return Case(name, tag, signature, prior, request, oracle, rust, extra)

    return item


access = family("access")
tariff = family("tariff")
transition = family("transition")
wire = family("encoding")
limits = family("limits")

CASES = [
    access(
        "archive",
        "owner:bool reviewer:bool locked:bool -> bool",
        "owner or reviewer",
        "Once locked, an archive may be opened only by its owner.",
        lambda o, r, locked, p: o if locked else p,
        "if locked { owner } else { previous }",
    ),
    access(
        "guest",
        "invited:bool verified:bool guest:bool days:u32 -> bool",
        "invited and verified",
        "For a guest whose invitation is at most 3 days old, an invitation alone now suffices. Preserve the verification requirement for older invitations.",
        lambda i, v, g, d, p: i if g and d <= 3 else p,
        "if guest && days<=3 { invited } else { previous }",
    ),
    access(
        "notify",
        "subscribed:bool muted:bool emergency:bool local:bool -> bool",
        "subscribed and not muted",
        "Allow a local emergency through a mute, but never bypass subscription.",
        lambda s, m, e, local, p: s and (not m or (e and local)),
        "previous || (subscribed && emergency && local)",
    ),
    access(
        "kiosk",
        "staff:bool pin_ok:bool maintenance:bool remote:bool -> bool",
        "staff and pin_ok",
        "During maintenance reject remote access even for staff. Local users still need the old authorization.",
        lambda s, k, m, r, p: p and not (m and r),
        "previous && !(remote && maintenance)",
    ),
    access(
        "invoice",
        "paid:bool age:u32 partner:bool disputed:bool -> bool",
        "paid and age <= 30",
        "Partners with paid invoices may now download them through day 90 inclusive. A disputed invoice must always be refused for everyone.",
        lambda paid, a, b, d, p: not d and paid and a <= (90 if b else 30),
        "!disputed && (previous || (partner && paid && age<=90))",
    ),
    access(
        "expose",
        "public_item:bool editor:bool hidden:bool embargo:u32 -> bool",
        "public_item or editor",
        "While embargo is positive or the item is hidden, visibility is restricted to editors.",
        lambda v, e, h, b, p: e if b or h else p,
        "if hidden || embargo>0 { editor } else { previous }",
    ),
    access(
        "parcel",
        "valid:bool insured:bool pickup:bool weight:u32 -> bool",
        "valid and weight <= 5000",
        "Allow valid, insured pickup parcels up to and including 12000 grams, extending their existing weight limit.",
        lambda v, i, k, w, p: p or (v and i and k and w <= 12000),
        "previous || (valid && insured && pickup && weight<=12000)",
    ),
    access(
        "mirror",
        "trusted:bool signed:bool local:bool stale:bool -> bool",
        "trusted or signed",
        "A stale mirror must be local and satisfy the existing trust check. Fresh mirrors are unaffected.",
        lambda a, b, local, s, p: p and (local or not s),
        "previous && (!stale || local)",
    ),
    tariff(
        "platform_fee",
        "units:u32 sponsor:bool verified:bool -> u32",
        "min(units // 5, 800)",
        "For a verified sponsor reduce the old fee by 13 units without ever going below zero.",
        lambda n, s, v, p: max(p - 13, 0) if s and v else p,
        "if sponsor && verified { previous.saturating_sub(13) } else { previous }",
    ),
    tariff(
        "storage_fee",
        "blocks:u32 cold:bool -> u32",
        "min(blocks, 9000)",
        "Cold storage now pays one third of the old fee, rounded up to a whole unit.",
        lambda n, c, p: (p + 2) // 3 if c else p,
        "if cold { previous.div_ceil(3) } else { previous }",
    ),
    tariff(
        "seat_charge",
        "seats:u32 annual:bool nonprofit:bool -> u32",
        "min(seats, 600) * 12",
        "For an annual nonprofit plan deduct 12 per seat for at most the first two seats. Deduct nothing if there are no seats.",
        lambda n, a, b, p: max(0, p - 24) if a and b else p,
        "if annual && nonprofit { previous.saturating_sub(24) } else { previous }",
    ),
    tariff(
        "customs",
        "value:u32 foreign:bool insured:bool -> u32",
        "value // 25 if foreign else 0",
        "Add a flat insurance charge of 6 only on insured foreign shipments valued above 100.",
        lambda v, f, i, p: p + 6 if f and i and v > 100 else p,
        "if insured && foreign && value>100 { previous+6 } else { previous }",
    ),
    tariff(
        "rebate",
        "total:u32 visits:u32 promo:bool -> u32",
        "min(total // 20, 200)",
        "On promotion, at the tenth visit or later, double the existing rebate subject to a new ceiling of 275.",
        lambda t, v, m, p: min(275, p * 2) if v >= 10 and m else p,
        "if promo && visits>=10 { (previous*2).min(275) } else { previous }",
    ),
    tariff(
        "overage",
        "requests:u32 included:u32 trial:bool -> u32",
        "requests - included if requests > included else 0",
        "On a trial, waive the first 25 units of overage. No customer can receive a negative charge.",
        lambda r, i, t, p: max(0, r - i - (25 if t else 0)),
        "if trial { previous.saturating_sub(25) } else { previous }",
    ),
    tariff(
        "reward",
        "points:u32 gold:bool expired:bool -> u32",
        "points",
        "Expired accounts lose all points. Otherwise add 100 points to gold accounts, saturating at 4294967295.",
        lambda n, g, e, p: 0 if e else min(U, p + (100 if g else 0)),
        "if expired { 0 } else if gold { previous.saturating_add(100) } else { previous }",
    ),
    tariff(
        "transit",
        "distance:u32 peak:bool transfer:bool -> u32",
        "min(distance // 3, 1000) + 2",
        "Transfers now pay exactly 1 even at peak hours. Other peak rides pay a surcharge equal to half their old fare, rounded down.",
        lambda n, k, t, p: 1 if t else p + (p // 2 if k else 0),
        "if transfer { 1 } else if peak { previous+previous/2 } else { previous }",
    ),
    transition(
        "door",
        "state:u32 event:u32 jammed:bool -> u32",
        "1 if event == 1 else state",
        "Event 2 now closes the door to state 0, unless jammed, in which case stay in the input state.",
        lambda s, e, j, p: 0 if e == 2 and not j else p,
        "if event==2 && !jammed { 0 } else { previous }",
    ),
    transition(
        "review",
        "phase:u32 command:u32 admin:bool -> u32",
        "2 if phase == 1 and command == 4 else phase",
        "Add an administrator-only reset command 9 that sends phases 2 and 3 back to phase 1.",
        lambda s, c, a, p: 1 if a and c == 9 and s in (2, 3) else p,
        "if admin && command==9 && matches!(phase,2|3) {1} else {previous}",
    ),
    transition(
        "batch",
        "pending:u32 accepted:bool flush:bool -> u32",
        "pending - 1 if accepted and pending > 0 else pending",
        "A flush always empties the queue, even when the item was rejected.",
        lambda n, a, f, p: 0 if f else p,
        "if flush { 0 } else { previous }",
    ),
    transition(
        "strike",
        "count:u32 failed:bool pardoned:bool -> u32",
        "min(count, 7) + 1 if failed else count",
        "A pardon clears old strikes before handling this event. A failure during a pardon still adds one new strike.",
        lambda n, f, a, p: (1 if f else 0) if a else p,
        "if pardoned { u32::from(failed) } else { previous }",
    ),
    transition(
        "cursor",
        "position:u32 length:u32 rewind:bool -> u32",
        "position + 1 if position < length else length",
        "On rewind, step back one from the input position with a floor at zero, then clamp to length.",
        lambda i, n, r, p: min(n, max(i - 1, 0)) if r else p,
        "if rewind { position.saturating_sub(1).min(length) } else { previous }",
    ),
    transition(
        "account",
        "balance:u32 credit:u32 frozen:bool -> u32",
        "balance",
        "Apply the credit only when unfrozen and the full new balance fits u32. On overflow leave the balance alone.",
        lambda b, c, f, p: b + c if not f and b + c <= U else p,
        "if frozen {previous} else {balance.checked_add(credit).unwrap_or(previous)}",
        (U - 2, 2, False),
        (U - 2, 3, False),
    ),
    transition(
        "lease_state",
        "state:u32 idle:u32 renewed:bool -> u32",
        "3 if idle >= 600 else state",
        "Renewals restore state 1 before expiry, including at exactly 600 seconds idle. Later renewal attempts cannot override expiry.",
        lambda s, i, r, p: 1 if r and i <= 600 else p,
        "if renewed && idle<=600 {1} else {previous}",
    ),
    transition(
        "level",
        "level_in:u32 command:u32 disabled:bool -> u32",
        "min(level_in, 15)",
        "When enabled, command 5 increases the already clamped level by one up to 15 and command 6 decreases it by one down to zero.",
        lambda n, c, d, p: p if d else min(15, max(0, p + {5: 1, 6: -1}.get(c, 0))),
        "if disabled {previous} else {match command {5=>(previous+1).min(15),6=>previous.saturating_sub(1),_=>previous}}",
    ),
    wire(
        "fold_case",
        "code:u32 fold:bool -> u32",
        "code",
        "When folding, map ASCII uppercase letters 65 through 90 inclusive to lowercase by adding 32.",
        lambda x, f, p: x + 32 if f and 65 <= x <= 90 else p,
        "if fold && (65..=90).contains(&code) { code+32 } else { previous }",
    ),
    wire(
        "tag",
        "flags:u32 urgent:bool -> u32",
        "flags",
        "For urgent items set bit 3, whose mask is 8, without disturbing other bits.",
        lambda x, u, p: x | 8 if u else p,
        "if urgent { flags | 8 } else { previous }",
    ),
    wire(
        "strip",
        "flags:u32 redact:bool -> u32",
        "flags",
        "When redaction is enabled, clear the low four bits and preserve every higher bit.",
        lambda x, r, p: x - (x % 16) if r else p,
        "if redact {flags & !15} else {previous}",
    ),
    wire(
        "nibble",
        "byte:u32 upper:bool -> u32",
        "byte % 16",
        "For valid bytes 0 through 255, return the high nibble instead when upper is true. Invalid inputs still use the old rule.",
        lambda x, b, p: x >> 4 if b and x < 256 else p,
        "if upper && byte<=255 { byte>>4 } else { previous }",
    ),
    wire(
        "digit_value",
        "code:u32 hex_mode:bool -> u32",
        "code - 48 if 48 <= code <= 57 else 99",
        "In hex mode also decode uppercase A through F, codes 65 through 70, as values 10 through 15. Do not accept lowercase letters.",
        lambda x, h, p: int(chr(x), 16) if h and 65 <= x <= 70 else p,
        "if hex_mode && (65..=70).contains(&code) {code-55} else {previous}",
    ),
    wire(
        "temperature",
        "reading:u32 celsius:bool -> u32",
        "min(reading, 500)",
        "When celsius is true convert the already clamped value to Fahrenheit using floor of nine fifths of the value, then add 32.",
        lambda n, c, p: (9 * p) // 5 + 32 if c else p,
        "if celsius {previous*9/5+32} else {previous}",
    ),
    wire(
        "escape_size",
        "code:u32 quoted:bool -> u32",
        "1 if code <= 127 else 0",
        "In quoted mode replace the length with 2 for code 34 or 92, and with 6 for control codes below 32. Keep other lengths.",
        lambda x, q, p: (2 if x in (34, 92) else 6 if x < 32 else p) if q else p,
        "if !quoted {previous} else {match code {34|92=>2, 0..=31=>6, _=>previous}}",
    ),
    wire(
        "packed_date",
        "month:u32 day:u32 compact:bool -> u32",
        "0",
        "In compact mode and only for month 1 through 12 and day 1 through 31, return month times 32 plus day. Use these bounds for every month.",
        lambda m, d, c, p: m * 32 + d if c and 1 <= m <= 12 and 1 <= d <= 31 else p,
        "if compact && (1..=12).contains(&month) && (1..=31).contains(&day) {month*32+day} else {previous}",
    ),
    limits(
        "fanout",
        "jobs:u32 cores:u32 priority:bool -> u32",
        "min(jobs, cores)",
        "Priority jobs may additionally use two virtual cores. The result cannot exceed jobs, including at the largest u32 core count.",
        lambda n, k, f, p: min(n, k + (2 if f else 0)),
        "if priority {jobs.min(cores.saturating_add(2))} else {previous}",
    ),
    limits(
        "thumbnail",
        "width:u32 height:u32 preview:bool -> bool",
        "width > 0 and height > 0",
        "For preview, additionally require an area of at most 4096 pixels. Retain all original validity checks.",
        lambda w, h, f, p: p and (not f or w * h <= 4096),
        "previous && (!preview || u64::from(width)*u64::from(height)<=4096)",
        (64, 64, True),
        (65, 64, True),
        (0, U, True),
    ),
    limits(
        "expedite",
        "days:u32 holiday:bool rush:bool -> u32",
        "min(days, 30) + (2 if holiday else 0)",
        "A rush order skips the holiday surcharge and uses half the capped base days rounded up. Still cap the base at 30 days.",
        lambda n, h, r, p: (min(n, 30) + 1) // 2 if r else p,
        "if rush {days.min(30).div_ceil(2)} else {previous}",
    ),
    limits(
        "fence",
        "start:u32 end:u32 tolerant:bool -> bool",
        "start < end",
        "Tolerant mode also admits equal endpoints except when both equal the reserved sentinel 4294967295.",
        lambda a, b, t, p: p or (t and a == b and a != U),
        "previous || (tolerant && start==end && start!=u32::MAX)",
    ),
    limits(
        "rotation",
        "hour:u32 offset:u32 enabled:bool -> u32",
        "hour % 24",
        "If enabled, advance by the given unsigned offset modulo 24. Very large offsets must work.",
        lambda h, x, f, p: (h + x) % 24 if f else p,
        "if enabled {(previous+offset%24)%24} else {previous}",
    ),
    limits(
        "top_up",
        "amount:u32 capacity:u32 free:bool -> u32",
        "min(amount, capacity)",
        "Free customers now get at most one quarter of capacity, rounded down. Never award more than the requested amount.",
        lambda a, c, f, p: min(a, c // 4 if f else c),
        "if free {amount.min(capacity/4)} else {previous}",
    ),
    limits(
        "retention",
        "requested:u32 audit:bool temporary:bool -> u32",
        "min(requested, 365)",
        "Audit mode imposes a minimum of 90 days. Non-audit temporary records have a maximum of 7 days. The global maximum is unchanged.",
        lambda x, a, t, p: max(90, p) if a else min(7, p) if t else p,
        "if audit {previous.max(90)} else if temporary {previous.min(7)} else {previous}",
    ),
    limits(
        "sequence",
        "number:u32 reset:bool -> u32",
        "number",
        "On reset, start at 1. Otherwise advance to the next sequence number, wrapping from 4294967295 to 1 without ever emitting zero.",
        lambda n, r, p: 1 if r or n == U else n + 1,
        "if reset || number==u32::MAX {1} else {number+1}",
    ),
]


def vectors(task):
    """Fixed edge grids, nearby pairs, seeded random words and explicit boundary cases."""
    d = task.base()
    seed = int.from_bytes(task.name.encode("ascii"), "big")
    rng = random.Random(31037 + seed)
    constants = set(map(int, re.findall(r"(?<![A-Za-z0-9])\d+", task.prior + " " + task.request)))
    landmarks = {
        0,
        1,
        2,
        3,
        4,
        5,
        7,
        8,
        9,
        10,
        11,
        15,
        16,
        23,
        31,
        32,
        63,
        64,
        100,
        255,
        256,
        2**31,
        U - 1,
        U,
        *constants,
    }
    words = sorted({n + j for n in landmarks for j in (-1, 0, 1) if 0 <= n + j <= U})
    grid = words if d.types.count("u32") > 1 else sorted(set(range(512)) | set(words))
    values = set(itertools.product(*[grid if t == "u32" else (False, True) for t in d.types]))
    for _ in range(768):
        values.add(
            tuple(rng.getrandbits(32) if t == "u32" else bool(rng.getrandbits(1)) for t in d.types)
        )
    for n in words:
        for i in (-2, -1, 0, 1, 2):
            for flag in (False, True):
                row = [
                    min(U, max(0, n + j * i)) if t == "u32" else flag for j, t in enumerate(d.types)
                ]
                values.add(tuple(row))
    values.update(task.extra)
    return sorted(values)


def prepared(task):
    d = task.base()
    proof = verify(d)
    if proof["status"] != "proved":
        raise RuntimeError((task.name, proof))
    rows = vectors(task)
    augmented = [(*xs, run(d, xs)) for xs in rows]
    expected = [task.oracle(*xs) for xs in augmented]
    ty = bool if d.ret == "bool" else int
    if not all(type(v) is ty and 0 <= v <= U for v in expected):
        raise RuntimeError("invalid reference")
    changed = sum(x[-1] != y for x, y in zip(augmented, expected, strict=True))
    if not 0 < changed < len(rows):
        raise RuntimeError(task.name + " lacks a change or a preservation case")
    return rows, augmented, expected
