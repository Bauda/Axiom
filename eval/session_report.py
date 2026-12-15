"""Summarize private local trial sessions without disclosing messages or retained answers."""

import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from .ledger import get


def boards(readings, limit=2.0):
    """Trapezoid rule over adjacent valid samples on each GPU. No extrapolation."""
    groups = defaultdict(list)
    malformed = 0
    for row in csv.reader(readings, skipinitialspace=True):
        try:
            stamp, index, watts, memory, load = row
            when = datetime.strptime(stamp, "%Y/%m/%d %H:%M:%S.%f")
            i, w, m, u = int(index), float(watts), int(memory), int(load)
            if not (math.isfinite(w) and w >= 0 and i >= 0 and m >= 0 and 0 <= u <= 100):
                raise ValueError("invalid meter")
            groups[i].append((when, w, m, u))
        except (ValueError, OverflowError):
            malformed += 1
    devices = []
    for i, group in sorted(groups.items()):
        joules = span = gap = high = 0.0
        for a, b in pairwise(group):
            dt = (b[0] - a[0]).total_seconds()
            if dt < 0:
                raise ValueError("clock moved backwards")
            high = max(high, dt)
            if dt > limit:
                gap += dt
                continue
            joules += dt * (a[1] + b[1]) / 2
            span += dt
        devices.append(
            {
                "device": i,
                "samples": len(group),
                "covered_seconds": round(span, 3),
                "skipped_seconds": round(gap, 3),
                "max_interval_seconds": high,
                "peak_board_mib": max(r[2] for r in group),
                "peak_board_w": max(r[1] for r in group),
                "mean_board_w": round(joules / span, 3) if span else None,
                "board_wh": round(joules / 3600, 5) if span else None,
            }
        )
    return {"malformed": malformed, "devices": devices, "max_gap_seconds": limit}


def session(directory):
    start = get(directory / "start.json", "startup")
    end = get(directory / "end.json", "session")
    board = directory / "board.csv"
    telemetry = None
    if board.is_file():
        with board.open("r", encoding="ascii", newline="") as stream:
            telemetry = boards(stream)
    return {
        "requests": end["requests"],
        "startup_seconds": start["seconds"],
        "greeting_tokens": start["greeting"]["usage"],
        "elapsed_seconds": end["seconds"],
        "server_peak_rss_bytes": end["server_peak_bytes"],
        "board": telemetry,
        "wall_wh": None,
        "money": None,
    }


def generation(rows):
    """Count shared views once. Reject inconsistent billing even on a failed attempt."""
    values = {}
    for row in rows:
        t = tuple(int(row[x]) for x in ("input", "output", "cached"))
        if not (0 <= t[2] <= t[0] and t[1] >= 0):
            raise ValueError("impossible token count")
        ms = float(row["request_ms"])
        if not 0 <= ms < math.inf or values.setdefault(row["id"], (*t, ms)) != (*t, ms):
            raise ValueError("conflicting generation record")
    if not values:
        raise ValueError("empty trial")
    inp, out, cached, ms = map(sum, zip(*values.values(), strict=True))
    return {
        "requests": len(values),
        "input": inp,
        "output": out,
        "cached": cached,
        "request_seconds": round(ms / 1000, 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempts", type=Path, help="validated shared-view CSV from eval.trial")
    parser.add_argument("--private", type=Path, help="matching private trial root for telemetry")
    args = parser.parse_args()
    with args.attempts.open("r", encoding="ascii", newline="") as stream:
        result = generation(csv.DictReader(stream))
    if args.private:
        sessions = [session(d) for d in sorted(args.private.glob("session-*"))]
        if sum(s["requests"] for s in sessions) != result["requests"]:
            raise ValueError("private session count does not match public receipts")
        result["sessions"] = sessions
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
