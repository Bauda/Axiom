"""Recreate per-workload evidence for a complete stream or binary comparison."""

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

from .batches.run import LAYOUT as BATCH
from .batches.run import profile_cases
from .scalars.run import LAYOUT as SCALAR
from .scalars.run import profile_cases as scalar_cases
from .streams import profile
from .streams.report import STREAM, report


def select(info):
    layouts = {layout.study: layout for layout in (STREAM, BATCH, SCALAR)}
    if info.get("study") not in layouts:
        raise ValueError("unknown study")
    return layouts[info["study"]]


def replications(summary):
    """Report the predeclared width rule separately for every arm and stage."""
    for name, stages in summary["paired"].items():
        for stage, entries in stages.items():
            for case, values in entries.items():
                if case != "geomean" and "-" not in case:
                    continue
                ratio = values[2] / values[1]
                if ratio > (1.10 if case == "geomean" else 1.35):
                    yield name, stage, case, round(ratio, 4)


def allocations(path, info):
    """Convert direct allocator calls to counts per kernel invocation."""
    groups = {}
    with path.open(encoding="ascii", newline="") as src:
        for r in csv.DictReader(src):
            case = r["case"]
            data = info["inputs"][case]
            count = int(r["allocation_calls"])
            repeats = data["repeats"]
            if int(r["events"]) != repeats * int(case.split("-")[-2]) or count < 0:
                raise ValueError("invalid accounting")
            groups.setdefault((case, r["arm"]), []).append(count / repeats)
    return {k: statistics.median(values) for k, values in groups.items()}


def interval(values):
    value, low, high, _, _ = values
    return f"{value:.3f} [{low:.3f}, {high:.3f}]"


def table(columns, rows):
    yield "| " + " | ".join(columns) + " |"
    yield "| --- | " + "---: | " * (len(columns) - 2) + "---: |"
    for row in rows:
        if len(row) != len(columns):
            raise ValueError("wrong column count")
        yield "| " + " | ".join(map(str, row)) + " |"
    yield ""


def estimates(summary, info, stage):
    data = summary["paired"]
    for key, matched in data["matched"][stage].items():
        pair = [interval(matched), interval(data["idiomatic"][stage][key])]
        if key not in summary["absolute"]:
            yield [f"**{key}**", *pair, "—", "—", "—"]
            continue
        row = summary["absolute"][key]
        numbers = []
        for arm in info["arms"]:
            obs = row[arm]
            if stage == "rss":
                numbers.append(f"{obs['median_kib']:g} / {obs['peak_kib']}")
            else:
                numbers.append(f"{obs['median_ms']:.4f} / {obs['p95_ms']:.4f}")
        label = key.removesuffix("-process" if stage == "rss" else "-" + stage)
        yield [label, *pair, *numbers]


def rates(summary, info):
    for case, arms in summary["absolute"].items():
        yield [
            case,
            *(f"{arms[a]['million_events_s']:.3f} / {arms[a]['mib_s']:.2f}" for a in info["arms"]),
        ]


def programs(info):
    for app, build in info["builds"].items():
        for arm in info["arms"]:
            main = build["arms"][arm]
            binary = main["programs"]["stdio"]
            yield [
                f"{app} {arm}",
                build["shared_ms"],
                main["compile_ms"],
                binary["link_ms"],
                binary["bytes"],
                binary["stripped_bytes"],
                binary["text"],
            ]


def counters(root, info, layout):
    raw = root / "counters.csv"
    cases = profile_cases() if layout == BATCH else None
    if layout == SCALAR:
        cases = scalar_cases()
    data = profile.report(raw, cases=cases)
    calls = allocations(raw, info)
    for case, arms in data.items():
        for arm, values in arms.items():
            fields = [
                "unknown" if values[k] is None else f"{values[k]:.4f}" for k in profile.HARDWARE
            ]
            yield [case + " " + arm, *fields, f"{calls[case, arm]:g}"]


def lines(root, info, layout, summary):
    yield f"# Native comparison · {info['version']} · {info['samples']} paired rounds"
    yield ""
    yield "Regenerate this file from the repository root with " + (
        f"`python -m bench.tables research/{root.name}`. "
        "See [builds and input fingerprints](builds.json) and [raw observations](samples.csv)."
    )
    yield ""
    yield (
        "Each ratio divides Axiom by the named Rust baseline. Smaller is better. "
        "Brackets give the paired 95% bootstrap interval. Each workload has equal weight "
        "within a stage. The last three columns give median / p95 milliseconds per workload "
        "or median / maximum KiB of process peak memory. Kernel and process timings are separate."
    )
    yield ""
    for stage in layout.stages:
        yield "## " + ("Process peak RSS" if stage == "rss" else stage.capitalize())
        yield ""
        yield from table(
            ["Workload", "Ratio to matched", "Ratio to idiomatic", "Axiom", "Matched", "Idiomatic"],
            estimates(summary, info, stage),
        )
    yield "## Throughput"
    yield ""
    yield "Millions of records per second / MiB of input per second at median elapsed time."
    yield ""
    yield from table(["Workload", "Axiom", "Matched", "Idiomatic"], rates(summary, info))
    yield "## One build per program"
    yield ""
    yield (
        "Shared driver time is shown once per row for reference and incurred once per program. "
        "Compile time includes proof for Axiom. Link and size columns refer to the process executable. "
        "The build host includes a mounted source volume. These individual observations are not "
        "estimates of typical build latency."
    )
    yield ""
    yield from table(
        ["Program", "Shared ms", "Compile ms", "Link ms", "Bytes", "Stripped", "Text"],
        programs(info),
    )
    yield "## Replication rule"
    yield ""
    needs = list(replications(summary))
    if needs:
        yield "Intervals whose upper/lower ratio exceeded the registered width threshold follow."
        yield ""
        yield from table(["Arm", "Stage", "Workload", "Width ratio"], needs)
    else:
        yield "No primary stage or individual workload exceeded the registered interval width threshold."
        yield ""
    if (root / "counters.csv").exists():
        yield "## Hardware diagnostics"
        yield ""
        yield (
            "Separate instrumented runs. Values are median user-mode counts per input record. "
            "The last column reports median direct allocation calls per kernel invocation. "
            "The linker can miss allocations inside dynamic libraries. "
            "See [raw counts](counters.csv) and [selected linked symbol sizes in bytes](symbols.json)."
        )
        yield ""
        yield from table(
            [
                "Workload",
                "Cycles",
                "Instructions",
                "Cache refs",
                "Cache misses",
                "Branches",
                "Misses",
                "Calls",
            ],
            counters(root, info, layout),
        )


def render(root, *, summary=None):
    info = json.loads((root / "builds.json").read_bytes())
    layout = select(info)
    if summary is None:
        summary = report(root, layout=layout)
    if not summary["eligible_round_count"]:
        raise ValueError("insufficient paired rounds")
    return "\n".join(lines(root, info, layout, summary)).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true", help="compare with README.md")
    args = parser.parse_args()
    text = render(args.directory).encode()
    if args.check:
        if text != (args.directory / "README.md").read_bytes():
            raise SystemExit("stale comparison table")
    else:
        sys.stdout.buffer.write(text)


if __name__ == "__main__":
    main()
