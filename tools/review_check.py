"""Independent 058 references and complete, plausible proved mutants. Grader only."""

import csv
import sys
import tempfile
from pathlib import Path

from axiom.evaluate import run
from axiom.native import build
from axiom.parse import parse
from axiom.verify import verify
from eval.change_judge import test
from eval.cold_review import FRESH

ANSWERS = {
    "pickup": "and not blocked and queued or kiosk staffed",
    "visiting": "and not holiday if weekend and ge hour 10 lt hour 15 and ge hour 9 lt hour 17",
    "exchange": "eq mirror eq sender receiver",
    "reprint": "and gt copies 0 if le copies 3 or signed waiver and le copies 9 and signed waiver",
    "reuse": "and idle and not pinned or not dirty spare",
    "checkpoint": "and gt km 0 eq mod km if express 50 10 0",
    "rent": "min 42 mul 4 min 11 sub to_u8 div add to_u32 hours 2 3 if and member gt hours 0 1 0",
    "tickets": "sub people div people 6",
    "sorting": "min 32 add to_u8 div add to_u32 letters 7 8 if and priority gt letters 0 1 0",
    "late": "if waived 0 min 25 mul 3 sub max 2 min days 11 2",
    "coupon": "if lt cents 40 0 min 18 div cents 5",
    "postage": "if eq grams 0 0 add mul 2 add 1 div sub grams 1 50 if overseas 5 0",
    "distance": "if le sub max start end min start end 128 sub max start end min start end add 1 sub 255 sub max start end min start end",
    "load": "to_u8 min 255 add to_u32 first to_u32 second",
    "container": "if eq size 0 supply mod supply size",
    "toward": "if le before target add before min 3 sub target before sub before min 3 sub before target",
    "credits": "sub quota min quota add div used 2 mod used 2",
    "priority": "if lt rank 10 3 if ge age 65 2 if ge age 18 1 0",
    "swapbytes": "bor shr value 4 shl band value 15 4",
    "digits": "if or gt shr packed 4 9 gt band packed 15 9 0 add mul 10 shr packed 4 band packed 15",
    "statuscode": "add if failed 4 0 add if retrying 2 0 if busy 1 0",
    "reading": "band shr raw 2 31",
    "tagged": "bor band payload 127 if marked 128 0",
    "roll": "bor shr code 1 shl band code 1 7",
}

MUTANTS = {
    "pickup": "and not blocked and queued and kiosk staffed",
    "visiting": "and not holiday if weekend and ge hour 10 le hour 15 and ge hour 9 le hour 17",
    "exchange": "or mirror ne sender receiver",
    "reprint": "and gt copies 0 and le copies 9 or signed waiver",
    "reuse": "and idle and not pinned not dirty",
    "checkpoint": "and gt km 0 eq mod km if express 50 5 0",
    "rent": "min 42 mul 4 min 11 div hours 3",
    "tickets": "sub people div people 5",
    "sorting": "min 32 add to_u8 div add to_u32 letters 7 8 if priority 1 0",
    "late": "if waived 0 min 25 mul 3 sub max 1 min days 10 1",
    "coupon": "if le cents 40 0 min 18 div cents 5",
    "postage": "if eq grams 0 0 add mul 2 add 1 div grams 50 if overseas 5 0",
    "distance": "min 128 sub max start end min start end",
    "load": "if gt first 128 255 max first second",
    "container": "if eq size 0 0 mod supply size",
    "toward": "if le before target add before min 3 sub target before before",
    "credits": "sub quota min quota div used 2",
    "priority": "if le rank 10 3 if ge age 65 2 if ge age 18 1 0",
    "swapbytes": "bor shr value 4 shl band value 7 4",
    "digits": "if or ge shr packed 4 9 gt band packed 15 9 0 add mul 10 shr packed 4 band packed 15",
    "statuscode": "add if failed 2 0 add if retrying 4 0 if busy 1 0",
    "reading": "band shr raw 1 31",
    "tagged": "if marked payload band payload 127",
    "roll": "shr code 1",
}


def checked(lesson):
    row = lesson.admission()
    old = parse(lesson.source)
    cases = lesson.domain()
    expected = [lesson.oracle(*xs) for xs in cases]
    changed = sum(run(old, xs) != want for xs, want in zip(cases, expected, strict=True))
    row["changed"] = changed
    for table, field, verdict in (
        (ANSWERS, "errors", "pass"),
        (MUTANTS, "mutation_errors", "wrong"),
    ):
        d = old.put(table[lesson.name])
        proof = verify(d)
        if proof["status"] != "proved" or d == old:
            raise ValueError((lesson.name, field, proof))
        errors = 0
        for xs, want in zip(cases, expected, strict=True):
            actual = run(d, xs)
            if type(actual) is not type(want):
                raise ValueError((lesson.name, "type"))
            errors += actual != want
        if bool(errors) != (verdict == "wrong"):
            raise ValueError((lesson.name, field, errors))
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "candidate"
            build(d, exe)
            native = test(exe, "native", cases, expected)
        if native["outcome"] != verdict or native["cases"] != len(cases):
            raise ValueError((lesson.name, field, native["outcome"]))
        row[field] = errors
    return row


if __name__ == "__main__":
    if set(ANSWERS) != {t.name for t in FRESH} or set(MUTANTS) != set(ANSWERS):
        raise ValueError("answer inventory")
    rows = [checked(t) for t in FRESH]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
