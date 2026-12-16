"""Collect paired fixed-continuation scores, then seal decisions before any grading."""

import argparse
import json
import math
import time
from pathlib import Path

from axiom.core import digest
from eval.ledger import claim, get, put, writer
from eval.local import MODEL_SHA, sha
from eval.metrics import board_samples, peak_rss

from .prepare import VIEWS, jobs, material, prepared
from .worker import ARCHIVE, HEADERS, SOURCE, check_scores, worker

METHODS = ("first", "guard", "impact", "guard_prior", "impact_prior")
MATERIAL = "9838601cdb5bdaee6a0de5248cf9e51a0b438c76c702d79bd39362260d1dc82d"
SCHEDULE = "9cb61b800d27431ca790dc0b77f3539d0530b865deae6716e278e666c1b4f28b"
BUDGET_NS = 90_000_000_000
VOCAB = 151936


def inputs(path):
    body = prepared(path)
    rows = body["rows"]
    seq = list(jobs(rows))
    if material(rows) != MATERIAL or digest("reader-061-jobs", seq) != SCHEDULE:
        raise ValueError("unexpected study material")
    return rows, seq, digest("reader-061-frame", body)


def fit_tokens(rows, seq, read):
    tokens = []
    for i, j, view in seq:
        row = rows[i]
        raw, _ = read(row["cards"][j][view], row["suffix"])
        check_scores(raw, VOCAB, tokenize=True)
        tokens.append([raw["prefix"], raw["suffix"]])
    return token_counts(seq, tokens)


def token_counts(seq, tokens):
    same = {}
    for (i, _, _), (_, s) in zip(seq, tokens, strict=True):
        if same.setdefault(i, s) != s:
            raise ValueError("unequal continuation")
    return dict(
        tokens=digest("reader-061-tokens", tokens),
        receipts=len(tokens),
        tasks=len(same),
        maximum=max(n + len(s) for n, s in tokens),
        input=sum(n for n, _ in tokens),
        scored=sum(len(s) for _, s in tokens),
        generated=0,
    )


def sentinel(read):
    """Check P(east.) by three routes, then repeat after unrelated context."""
    probes = []

    def test(prefix, tail, serial=False):
        result, ns = read(prefix, tail, serial)
        if not check_scores(result, VOCAB):
            raise ValueError("sentinel too long")
        probes.append(dict(result=result, ns=ns))
        return result

    stem = "The sun rises in the"
    a = test(stem, " east.")
    b = test(stem, " east.", True)
    c = test(stem, " east")
    d = test(stem + " east", ".")
    e = test(stem, " west")
    long = ("An old oak grows in the middle of the meadow. " * 30) + "The sky above it is"
    f = test(long, " blue in the morning.")
    g = test(long, " blue in the morning.", True)
    again = test(stem, " east.")
    if (
        a["prefix"] != 5
        or a["suffix"] != [10984, 13]
        or e["suffix"] != [9710]
        or b["suffix"] != a["suffix"]
        or f["suffix"] != g["suffix"]
        or c["suffix"] + d["suffix"] != a["suffix"]
        or d["prefix"] != 6
        or again["suffix"] != a["suffix"]
        or f["prefix"] <= 256
    ):
        raise ValueError("sentinel misalignment")

    def gap(x, y):
        return max(abs(u - v) for u, v in zip(x, y, strict=True))

    delta = max(
        gap(a["logp"], b["logp"]), gap(a["logp"], c["logp"] + d["logp"]), gap(f["logp"], g["logp"])
    )
    repeat = gap(a["logp"], again["logp"])
    margin = c["logp"][0] - e["logp"][0]
    if delta > 0.20 or repeat > 0.0001 or margin <= 0:
        raise ValueError(("causality or reset check failed", delta, repeat, margin))
    return dict(
        max_difference=delta,
        reset_difference=repeat,
        margin=margin,
        elapsed_ns=sum(r["ns"] for r in probes),
        prefix=sum(r["result"]["prefix"] for r in probes),
        scored=sum(len(r["result"]["suffix"]) for r in probes),
        probes=probes,
    )


def choose(scores, prior):
    if not scores:
        return []
    if any(type(x) not in (int, float) or not math.isfinite(x) or x > 0 for x in scores):
        raise ValueError("invalid log probability")
    return sorted(range(len(scores)), key=lambda i: -scores[i] + (math.log(i + 1) if prior else 0))


