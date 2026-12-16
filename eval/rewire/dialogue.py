"""A causal editor. Its state can be reconstructed from public data and past events."""

from axiom.parse import parse

from ..conventional import unfence

ARMS = ("python", "rust", "calls", "menu", "questions", "quick")
ASSISTED = ("menu", "questions", "quick")
ASK = ("questions", "quick")
TURNS = 4
DEADLINE = 90
REQUEST_TIMEOUT = 60


def language(arm):
    if arm not in ARMS:
        raise ValueError("arm")
    return arm if arm in ("python", "rust") else "axiom"


def text(x, lang):
    return str(x) if lang == "python" else str(x).lower()


def project_card(t, lang):
    formals = ", ".join(f"{n}: {ty}" for n, ty in t["params"])
    bounds = ", ".join(
        f"{n} is 0..{limit}"
        for (n, _), limit in zip(t["params"], t["limits"], strict=True)
        if limit is not None
    )
    old = t["old"]
    api = []
    for v in t["api"]:
        sig = parse(v["ax"])
        form = ", ".join(f"{n}: {ty}" for n, ty in sig.params)
        api.append("api." + sig.name + "(" + form + ")" + v["description"].split(")", 1)[1])
    if lang == "rust":
        old = old.replace("api.", "api::")
        api = [s.replace("api.", "api::") for s in api]
    lines = [
        t["description"],
        f"Change select({formals}) -> {t['result']}. A u8 is an integer from 0 to 255.",
        bounds + ". All combinations including both boolean values are valid.",
        "Current behavior: " + t["initial"],
        "Current expression: " + old,
        "Available functions:",
        *api,
        "NEW REQUEST: " + t["request"],
        "Required examples:",
    ]
    for xs, y in t["examples"]:
        lines.append("select(" + ", ".join(text(x, lang) for x in xs) + ") = " + text(y, lang))
    return "\n".join(lines)


def edit_rule(lang):
    if lang == "python":
        return (
            "Return a Python expression for the function body, using api.name(...) calls, parameters, "
            "arithmetic, comparisons or a conditional expression. No imports or statements."
        )
    if lang == "rust":
        return (
            "Return a Rust 2021 expression for the function body. Use api::name(...) calls, parameters, "
            "checked arithmetic, comparisons or an if expression. No statements or macros."
        )
    return (
        "Return an Axiom call expression. Use only api.name(...) calls and input parameters. "
        "Nesting is allowed. No constants, operators or statements."
    )


def choice_grammar(n, *, reasoning):
    if not 1 <= n <= 6:
        raise ValueError("choice count")
    options = " | ".join(f'"{i}"' for i in range(n + 1))
    if not reasoning:
        return "root ::= " + options + "\n"
    # The pinned template opens the reasoning block in the prompt.
    # Allow the block to finish before imposing the single-digit choice.
    return r"root ::= !</think>* </think> [ \t\r\n]* (" + options + ")\n"


def render(t, arm, menu, kind, node, history):
    lang = language(arm)
    lines = [project_card(t, lang)]
    grammar = None
    profile = "reason"
    if history:
        lines.extend(["Earlier actions and public feedback:", *history])
    if kind == "question":
        call = ", ".join(text(x, lang) for x in node["args"])
        lines.append(f"What result does the NEW REQUEST require for select({call})?")
        lines.extend(f"{i}. " + text(b["result"], lang) for i, b in enumerate(node["branches"], 1))
        lines.append("0. None of these. Switch to writing the expression yourself.")
        instruction = "Choose the required output. Reply with its option number only."
        if arm == "quick":
            profile = "sample"
        grammar = choice_grammar(len(node["branches"]), reasoning=profile == "reason")
    elif kind == "menu":
        lines.append("Options that pass both examples. Check the entire request.")
        lines.extend(f"{o['choice']}. {o['expression']}" for o in menu["options"])
        instruction = (
            "Reply with the number of the correct option. If none is correct, write your own. "
            + edit_rule(lang)
        )
    elif kind == "edit":
        instruction = edit_rule(lang)
    else:
        raise ValueError("stage")
    messages = [
        dict(
            role="system",
            content="Implement the requested change for all valid inputs. Keep the interface. "
            "Only the final answer is applied. No explanation, quotes or markdown.",
        ),
        dict(role="user", content="\n".join([*lines, instruction])),
    ]
    return dict(type="model", kind=kind, messages=messages, grammar=grammar, profile=profile)


class Dialogue:
    def __init__(self, t, arm, menu):
        self.t, self.arm, self.lang = t, arm, language(arm)
        self.menu = menu if arm in ASSISTED else None
        self.options = [] if not self.menu else self.menu["options"]
        self.history = []
        self.turns = self.edits = 0
        self.questions = 0
        self.pending = None
        self.selected = None
        self.final = None
        self.stage = None
        self.node = None
        if arm in ASK and self.options:
            self.move(menu["decision"]["tree"])

    def move(self, node):
        self.node = node
        if "choice" in node:
            self.select(node["choice"])

    def select(self, i):
        if not 1 <= i <= len(self.options) or self.options[i - 1]["choice"] != i:
            raise ValueError("incorrect option")
        self.selected = i
        self.pending = self.options[i - 1]["expression"]
        self.node = None

    def next(self):
        if self.stage is not None:
            return dict(type="final", stage=self.stage, edit=self.final, selected=self.selected)
        if self.pending is not None:
            return dict(type="check", lang=self.lang, text=self.pending)
        if self.turns >= TURNS:
            raise ValueError("unfinished action")
        kind = "edit"
        if self.node is not None and (
            self.turns < TURNS - 1 or all("choice" in b["then"] for b in self.node["branches"])
        ):
            kind = "question"
        elif not self.turns and self.options and self.arm == "menu":
            kind = "menu"
        return render(self.t, self.arm, self.menu, kind, self.node, self.history)

    def advance(self, request, result):
        if request != self.next() or self.stage is not None:
            raise ValueError("foreign action")
        if request["type"] == "check":
            self.final = self.pending
            self.pending = None
            self.edits += 1
            if result["stage"] == "passed" or self.turns >= TURNS:
                self.stage = result["stage"]
                return
            self.history.append(
                f"Edit {self.final[:200]!r} failed ({result['stage']}): " + result["detail"][:420]
            )
            self.selected = None
            self.node = None
            return
        self.turns += 1
        raw = result["output"]
        value = unfence(raw)
        if request["kind"] == "question":
            self.questions += 1
            branches = self.node["branches"]
            if value in [str(j) for j in range(1, len(branches) + 1)]:
                branch = branches[int(value) - 1]
                self.history.append(
                    f"Your earlier decision on {self.node['args']}: {branch['result']}."
                )
                self.move(branch["then"])
            else:
                self.history.append("You declined the suggested results. Write an expression.")
                self.node = None
                if self.turns >= TURNS:
                    self.stage = "declined" if value == "0" else "format"
            return
        if request["kind"] == "menu" and value in [str(o["choice"]) for o in self.options]:
            self.select(int(value))
            return
        self.pending = raw
        self.node = None
