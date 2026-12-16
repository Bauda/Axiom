"""Changes to shared copies and collection metadata."""

from .fixtures import App, change, rule

shelf = App(
    "catalog",
    "shelf",
    "A lending shelf has at most six total copies, some on loan. Commands 0 recount total copies, 1 borrow, 2 return, 3 retire title. Count is the quantity. Codes 0 done, 1 impossible stock, 2 no quantity, 3 not enough available, 4 too many returned. The staff flag identifies a librarian.",
    "op:3 count:6 staff:bool",
    "loans:6 copies:6",
    (
        rule("stock", "(op == 0 and count < loans) or (op == 3 and loans > 0)", 1),
        rule("recount", "op == 0", 0, copies="count"),
        rule("retire", "op == 3", 0, copies="0"),
        rule("zero", "count == 0", 2),
        rule("shortage", "op == 1 and count > copies - loans", 3),
        rule("borrow", "op == 1", 0, loans="loans + count"),
        rule("excess", "count > loans", 4),
        rule("give_back", "True", 0, loans="loans - count"),
    ),
    (
        change(
            "Keep one reference copy on the shelf during nonstaff borrowing. Staff may still borrow the last available copy.",
            "shortage",
            "op == 1 and (count > copies - loans or (not staff and count == copies - loans))",
            (0, 5, True),
            (1, 3, False),
            (1, 2, False),
            keep=((0, 3, True), (1, 3, True)),
        ),
        change(
            "Allow a staff return of zero books as an ordinary success. Zero borrows remain invalid.",
            "zero",
            "count == 0 and (op != 2 or not staff)",
            (2, 0, True),
            keep=((1, 0, True),),
        ),
        change(
            "A nonstaff recount may increase the total but must get code 1 for any decrease, even if all loans fit. Unchanged totals are allowed.",
            "stock",
            "(op == 0 and (count < loans or (not staff and count < copies))) or (op == 3 and loans > 0)",
            (0, 6, False),
            (0, 4, False),
            keep=((0, 4, True), (0, 3, True)),
        ),
        change(
            "Reject an attempt to retire an already empty title with stock code 1. Retiring a stocked title without loans still works.",
            "stock",
            "(op == 0 and count < loans) or (op == 3 and (loans > 0 or copies == 0))",
            (3, 1, True),
            keep=((0, 3, False), (3, 0, False)),
        ),
    ),
    (("loans", "copies"),),
)

recording = App(
    "catalog",
    "recording",
    "A recording has a numeric tag and two flags, archived and featured. Commands 0 tag, 1 feature, 2 archive, 3 restore. Tag zero is unclassified. Codes 0 done, 1 archived, 2 missing tag, 3 already featured, 4 requires approval. Approval allows removing the tag from a featured recording.",
    "op:3 tag:5 approved:bool",
    "label:5 archived:bool featured:bool",
    (
        rule("restore", "op == 3", 0, archived="False"),
        rule("frozen", "archived", 1),
        rule("archive", "op == 2", 0, archived="True", featured="False"),
        rule("unclassified", "op == 1 and label == 0", 2),
        rule("already", "op == 1 and featured", 3),
        rule("feature", "op == 1", 0, featured="True"),
        rule("permission", "featured and tag == 0 and not approved", 4),
        rule("tagging", "True", 0, label="tag"),
    ),
    (
        change(
            "Approved retagging should work in the archive and leave the recording archived. Keep other archived actions unchanged.",
            "frozen",
            "archived and (op != 0 or not approved)",
            (2, 0, False),
            (0, 4, True),
            keep=((2, 0, False), (1, 3, True)),
        ),
        change(
            "Require approval for any different tag on a featured recording. Keep the existing special check for tag zero, even if already zero.",
            "permission",
            "featured and not approved and (tag == 0 or tag != label)",
            (0, 1, False),
            (1, 0, False),
            (0, 3, False),
            keep=((0, 2, False), (1, 0, False), (0, 2, False)),
        ),
        change(
            "An approved request may feature an unclassified recording. Still check for an existing feature.",
            "unclassified",
            "op == 1 and label == 0 and not approved",
            (1, 0, True),
            keep=((1, 3, False),),
        ),
        change(
            "Handle an approved repeat archive by running the normal archive action again. Repeat archives without approval remain frozen.",
            "frozen",
            "archived and (op != 2 or not approved)",
            (2, 0, False),
            (2, 0, True),
            keep=((2, 0, True), (2, 0, False)),
        ),
    ),
)