def decisions(row, views):
    count = len(row["cards"])
    ranks = list(range(count))
    prep = row["menu_ns"]
    answers = {
        "first": dict(
            order=ranks,
            eligible=bool(count) and prep <= BUDGET_NS,
            input=0,
            scored=0,
            prep_ns=prep,
            score_ns=0,
            wall_ns=0,
        )
    }
    for view in VIEWS:
        receipts = views[view]
        if sorted(receipts) != ranks:
            raise ValueError("missing candidate")
        scores = []
        n = m = cost = wall = 0
        complete = bool(count)
        for j in ranks:
            item = receipts[j]
            data = item["raw"]
            fits = check_scores(data, VOCAB)
            complete &= fits
            if fits:
                n += data["prefix"]
                m += len(data["suffix"])
                scores.append(math.fsum(data["logp"]))
            if (
                type(item["ns"]) is not int
                or type(item["wall_ns"]) is not int
                or not 0 < item["ns"] <= item["wall_ns"]
            ):
                raise ValueError("invalid charge")
            cost += item["ns"]
            wall += item["wall_ns"]
        setup = prep + row["guard_ns"] + (row["impact_ns"] if view == "impact" else 0)
        for prior in (False, True):
            ranking = choose(scores, prior) if complete else []
            answers[view + ("_prior" if prior else "")] = dict(
                order=ranking,
                eligible=complete and setup + wall <= BUDGET_NS,
                input=n,
                scored=m,
                prep_ns=setup,
                score_ns=cost,
                wall_ns=wall,
            )
    return answers


def execute(path, rows, seq, read, plan):
    ticks = []
    overhead = [0 for _ in rows]
    views = {v: {} for v in VIEWS}
    for number, job in enumerate(seq):
        start = time.perf_counter_ns()
        i, j, view = job
        row = rows[i]
        req = dict(plan=plan, index=number, job=list(job))
        stamp = path / f"work/{number:04}.start"
        if not claim(stamp, req):
            raise ValueError("attempt already issued")
        data, ns = read(row["cards"][j][view], row["suffix"])
        check_scores(data, VOCAB)
        seal = put(stamp.with_suffix(".json"), "reader-061-score", dict(req=req, raw=data, ns=ns))
        ticks.append([seal, time.perf_counter_ns() - start])
        views[view][j] = dict(raw=data, ns=ns, wall_ns=ticks[-1][1])
        if number + 1 == len(seq) or seq[number + 1][0] != i:
            begin = time.perf_counter_ns()
            decisions(row, views)
            overhead[i] = time.perf_counter_ns() - begin
            views = {v: {} for v in VIEWS}
        if (number + 1) % 25 == 0:
            print("sealed", number + 1, len(seq), flush=True)
    return ticks, overhead


def rank(path, rows, seq, plan, ticks, overhead):
    records = [{v: {} for v in VIEWS} for _ in rows]
    tokens = []
    if len(ticks) != len(seq):
        raise ValueError("incomplete scoring")
    for number, ((i, j, view), (seal, wall_ns)) in enumerate(zip(seq, ticks, strict=True)):
        stamp = path / f"work/{number:04}.start"
        data = get(stamp.with_suffix(".json"), "reader-061-score")
        req = dict(plan=plan, index=number, job=[i, j, view])
        if (
            get(stamp, "started")["job"] != req
            or data["req"] != req
            or digest("ledger/reader-061-score", data) != seal
            or j in records[i][view]
        ):
            raise ValueError("mismatched receipt")
        records[i][view][j] = dict(**data, wall_ns=wall_ns)
        tokens.append([data["raw"]["prefix"], data["raw"]["suffix"]])
    counts = token_counts(seq, tokens)
    choices = []
    for row, views, ns in zip(rows, records, overhead, strict=True):
        if type(ns) is not int or ns <= 0:
            raise ValueError("invalid ranking cost")
        answers = decisions(row, views)
        for key in METHODS[1:]:
            item = answers[key]
            item["wall_ns"] += ns
            item["eligible"] &= item["prep_ns"] + item["wall_ns"] <= BUDGET_NS
        choices.append(answers)
    return dict(plan=plan, counts=counts, results=choices)


