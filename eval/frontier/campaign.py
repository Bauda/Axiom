"""Plan, run, resume, score and compare an explicitly approved public development campaign."""

import argparse
import json
from pathlib import Path

from . import account
from .account import Blocked
from .analysis import report
from .capture import capture, restore, score
from .conversation import PAYMENTS
from .providers import MODELS, OPENAI, ProviderError
from .schedule import MATRICES, amount, plan


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    for action in ("plan", "run", "resume", "balance", "score", "report", "compare"):
        sub = actions.add_parser(action)
        if action != "plan":
            sub.add_argument("trial", type=Path)
        if action in ("plan", "run", "resume"):
            sub.add_argument("--model", choices=MODELS, default=OPENAI)
            sub.add_argument("--matrix", choices=tuple(MATRICES), default="primary")
            sub.add_argument(
                "--max-usd", type=amount, default=0, help="Exact USD ceiling, defaults to zero"
            )
        if action in ("run", "resume"):
            sub.add_argument(
                "--authorize-paid",
                required=True,
                metavar="PLAN_AND_CAP_DIGEST",
                help="Operator approval of this public-data transmission and budget",
            )
        if action == "compare":
            sub.add_argument("local", type=Path, help="Original 044 local attempt table")
        if action in ("compare", "report"):
            sub.add_argument("--out", type=Path, help="Fresh path for sanitized attempt rows")
    return cli


def execute(args):
    if args.action in ("plan", "run", "resume"):
        campaign = plan(args.model, args.matrix, args.max_usd)
        if args.action == "plan":
            return campaign.describe()
        return capture(args.trial, campaign, args.authorize_paid, resume=args.action == "resume")
    if args.action == "balance":
        campaign, _ = restore(args.trial)
        return account.balance(args.trial / PAYMENTS, campaign.budget)
    if args.action == "score":
        return score(args.trial)
    return report(args.trial, getattr(args, "local", None), args.out)


def main():
    cli = parser()
    try:
        result = execute(cli.parse_args())
    except (Blocked, ProviderError) as err:
        cli.error(str(err))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
