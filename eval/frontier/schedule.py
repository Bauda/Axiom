"""An explicitly priced development comparison on the public 044 edits."""

import re
from dataclasses import asdict, dataclass
from pathlib import Path

from axiom.core import digest

from ..local import sha
from ..upgrade.dialogue import DEADLINE, REQUEST_TIMEOUT, TURNS, Dialogue
from ..upgrade.study import inventory, schedule
from ..upgrade.study import plan as local_plan
from .account import Blocked, Budget
from .providers import DATE, OPENAI, VERSION, Meter, Request, card, dollars

MATRICES = {"primary": ("python",), "controls": ("python", "rust", "compact", "dynamic")}
LIMIT = 4096
ORDER = "ac85482f67f94eada44020fd502347a70f9c377fc7199acf599a9916cdfc52b5"
SOURCES = "5e05b5d880db6b2aa3da70b2facc8825fd7905d585873c066515dc7d16753bf0"


def amount(value):
    """Fixed-point US dollars only. Never round a cap upwards."""
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:0|[1-9][0-9]{0,7})(?:\.[0-9]{1,9})?", value
    ):
        raise ValueError("use a nonnegative decimal with at most nine places")
    whole, _, fraction = value.partition(".")
    return int(whole) * 10**9 + int(fraction.ljust(9, "0"))


def outgoing(action, model, timeout):
    instruction, user = action["messages"]
    if action["type"] != "model" or instruction["role"] != "system" or user["role"] != "user":
        raise Blocked("unexpected public action")
    return Request(model, user["content"], instruction["content"], LIMIT, timeout)


@dataclass(frozen=True)
class Campaign:
    spec: dict
    jobs: list
    budget: Budget

    @property
    def model(self):
        return self.budget.model

    def authorize(self, token):
        if not self.budget.ceiling_nanousd or self.budget.identity != token:
            raise Blocked("positive ceiling and explicit approval of the exact campaign required")
        if (
            not self.spec["frozen_local_inputs"]
            or self.spec["kind"] != "development"
            or self.budget.plan != digest("hosted-development-plan", self.spec)
            or self.budget.model != self.spec["model"]
            or self.spec["allocation"] != digest("hosted-development-order", self.jobs)
        ):
            raise Blocked("use the frozen public comparison revision")
        if self.budget.ceiling_nanousd < self.spec["reserve_per_call"]:
            raise Blocked("ceiling below conservative single-call reservation")

    def describe(self):
        return dict(
            **self.spec,
            plan=self.budget.plan,
            plan_and_cap_digest=self.budget.identity,
            ceiling_usd=dollars(self.budget.ceiling_nanousd),
            authorized=False,
            paid_calls=0,
        )


def plan(model=OPENAI, matrix="primary", ceiling=0):
    local = local_plan()
    tasks, menus = inventory()
    arms = MATRICES[matrix]
    jobs = []
    lengths = []
    for slot in schedule(tasks, menus):
        if slot["arm"] not in arms:
            continue
        key = slot["task"]
        action = Dialogue(tasks[key], slot["arm"], menus[key]).next()
        req = outgoing(action, model, REQUEST_TIMEOUT)
        if digest("upgrade-start", action) != slot["start"]:
            raise Blocked("changed initial action")
        job = {**slot, "paired_local": slot["id"], "first": req.identity}
        job["id"] = digest("hosted-development-job", [model, matrix, job])
        jobs.append(job)
        lengths.append(len((req.task + req.instructions).encode()))
    attempts = len(jobs)
    if attempts != len(arms) * 120 or len({j["id"] for j in jobs}) != attempts:
        raise Blocked("incomplete schedule")
    # Price scenario only. The actual broker reserves for the full input window.
    guess = attempts * 2
    inputs, outputs = 1200, 1200
    quote = Meter(inputs, 0, 0, 0, outputs, None).cost(model) * guess
    ceiling_per_call = Request(model, "plan", "price", LIMIT, REQUEST_TIMEOUT).reserve
    sources = {p.name: sha(p) for p in sorted(Path("eval/frontier").glob("*.py"))}
    spec = dict(
        kind="development",
        study="045",
        local_study="044",
        locked=False,
        model=model,
        matrix=matrix,
        provider_version=VERSION if model != OPENAI else None,
        prices_as_of=DATE,
        rates_nanousd=[asdict(card(model, n)) for n in (1, 900000)],
        sources=digest("hosted-development-code", sources),
        local_files={
            k: local[k] for k in ("public", "menus", "admission", "sources", "compiler", "order")
        },
        frozen_local_inputs=(
            local["sources"] == SOURCES
            and local["order"] == ORDER
            and local["menus"] == "bcc76bcc43c6649c269f5cdfa88bd38c51c3bc89fcebedabc26ee63d1a9e9729"
            and local["admission"]
            == "c680d5894ceea366646d2cc1700120cc4510f7e8b741cbb18dc069ebe81f340a"
        ),
        allocation=digest("hosted-development-order", jobs),
        arms=list(arms),
        primary="python",
        projects=20,
        tasks=40,
        repeats=local["seeds"],
        sampling_seed_supported=False,
        attempts=attempts,
        deadline_s=DEADLINE,
        request_s=REQUEST_TIMEOUT,
        turns=TURNS,
        max_requests=attempts * TURNS,
        max_generated_per_request=LIMIT,
        max_generated=attempts * TURNS * LIMIT,
        first_prompt_bytes=[min(lengths), max(lengths)],
        reserve_per_call=ceiling_per_call,
        reserve_per_call_usd=dollars(ceiling_per_call),
        scenario=dict(
            requests=guess,
            input_tokens=guess * inputs,
            generated=guess * outputs,
            standard_usd=dollars(quote),
            serial_seconds=guess * 15,
            retained_mib=round(attempts * 256 / 1024, 2),
            assumptions="Two calls per attempt, 1200 input and 1200 output tokens, 15 seconds per call, 256 KiB storage per attempt",
        ),
        exclusions=[
            "private work",
            "external holdout",
            "full repository tools",
            "operator labor",
            "local electricity",
            "provider taxes and negotiated rates",
        ],
        disclosure="Public task descriptions, examples, APIs, visible edits and public compiler feedback only",
    )
    return Campaign(spec, jobs, Budget(digest("hosted-development-plan", spec), model, ceiling))
