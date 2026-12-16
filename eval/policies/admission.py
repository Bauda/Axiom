"""Exhaustive preflight of every event and invariant state before inference."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from axiom.flow_cli import edit
from axiom.flow_runtime import transition
from axiom.flow_verify import verify_flow

from .apps import APPS
from .engine import line, tested
from .model import domain, fields
from .oracles import ORACLES

LANGUAGES = ("python", "rust", "axiom")


def observed(app, version):
    s = tuple(False if high is None else 0 for _, high in fields(app.state))
    result = []
    for event in app.changes[version - 1].history:
        code, s = ORACLES[app.name](version, event, s)
        result.append([event, [code, s[0]]])
    return result


def corpus(app, version, *, check=None, oracle=None):
    raw = bytearray()
    legacy = bytearray()
    target = bytearray()
    difference = 0
    if oracle is None:
        oracle = ORACLES[app.name]
    states = tuple(app.states())
    for event in domain(app.inputs):
        for state in states:
            previous, before = oracle(0, event, state)
            code, after = oracle(version, event, state)
            if check is not None:
                new, reply, _ = transition(check, event, state)
                if (
                    new != after
                    or reply != (code, after[0])
                    or any(type(a) is not type(b) for a, b in zip(new, after, strict=True))
                ):
                    raise RuntimeError((app.name, version, event, state, "oracle mismatch"))
            raw.extend(line((*event, *state)))
            legacy.extend(line((previous, before[0], *before)))
            target.extend(line((code, after[0], *after)))
            difference += int((code, after) != (previous, before))
    return bytes(raw), bytes(target), bytes(legacy), difference


def sha(value):
    return hashlib.sha256(value).hexdigest()


def material(app, version):
    change = app.changes[version - 1]
    return {
        "name": app.name + "_" + str(version),
        "app": app.name,
        "family": app.family,
        "description": app.description,
        "inputs": app.inputs,
        "state": app.state,
        "invariant": app.invariant,
        "program": app.flow().source(),
        "examples": {"request": change.request, "histories": [observed(app, version)]},
    }


def admit(app):
    base = app.flow()
    prior = {}
    for version in range(5):
        flow = base
        if version:
            change = app.changes[version - 1]
            flow = edit(base, change.rule, "when", change.desired)
        status = verify_flow(flow)
        if status["status"] != "proved":
            raise RuntimeError((app.name, version, status.get("code")))
        raw, answer, old, changed = corpus(app, version, check=flow)
        for lang in LANGUAGES:
            result = tested(flow, lang, raw, answer)
            if result["outcome"] != "pass":
                raise RuntimeError((app.name, version, lang, result))
            if not version:
                prior[lang] = result["observed"]
        if not version:
            continue
        if (
            changed == 0
            or changed >= raw.count(b"\n")
            or any(d != sha(old) or d == sha(answer) for d in prior.values())
        ):
            raise RuntimeError("unchanged mutation survived")
        public = material(app, version)
        from axiom.guard_search import fits
        from axiom.policy_examples import read_examples

        _, examples = read_examples(base, json.dumps(public["examples"]).encode())
        if fits(base, examples) or not fits(flow, examples):
            raise RuntimeError("example must reject the old policy")
        yield (
            public,
            dict(
                task=public["name"],
                family=app.family,
                inputs=raw.count(b"\n"),
                change=changed,
                preserve=raw.count(b"\n") - changed,
                prior=base.identity,
                events=sha(raw),
                original=sha(old),
                oracle=sha(answer),
            ),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("admission", type=Path)
    parser.add_argument("--app", choices=[a.name for a in APPS])
    args = parser.parse_args()
    if args.public.exists() or args.admission.exists():
        parser.error("use fresh paths")
    entries = []
    rows = []
    for app in APPS:
        if args.app and app.name != args.app:
            continue
        for public, row in admit(app):
            print(row["task"], row["inputs"], row["change"], flush=True)
            entries.append(public)
            rows.append(row)
    with args.public.open("x", encoding="ascii", newline="\n") as f:
        json.dump(entries, f, indent=2)
        f.write("\n")
    with args.admission.open("x", encoding="ascii", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
