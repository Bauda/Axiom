"""Check both public histories and every transition of the new applications."""

import argparse
import csv
import json
from pathlib import Path

from axiom.flow_cli import edit
from axiom.flow_verify import verify_flow
from axiom.guard_search import fits
from axiom.policy_examples import read_examples

from ..marv.check import replacement
from ..marv.policy import tested as marv
from ..policies.admission import LANGUAGES, corpus, sha
from ..policies.engine import tested
from ..policies.materials import encode
from ..policies.model import fields
from . import oracles
from .catalog import recording, shelf
from .data import pages, samples
from .editing import clip, palette
from .play import rally, trail
from .scheduling import roster, studio

APPS = (clip, palette, studio, roster, shelf, recording, pages, samples, rally, trail)


def history(app, version, events):
    row = tuple(False if high is None else 0 for _, high in fields(app.state))
    result = []
    step = getattr(oracles, app.name)
    for event in events:
        code, row = step(version, event, row)
        result.append([event, [code, row[0]]])
    return result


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
        "examples": {
            "request": change.request,
            "histories": [
                history(app, version, events) for events in (change.difference, change.keep)
            ],
        },
    }


def table(app, version, flow=None):
    raw, target, previous, changed = corpus(
        app, version, check=flow, oracle=getattr(oracles, app.name)
    )
    size = raw.count(b"\n")
    if version and not 0 < changed < size:
        raise ValueError("the unchanged mutation must fail but keep some transitions")
    row = dict(
        task=app.name + "_" + str(version),
        family=app.family,
        inputs=size,
        change=changed,
        preserve=size - changed,
        prior=app.flow().identity,
        events=sha(raw),
        original=sha(previous),
        oracle=sha(target),
    )
    return raw, target, previous, row


def prepare(task, approved):
    app = next(a for a in APPS if a.name == task.public["app"])
    version = int(task.name.rsplit("_", 1)[1])
    if not 1 <= version <= 4 or encode(material(app, version)) != encode(task.public):
        raise ValueError("task mismatch")
    raw, target, previous, row = table(app, version)
    if {key: str(val) for key, val in row.items()} != approved:
        raise ValueError("approval mismatch")
    return app.flow(), raw, target, previous


def check_examples(base, flow, public):
    _, histories = read_examples(base, encode(public["examples"]))
    if (
        len(histories) != 2
        or fits(base, histories[:1])
        or not fits(base, histories[1:])
        or not fits(flow, histories)
    ):
        raise ValueError((public["name"], "expected one failing and one retained history"))


def admit(app, *, native=True):
    base = app.flow()
    prior = None
    for v in range(5):
        old = None if not v else app.changes[v - 1]
        flow = base if not old else edit(base, old.rule, "when", old.desired)
        proof = verify_flow(flow)
        if proof["status"] != "proved":
            raise ValueError((app.name, v, proof))
        raw, target, previous, row = table(app, v, flow)
        if not v:
            prior = sha(target)
        if prior != sha(previous):
            raise ValueError("original mismatch")
        if native:
            for lang in (*LANGUAGES, "marv"):
                if lang == "marv":
                    option = replacement(base, old) if old else None
                    result = marv(base, raw, target, option)
                else:
                    result = tested(flow, lang, raw, target)
                if result["outcome"] != "pass" or result["observed"] != row["oracle"]:
                    raise ValueError((app.name, v, lang, result))
        if v:
            public = material(app, v)
            check_examples(base, flow, public)
            yield public, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("admission", type=Path)
    args = parser.parse_args()
    if args.public.exists() or args.admission.exists() or args.public == args.admission:
        parser.error("use distinct new paths")
    entries = []
    rows = []
    for app in APPS:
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