def source():
    return digest(
        "reader-061-code",
        [
            (n, sha(Path(__file__).with_name(n)))
            for n in ("prepare.py", "impact.py", "study.py", "worker.py", "likelihood.cpp")
        ],
    )


def checked_plan(frame, start):
    identity = start["worker"]
    if (
        start["frame"] != frame
        or start["code"] != source()
        or identity["model"] != MODEL_SHA
        or identity["archive"] != ARCHIVE
        or identity["headers"] != HEADERS
        or identity["cpp"] != sha(SOURCE)
        or len(bytes.fromhex(identity["exe"])) != 32
    ):
        raise ValueError("unapproved worker")
    probes = iter(start["preflight"]["probes"])

    def replay(*_):
        step = next(probes)
        return step["result"], step["ns"]

    if start["preflight"] != sentinel(replay):
        raise ValueError("preflight differs")
    return digest("reader-061-plan", start)


def sealed(path):
    rows, seq, frame = inputs(path)
    start = get(path / "start.json", "reader-061-start")
    plan = checked_plan(frame, start)
    costs = get(path / "costs.json", "reader-061-costs")
    ranking = get(path / "ranking.json", "reader-061-ranking")
    meter = path / "board.csv"
    if (
        costs["plan"] != plan
        or len(list((path / "work").iterdir())) != len(seq) * 2
        or costs["board"] != (sha(meter) if meter.exists() else None)
        or sum(t[1] for t in costs["ticks"]) + sum(costs["overhead"]) > costs["session_ns"]
        or ranking != rank(path, rows, seq, plan, costs["ticks"], costs["overhead"])
        or ranking["counts"] != EXPECTED_TOKENS
    ):
        raise ValueError("ranking or accounting mismatch")
    return rows, ranking, start, costs


def collect(args):
    path = args.root
    rows, seq, frame = inputs(path)
    mode = args.command
    with writer(path):
        start_ns = time.perf_counter_ns()
        log = path / (mode + ".log")
        with worker(args.model, args.archive, args.headers, log, tokenize=mode == "tokens") as w:
            setup_ns = time.perf_counter_ns() - start_ns
            if mode == "tokens":
                counts = fit_tokens(rows, seq, w.read)
                print(json.dumps(counts))
                if counts != EXPECTED_TOKENS:
                    raise ValueError("token check failed")
                return
            check = sentinel(w.read)
            print(
                "preflight",
                json.dumps({k: v for k, v in check.items() if k != "probes"}),
                flush=True,
            )
            if mode == "warmup":
                put(path / "warmup.json", "reader-061-warmup", check)
                return
            start = dict(
                frame=frame, worker=w.identity, code=source(), setup_ns=setup_ns, preflight=check
            )
            plan = checked_plan(frame, start)
            put(path / "start.json", "reader-061-start", start)
            meter = path / "board.csv"
            with board_samples(meter):
                begin = time.perf_counter_ns()
                ticks, overhead = execute(path, rows, seq, w.read, plan)
                elapsed = time.perf_counter_ns() - begin
                peak = peak_rss(w.proc.pid)
        costs = dict(
            plan=plan,
            session_ns=elapsed,
            ticks=ticks,
            overhead=overhead,
            peak_rss=peak,
            board=sha(meter) if meter.exists() else None,
        )
        put(path / "costs.json", "reader-061-costs", costs)
        ranking = rank(path, rows, seq, plan, ticks, overhead)
        if ranking["counts"] != EXPECTED_TOKENS:
            raise ValueError("token receipts differ")
        seal = put(path / "ranking.json", "reader-061-ranking", ranking)
        sealed(path)
        print("rankings", seal, json.dumps(ranking["counts"]), flush=True)


EXPECTED_TOKENS = {
    "tokens": "8d3856fbdb79ecee7b0cb45c7c8a587452558040a5ec98b7fd8b6bc36523fd4b",
    "receipts": 938,
    "tasks": 80,
    "maximum": 694,
    "input": 376233,
    "scored": 21012,
    "generated": 0,
}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["tokens", "warmup", "score"])
    p.add_argument("root", type=Path)
    p.add_argument("model", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("headers", type=Path)
    collect(p.parse_args())
