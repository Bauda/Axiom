"""External full-table grading after generation, including a Python choice replay."""

import re

from axiom.core import Fault
from axiom.flow import names
from axiom.flow_cli import edit

from ..change_judge import clean
from ..marv.policy import slot
from ..marv.policy import tested as marv
from ..policies.engine import tested
from ..policies.grading import INFRA, condition, selected
from ..policies.meter import meter
from ..sandbox import Unavailable
from .study import ASSISTANCE, VIEWS, choices


def marv_condition(flow, body):
    label, sep, expression = body.partition(":")
    label = label.strip()
    expression = expression.strip()
    if (
        not sep
        or label not in {r.name for r in flow.rules[:-1]}
        or not slot(expression, names(flow.scope))
    ):
        return None
    return label, expression


def evaluate(task, arm, language, body, data):
    flow, raw, target, previous = data
    override = None
    index = ""
    options = choices(task, arm)
    if options:
        report = ASSISTANCE[task.name]["report"]
        if not re.fullmatch(r"[1-6]", body) or int(body) > len(options):
            return {"outcome": "format"}
        index = options[int(body) - 1]
        choice = report["choices"][index - 1]
        if language == "axiom":
            flow = selected(task, flow, report, index)
        elif language == "python":
            override = choice["rule"], choice["display"]
        else:
            raise ValueError("unregistered projection")
    elif language == "marv":
        override = marv_condition(flow, body)
        if override is None:
            return {"outcome": "format"}
        return marv(flow, raw, target, override, previous=previous)
    else:
        override = condition(flow, body, language)
        if override is None:
            return {"outcome": "format"}
        if language == "axiom":
            flow = edit(flow, override[0], "when", override[1])
            override = None
    result = tested(flow, language, raw, target, override, previous=previous)
    return {**result, "selected": index}


def grade(task, view, answer, data):
    if answer["stage"] != "generated":
        return {"outcome": "infrastructure"}
    arm = answer["job"]["arm"]
    if view not in VIEWS[arm] or answer["job"]["task"] != task.name:
        raise ValueError("wrong grade")
    reply = answer["reply"]
    if reply["stop"] == "length":
        return {"outcome": "truncated"}
    if "rejection" in reply:
        return {"outcome": reply["rejection"]}
    text = reply["output"]
    language = view.partition("-")[0]
    if language == "marv":
        text = re.sub(r"^\s*```(?:marv|mv)[ \t]*\r?\n", "```\n", text, count=1)
    body = clean(text)
    if not body:
        return {"outcome": "empty"}
    with meter() as info:
        try:
            result = evaluate(task, arm, language, body, data)
        except Fault as e:
            cause = e.info.get("detail", {}).get("code")
            if e.code in INFRA or cause in INFRA or e.code == "flow_menu":
                raise Unavailable(e.code) from e
            result = {"outcome": e.code, "detail": e.json()}
    return {**result, **info}
