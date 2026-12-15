"""Fresh application policy edits for the input-recalculation comparison."""

from dataclasses import dataclass

from .changes import Case


@dataclass(frozen=True)
class Revision(Case):
    original_rust: str = ""
    category: str = ""

    @property
    def public(self):
        return [*super().public, self.original_rust, self.category]


def family(tag):
    def item(name, params, prior, original_rust, category, change, oracle, rust, *extra):
        return Revision(
            name, tag, params, prior, change, oracle, rust, extra, original_rust, category
        )

    return item


access = family("access")
price = family("pricing")
events = family("events")
wire = family("wire")
batches = family("batches")


CASES = [
    access(
        "preview_card",
        "listed:bool author:bool reviewed:bool blocked:bool sandbox:bool -> bool",
        "(author or (listed and reviewed)) and not blocked",
        "(author || (listed && reviewed)) && !blocked",
        "input",
        "In the sandbox evaluate the ordinary preview rule as if the card were listed. All other checks still apply.",
        lambda flag, a, r, b, s, p: (a or (r and (flag or s))) and not b,
        "original(listed||sandbox,author,reviewed,blocked,sandbox)",
    ),
    access(
        "renew_badge",
        "verified:bool days:u32 warned:bool sponsor:bool emergency:bool -> bool",
        "verified and days <= 28 and (sponsor or not warned)",
        "verified && days<=28 && (sponsor || !warned)",
        "input",
        "An emergency suspends the effect of warnings for the first 7 days inclusive. It changes no other restriction.",
        lambda v, n, w, s, e, p: v and n <= 28 and (s or not w or (e and n <= 7)),
        "original(verified,days,warned && !(emergency && days<=7),sponsor,emergency)",
    ),
    access(
        "leave_room",
        "owner:bool signed:bool archived:bool busy:bool auto_close:bool -> bool",
        "not archived and (owner or (signed and not busy))",
        "!archived && (owner || (signed && !busy))",
        "input",
        "When auto_close is enabled, ignore ownership but leave the signed, busy and archive checks unchanged.",
        lambda o, s, a, b, c, p: not a and ((o and not c) or (s and not b)),
        "if auto_close {!archived && signed && !busy} else {previous}",
    ),
    access(
        "trial_entry",
        "age:u32 enabled:bool adult:bool verified:bool preview:bool -> bool",
        "enabled and verified and (age >= 18 or adult)",
        "enabled && verified && (age>=18 || adult)",
        "input",
        "Preview uses the normal rule on a simulated age of 17 and a verified account. Keep the actual enabled and adult flags.",
        lambda n, e, a, v, s, p: e and a if s else p,
        "original(if preview {17} else {age},enabled,adult,verified||preview,preview)",
    ),
    access(
        "bundle",
        "seats:u32 managed:bool approved:bool suspended:bool -> bool",
        "seats < 20 and (not managed or approved)",
        "seats<20 && (!managed || approved)",
        "output",
        "Reject suspended bundles in every case. Otherwise also allow approved managed bundles at exactly 20 seats.",
        lambda n, m, a, s, p: not s and (p or (n == 20 and m and a)),
        "!suspended && (previous || (seats==20 && managed && approved))",
    ),
    access(
        "validate_tag",
        "present:bool checked:bool manual:bool urgent:bool expired:bool -> bool",
        "present and (checked or manual)",
        "present && (checked || manual)",
        "output",
        "An expired tag is acceptable only if urgent and checked in addition to meeting every existing rule.",
        lambda s, c, m, u, e, p: p and (not e or (u and c)),
        "previous && (!expired || (urgent && checked))",
    ),
    access(
        "room_quota",
        "members:u32 hosts:u32 private_room:bool staffed:bool -> bool",
        "members <= 8 and hosts >= 1 and (not private_room or hosts >= 2)",
        "members<=8 && hosts>=1 && (!private_room || hosts>=2)",
        "output",
        "A staffed public room with at least two hosts may have up to 16 members. Preserve every earlier permission.",
        lambda m, h, r, s, p: p or (s and not r and h >= 2 and m <= 16),
        "previous || (staffed && !private_room && hosts>=2 && members<=16)",
    ),
    access(
        "queue_join",
        "paused:bool daily:u32 linked:bool suspended:bool invite:bool -> bool",
        "not suspended and not paused and linked and daily < 3",
        "!suspended && !paused && linked && daily<3",
        "output",
        "With an invite, a linked account that is not suspended may join even when paused or over quota, but only through daily count 6 inclusive.",
        lambda q, d, flag, s, i, p: p or (flag and not s and i and d <= 6),
        "previous || (linked && invite && !suspended && daily<=6)",
    ),
    price(
        "toll",
        "legs:u32 night:bool large:bool reroute:bool -> u32",
        "min(legs, 48) * (9 if large else 4) + (15 if night else 2)",
        "legs.min(48)*(if large {9} else {4}) + (if night {15} else {2})",
        "input",
        "A reroute makes the trip count as a daytime trip with one fewer leg, floored at zero. Apply both adjustments before ordinary billing.",
        lambda n, h, flag, r, p: min(48, max(n - 1, 0)) * (9 if flag else 4) + 2 if r else p,
        "if reroute {original(legs.saturating_sub(1),false,large,true)} else {previous}",
    ),
    price(
        "parcel_rate",
        "mass:u32 zone:u32 tracked:bool express:bool -> u32",
        "(min(mass, 900) + 4) // 5 + min(zone, 7) * 12 + (13 if tracked else 0)",
        "(mass.min(900)+4)/5+zone.min(7)*12+(if tracked {13} else {0})",
        "input",
        "Express service is always tracked and always billed in zone 5. Compute the normal rate with those inputs.",
        lambda n, z, t, e, p: (min(n, 900) + 4) // 5 + 73 if e else p,
        "if express {original(mass,5,true,express)} else {previous}",
    ),
    price(
        "audio_fee",
        "tracks:u32 seconds:u32 studio:bool demo:bool -> u32",
        "min(tracks, 80) * 7 + min(seconds, 6000) // 30 + (24 if studio else 0)",
        "tracks.min(80)*7+seconds.min(6000)/30+(if studio {24} else {0})",
        "input",
        "Bill demos at half their actual duration rounded down, before capping, and treat them as non-studio recordings. Keep track billing.",
        lambda t, n, s, d, p: min(t, 80) * 7 + min(n // 2, 6000) // 30 if d else p,
        "if demo {original(tracks,seconds/2,false,demo)} else {previous}",
        (80, 12000, True, True),
    ),
    price(
        "water",
        "litres:u32 local:bool meter:bool outage:bool -> u32",
        "(min(litres, 24000) // (40 if local else 20)) + (8 if meter else 27)",
        "litres.min(24000)/(if local {40} else {20}) + (if meter {8} else {27})",
        "input",
        "During an outage use 100 litres in the ordinary calculation for unmetered accounts only. Keep the original account type.",
        lambda n, flag, m, o, p: 100 // (40 if flag else 20) + 27 if o and not m else p,
        "if outage && !meter {original(100,local,meter,outage)} else {previous}",
    ),
    price(
        "paper",
        "pages:u32 duplex:bool recycled:bool -> u32",
        "(min(pages, 500) + 1) // 2 if duplex else min(pages, 500)",
        "if duplex {(pages.min(500)+1)/2} else {pages.min(500)}",
        "output",
        "Give recycled jobs a discount equal to a quarter of the old cost rounded down, with a maximum discount of 35.",
        lambda n, d, r, p: p - min(35, p // 4) if r else p,
        "if recycled {previous-(previous/4).min(35)} else {previous}",
    ),
    price(
        "concert",
        "tickets:u32 balcony:bool weekend:bool member:bool -> u32",
        "min(tickets, 16) * (32 if balcony else 48) + (6 if weekend else 0)",
        "tickets.min(16)*(if balcony {32} else {48}) + (if weekend {6} else {0})",
        "output",
        "Members buying at least 3 tickets save 18 in total. Every other member saves 5 in total. No final charge may go below zero.",
        lambda n, b, w, m, p: max(0, p - (18 if n >= 3 else 5)) if m else p,
        "if member {previous.saturating_sub(if tickets>=3 {18} else {5})} else {previous}",
    ),
    price(
        "housing",
        "nights:u32 region:u32 peak:bool group:bool -> u32",
        "min(nights, 30) * (20 + min(region, 15)) + (50 if peak else 0)",
        "nights.min(30)*(20+region.min(15))+(if peak {50} else {0})",
        "output",
        "For groups charge four fifths of the old amount, rounded down, with a floor of 25. Never increase a bill.",
        lambda n, r, h, g, p: min(p, max(25, 4 * p // 5)) if g else p,
        "if group {previous.min(25u32.max(previous*4/5))} else {previous}",
    ),
    price(
        "load_fee",
        "amount:u32 priority:bool member:bool waived:bool -> u32",
        "min(amount, 1800) // 6 + (39 if priority else 9)",
        "amount.min(1800)/6 + (if priority {39} else {9})",
        "output",
        "Waived loads cost zero. For all other loads, add 7 only to nonmembers using priority with amount less than 50.",
        lambda n, q, m, w, p: 0 if w else p + 7 if q and not m and n < 50 else p,
        "if waived {0} else if !member && priority && amount<50 {previous+7} else {previous}",
    ),
]

CASES.extend(
    [
        events(
            "advance",
            "phase:u32 queued:bool paused:bool done:bool resume:bool -> u32",
            "phase if paused else (9 if done else (3 if queued else 0))",
            "if paused {phase} else if done {9} else if queued {3} else {0}",
            "input",
            "Resume treats the step as unpaused and queued. A completed step still follows normal completion logic.",
            lambda n, q, b, d, r, p: (9 if d else 3) if r else p,
            "original(phase,queued||resume,paused&&!resume,done,resume)",
        ),
        events(
            "alarm",
            "level:u32 delay:u32 urgent:bool drill:bool -> u32",
            "4 if urgent else (3 if level >= 7 else (2 if delay >= 40 else 1))",
            "if urgent {4} else if level>=7 {3} else if delay>=40 {2} else {1}",
            "input",
            "In a drill, ignore urgency and double the level up to a maximum of 10. Run the normal alarm decision with that adjusted level.",
            lambda n, t, u, d, p: (3 if n >= 4 else 2 if t >= 40 else 1) if d else p,
            "if drill {original(level.min(5)*2,delay,false,true)} else {previous}",
        ),
        events(
            "move_token",
            "position:u32 stride:u32 reverse:bool bounce:bool -> u32",
            "((position % 24) + (24 - stride % 24 if reverse else stride % 24)) % 24",
            "(position%24 + (if reverse {24-stride%24} else {stride%24}))%24",
            "input",
            "On bounce, start at position 0 and move the same stride in the opposite direction.",
            lambda x, k, r, b, p: (k if r else -k) % 24 if b else p,
            "if bounce {original(0,stride,!reverse,true)} else {previous}",
        ),
        events(
            "remind",
            "elapsed:u32 muted:bool important:bool present:bool returned:bool -> bool",
            "present and (important or not muted) and elapsed >= (5 if important else 15)",
            "present && (important || !muted) && elapsed >= (if important {5} else {15})",
            "input",
            "When returned is true, treat the person as present and reduce elapsed by 3 with a floor at zero, then use the usual rule.",
            lambda n, m, i, h, r, p: ((i or not m) and n >= (8 if i else 18)) if r else p,
            "original(if returned {elapsed.saturating_sub(3)} else {elapsed},muted,important,present||returned,returned)",
        ),
        events(
            "scan_badge",
            "attempts:u32 valid:bool late:bool override_ok:bool -> u32",
            "1 if valid else (3 if attempts >= 4 else 2)",
            "if valid {1} else if attempts>=4 {3} else {2}",
            "output",
            "Late scans that used to give 1 now give 4 unless override_ok is true. An override may change a 2 into a 1 only when not late, and must do so then.",
            lambda a, v, flag, h, p: 4
            if p == 1 and flag and not h
            else 1
            if p == 2 and h and not flag
            else p,
            "match (previous,late,override_ok) {(1,true,false)=>4,(2,false,true)=>1,_=>previous}",
        ),
        events(
            "ramp",
            "heat:u32 enabled:bool rising:bool cooled:bool -> u32",
            "min(heat, 100) + (3 if rising else 0) if enabled else 0",
            "if enabled {heat.min(100)+(if rising {3} else {0})} else {0}",
            "output",
            "Cooling now removes 12 from the old value without going below zero. Whether cooled or not, cap the final value at 97.",
            lambda n, e, r, c, p: min(97, max(0, p - 12) if c else p),
            "previous.saturating_sub(if cooled {12} else {0}).min(97)",
        ),
        events(
            "turn",
            "turns:u32 bonus:bool frozen:bool penalty:bool -> u32",
            "turns if frozen else (turns % 6 + (2 if bonus else 1)) % 6",
            "if frozen {turns} else {(turns%6+(if bonus {2} else {1}))%6}",
            "output",
            "Only on a penalized, unfrozen move, shift the old answer back one slot in the 0 to 5 cycle.",
            lambda n, b, f, q, p: (p - 1) % 6 if q and not f else p,
            "if penalty && !frozen {(previous+5)%6} else {previous}",
        ),
        events(
            "publish",
            "saved:bool valid:bool archived:bool staff:bool expedite:bool -> u32",
            "0 if archived else (2 if saved and valid else 1)",
            "if archived {0} else if saved && valid {2} else {1}",
            "output",
            "If staff and expedite are both set, promote a 2 to 5 or a 1 to 3. Archived items must stay at zero.",
            lambda s, v, a, f, x, p: (5 if p == 2 else 3) if f and x and p else p,
            "if staff && expedite {match previous {2=>5,1=>3,_=>previous}} else {previous}",
        ),
        wire(
            "header",
            "version:u32 length:u32 urgent:bool legacy:bool -> u32",
            "((version & 7) << 6) | (32 if urgent else 0) | min(length, 31)",
            "((version&7)<<6) | (if urgent {32} else {0}) | length.min(31)",
            "input",
            "Legacy frames force version to 1 and urgency off, then encode as usual.",
            lambda v, n, u, flag, p: 64 + min(n, 31) if flag else p,
            "if legacy {original(1,length,false,true)} else {previous}",
        ),
        wire(
            "decode_port",
            "word:u32 swap:bool raw:bool portable:bool -> u32",
            "word & 65535 if raw else ((word >> 8) & 255 if swap else word & 255)",
            "if raw {word&65535} else if swap {(word>>8)&255} else {word&255}",
            "input",
            "For portable messages use the regular non-raw decoding path with the swap flag inverted.",
            lambda n, s, r, t, p: (n & 255 if s else (n // 256) % 256) if t else p,
            "original(word,swap!=portable,raw&&!portable,portable)",
        ),
        wire(
            "channel",
            "code:u32 lane:u32 primary:bool mirror:bool -> u32",
            "((code & 15) << 4) + (lane & 7) + (0 if primary else 8)",
            "((code&15)<<4)+(lane&7)+(if primary {0} else {8})",
            "input",
            "Mirroring swaps code and lane before packing and marks the result primary.",
            lambda c, n, m, s, p: 16 * (n % 16) + c % 8 if s else p,
            "if mirror {original(lane,code,true,true)} else {previous}",
        ),
        wire(
            "checksum",
            "payload:u32 salt:u32 tagged:bool anonymous:bool -> u32",
            "((payload ^ salt) + 1) % 251 if tagged and (payload ^ salt) < 4000 else (payload ^ salt) % 251",
            "if tagged && (payload^salt)<4000 {((payload^salt)+1)%251} else {(payload^salt)%251}",
            "input",
            "Anonymous messages replace salt with 170 but keep the tagging logic unchanged.",
            lambda n, k, t, a, p: ((n ^ 170) + int(t and (n ^ 170) < 4000)) % 251 if a else p,
            "original(payload,if anonymous {170} else {salt},tagged,anonymous)",
            (3999 ^ 170, 0, True, True),
            (4000 ^ 170, 0, True, True),
        ),
        wire(
            "field_mask",
            "mask:u32 local:bool debug:bool compact:bool -> u32",
            "mask & (255 if local else 4095)",
            "mask & (if local {255} else {4095})",
            "output",
            "If compact, keep only the bottom six bits of the old result. After that, debug always sets bit 7, with bit 0 the least significant.",
            lambda m, flag, d, c, p: (p & 63 if c else p) | (128 if d else 0),
            "(if compact {previous&63} else {previous}) | (if debug {128} else {0})",
        ),
        wire(
            "line_state",
            "flags:u32 ready:bool dry:bool locked:bool -> u32",
            "(flags & 15) | (16 if ready else 0)",
            "(flags&15) | (if ready {16} else {0})",
            "output",
            "If locked, clear bit 4 of the old result. Independently, dry toggles the two lowest bits.",
            lambda f, r, d, flag, p: (p % 16 if flag else p) ^ (3 if d else 0),
            "(if locked {previous&15} else {previous}) ^ (if dry {3} else {0})",
        ),
        wire(
            "message_kind",
            "kind:u32 encrypted:bool reserved:bool vendor:bool -> u32",
            "kind % 32 + (32 if encrypted else 0)",
            "kind%32 + (if encrypted {32} else {0})",
            "output",
            "Reserved messages now give 255. Otherwise vendor messages whose old answer lies between 8 and 15 inclusive add 64 to that answer.",
            lambda n, e, r, v, p: 255 if r else p + 64 if v and 8 <= p <= 15 else p,
            "if reserved {255} else if vendor && (8..=15).contains(&previous) {previous+64} else {previous}",
        ),
        wire(
            "prefix_ok",
            "prefix:u32 strict:bool cached:bool migrated:bool -> bool",
            "(prefix & 3) == 1 and (not strict or prefix <= 255)",
            "(prefix&3)==1 && (!strict || prefix<=255)",
            "output",
            "For migrated records also accept prefix 1025 when cached. For records that have not migrated always reject prefix 1.",
            lambda n, s, c, m, p: (p or (n == 1025 and c)) if m else p and n != 1,
            "if migrated {previous || (cached && prefix==1025)} else {previous && prefix!=1}",
        ),
    ]
)

CASES.extend(
    [
        batches(
            "pallets",
            "items:u32 width:u32 fragile:bool bulk:bool -> u32",
            "(min(items, 8000) + min(width, 50)) // (min(width, 50) + 1) + (2 if fragile else 0)",
            "(items.min(8000)+width.min(50))/(width.min(50)+1)+(if fragile {2} else {0})",
            "input",
            "Bulk uses a width of 19. Keep the fragile surcharge but count at most 5000 items before applying the regular calculation.",
            lambda n, w, f, b, p: (min(n, 5000) + 19) // 20 + 2 * f if b else p,
            "if bulk {original(items.min(5000),19,fragile,true)} else {previous}",
        ),
        batches(
            "throttle",
            "users:u32 rate:u32 metered:bool spare:bool -> u32",
            "min(users, 200) * min(rate, 40) // (4 if metered else 2)",
            "users.min(200)*rate.min(40)/(if metered {4} else {2})",
            "input",
            "When spare is set, treat every connection as unmetered and use at least 12 for rate before the existing caps.",
            lambda n, r, m, s, p: min(n, 200) * max(12, min(40, r)) // 2 if s else p,
            "if spare {original(users,rate.max(12),false,true)} else {previous}",
        ),
        batches(
            "labels",
            "pages:u32 color:bool signed:bool proof:bool -> u32",
            "min(pages, 240) * (4 if color else 8) + (1 if signed else 0)",
            "pages.min(240)*(if color {4} else {8})+(if signed {1} else {0})",
            "input",
            "Proof mode acts like a single unsigned page if any pages were requested, or zero unsigned pages if none were requested. Keep the color setting.",
            lambda n, c, s, t, p: (4 if c else 8) if t and n else 0 if t else p,
            "if proof {original(pages.min(1),color,false,true)} else {previous}",
        ),
        batches(
            "lots",
            "units:u32 loss:u32 sample:bool trial:bool -> u32",
            "(min(units, 900) - min(min(units, 900), loss)) // (3 if sample else 12)",
            "(units.min(900)-units.min(900).min(loss))/(if sample {3} else {12})",
            "input",
            "A trial counts half the units rounded down before any cap, ignores losses and always uses sample mode.",
            lambda n, flag, s, t, p: min(n // 2, 900) // 3 if t else p,
            "if trial {original(units/2,0,true,true)} else {previous}",
        ),
        batches(
            "sheets",
            "count:u32 margin:bool trim:bool round_up:bool -> u32",
            "(min(count, 10000) + 5) // 6 + (3 if margin else 0)",
            "(count.min(10000)+5)/6+(if margin {3} else {0})",
            "output",
            "If trimming, remove one sheet without going below zero. Then, if round_up is set, increase the resulting count to the least multiple of 4 at least that large.",
            lambda n, m, t, r, p: ((max(0, p - t) + 3) // 4) * 4 if r else max(0, p - t),
            "{let k=previous.saturating_sub(trim as u32); if round_up {k.div_ceil(4)*4} else {k}}",
        ),
        batches(
            "slots",
            "nodes:u32 shared:bool limited:bool maintenance:bool -> u32",
            "min(nodes, 90) * (3 if shared else 7)",
            "nodes.min(90)*(if shared {3} else {7})",
            "output",
            "A limited account may have at most 100 slots. Maintenance then reserves one slot out of every full group of ten. Return the number left.",
            lambda n, s, flag, m, p: (lambda k: k - k // 10 if m else k)(
                min(p, 100) if flag else p
            ),
            "{let k=if limited {previous.min(100)} else {previous}; if maintenance {k-k/10} else {k}}",
        ),
        batches(
            "window",
            "size:u32 full:bool burst:bool empty:bool -> u32",
            "min(size, 512) if full else min(size, 128)",
            "if full {size.min(512)} else {size.min(128)}",
            "output",
            "Empty windows return zero. Otherwise burst doubles the old result only when that result is strictly below 128.",
            lambda n, f, b, e, p: 0 if e else 2 * p if b and p < 128 else p,
            "if empty {0} else if burst && previous<128 {previous*2} else {previous}",
        ),
        batches(
            "spill",
            "used:u32 limit:u32 quiet:bool blocked:bool -> u32",
            "used - limit if used > limit else 0",
            "used.saturating_sub(limit)",
            "output",
            "When blocked and any spill would occur return 4294967295. Otherwise quiet mode removes up to 2 spill units with a floor at zero.",
            lambda n, m, q, b, p: 4294967295 if b and p else max(0, p - 2) if q else p,
            "if blocked && previous!=0 {u32::MAX} else if quiet {previous.saturating_sub(2)} else {previous}",
        ),
    ]
)
