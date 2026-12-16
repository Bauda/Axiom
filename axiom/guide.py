"""One focused transaction. Clients retain refs and pass only the display to the model."""

import json
import keyword
import textwrap

from . import VERSION
from .core import BOUNDS, Fault
from .session import encoded

STAGES = {
    "read": ("inspect",),
    "check": ("verify", "inspect"),
    "edit": ("write", "inspect"),
    "review": ("verify", "inspect", "write"),
    "ready": ("commit", "write", "inspect"),
}
HELP = {
    "inspect": "show inputs, rules and current draft",
    "verify": "check this draft over every allowed input",
    "write": "follow with a space and a complete Python function body",
    "commit": "publish the verified change and finish",
    "docs": "follow with a space and an installed topic ID",
    "abort": "discard the transaction",
}
GENERAL = ("docs", "abort")


def grammar(actions):
    alternatives = []
    for action in actions:
        if action == "write":
            alternatives.append(r'"write " [ -~\t\n]+')
        elif action == "docs":
            alternatives.append(r'"docs " [a-z][a-z0-9_-]* "." [a-z][a-z0-9_-]*')
        else:
            alternatives.append(json.dumps(action))
    return "root ::= " + " | ".join(alternatives) + "\n"


def describe(d):
    def kind(t):
        return "bool" if t == "bool" else "int"

    params = ", ".join(f"{n}: {kind(t)}" for n, t in d.params)
    bounds = {n: (BOUNDS[t] if t != "bool" else [False, True]) for n, t in d.params}
    bounds["result"] = BOUNDS.get(d.ret, [False, True])
    return f"def {d.name}({params}) -> {kind(d.ret)}:\nAllowed values {encoded(bounds)}"


def screen(service, name, stage, op, result, *, display=None):
    ref = service.refs[name]
    d = service.drafts[name]
    actions = STAGES[stage] + GENERAL
    lines = [f"Axiom {VERSION} | {name}"]
    if display:
        lines.append(display)
    if stage == "edit":
        lines.extend(
            [
                describe(d),
                "Use write followed by Python code. Return a value on every path. Integer arithmetic, // for floor, True and False. No imports, effects or Markdown.",
            ]
        )
    lines.append("Reply with one command. Available now")
    lines.extend(f"{k}  {HELP[k]}" for k in actions)
    return dict(
        status="guiding",
        ref=ref,
        stage=stage,
        actions=actions,
        grammar=grammar(actions),
        action=op,
        observation=result,
        display="\n".join(lines),
    )


def terminal(action, result):
    return dict(
        status=result["status"],
        action=action,
        observation=result,
        display=encoded(result),
        actions=[],
    )


def guide(service, name, request):
    if name not in service.editable or service.editable != {name}:
        raise Fault("permission", name, hint="guide needs exactly one editable binding")
    ref = service.refs[name]
    d = service.drafts[name]
    if any(keyword.iskeyword(n) for n in d.names):
        raise Fault("grammar_types", expected="Python-compatible parameter names")
    phase = service.focus.get(ref, "read")
    if "text" not in request:
        return screen(service, name, phase, "start", {}, display="A transaction is already open.")
    cmd = request["text"].strip().replace("\r\n", "\n")
    parts = cmd.split(None, 1)
    op = parts[0] if parts else ""
    payload = parts[1] if len(parts) == 2 else None
    if op not in (*STAGES[phase], *GENERAL) or (op in ("write", "docs")) != (payload is not None):
        result = dict(status="error", code="guide_action", allowed=STAGES[phase] + GENERAL)
        return screen(service, name, phase, "invalid", result, display=encoded(result))
    if op == "abort":
        return terminal(op, service.request({"op": "abort"}))
    if op == "docs":
        result = service.request({"op": "docs", "action": "get", "query": payload})
        return screen(service, name, phase, op, result, display=encoded(result))
    if op == "commit":
        result = service.request({"op": "commit"})
        if result.get("status") == "committed" or service.base is None:
            return terminal(op, result)
        return screen(service, name, phase, op, result, display=encoded(result))
    if op == "inspect":
        result = service.request({"op": "context", "ref": ref})
        if "code" in result:
            return screen(service, name, phase, op, result, display=encoded(result))
        info = (
            describe(d)
            + "\nCore rules and draft (prefix notation)\n"
            + encoded({k: result[k] for k in ("effects", "pre", "post", "body", "holes")})
        )
        if phase == "read":
            phase = "check"
    elif op == "verify":
        result = service.request({"op": "verify", "ref": ref})
        if result.get("status") == "proved" and phase == "review" and d != service.pinned[name]:
            phase = "ready"
        else:
            phase = "edit"
        info = encoded(result)
        if phase == "ready" and request.get("preview"):
            from .preview import outcomes

            info += "\n" + outcomes(service.pinned[name], d)
    else:
        text = textwrap.dedent(payload)
        result = service.request({"op": "patch", "ref": ref, "mode": "function", "text": text})
        info = encoded({k: v for k, v in result.items() if k != "ref"})
        if "ref" in result:
            service.focus.pop(ref, None)
            ref = result["ref"]
            phase = "review" if result["changed"] else "edit"
            info += "\nProposed replacement\n" + text
        else:
            phase = "edit"
    service.focus[ref] = phase
    return screen(service, name, phase, op, result, display=info)
