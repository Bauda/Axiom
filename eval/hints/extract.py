"""Private export of first visible direct replies only, from the frozen 035 checkout."""

import argparse
from pathlib import Path

from eval.ledger import put
from eval.rewire.run import sealed
from eval.rewire.study import plan

CAPTURE = "93891e04e776c3e76bcd5680a23e58d5cc2d4631fdf5a26cc124fef0777f352d"
ORDER = "1f30a412f50e4b5e4a272c6bdbf507f24df0457e03e658505fa26c189daf2d6b"


def first(record, events):
    event = events[0]
    job = record["job"]
    if (
        job["arm"] not in ("calls", "rust", "python")
        or record["prepare"] != 0
        or event["request"]["type"] != "model"
        or event["request"]["kind"] != "edit"
    ):
        raise ValueError("expected an unassisted first turn")
    reply = event["result"]
    usage = reply["usage"]
    if usage["prompt_tokens_details"]["cached_tokens"]:
        raise ValueError("unexpected cache")
    return dict(
        id=job["id"],
        text=reply["output"],
        seconds=event["elapsed"],
        visible=reply["visible_tokens"],
        input=usage["prompt_tokens"],
        output=usage["completion_tokens"],
        stop=reply["stop"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("private", type=Path)
    args = parser.parse_args()
    if args.private.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error("store private drafts outside the source tree")
    manifest = plan()
    if manifest["sources"] != CAPTURE or manifest["order"] != ORDER:
        raise ValueError("unexpected capture revision")
    records = [
        first(a, e) for a, e in sealed(args.trial) if a["job"]["arm"] in ("calls", "rust", "python")
    ]
    if len(records) != 360:
        raise ValueError("incomplete")
    print(len(records), put(args.private, "035-guides", records))


if __name__ == "__main__":
    main()
