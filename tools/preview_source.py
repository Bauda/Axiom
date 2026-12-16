"""Export only initial and final programs for 057. Run in the frozen 054 controller."""

import argparse
import runpy
from pathlib import Path

from eval.cold import observations
from eval.ledger import put
from eval.local import sha


def export(root, destination):
    tasks = Path(__file__).with_name("candidate_cold.py")
    if sha(tasks) != "c7ae355dd46b70ed9563ec29f783f4c6bef0466e0c4696a34a4721c48df4407b":
        raise ValueError("changed exercises")
    design = runpy.run_path(tasks)["CANDIDATE"]
    data = []
    for cell in observations(root, design):
        job = cell["job"]
        snapshot = cell["snapshot"]
        r = snapshot["after"]["revision"] - snapshot["before"]["revision"]
        if r not in (0, 1):
            raise ValueError("foreign revision")
        if r:
            data.append(
                dict(
                    id=job["id"],
                    before=design.case(job["task"]).source,
                    after=snapshot["after"]["source"],
                )
            )
    if len(data) != 33:
        raise ValueError("incomplete")
    print(len(data), put(destination, "previews", data))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trial", type=Path)
    cli.add_argument("private", type=Path)
    args = cli.parse_args()
    if args.private.resolve().is_relative_to(Path.cwd().resolve()):
        cli.error("private drafts must stay outside the source tree")
    export(args.trial, args.private)
