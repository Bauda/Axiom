"""Deterministic, local retrieval shared by the shell and the scoped session."""

import re
from functools import lru_cache

from . import VERSION, card
from .core import ARITY, TYPES, Fault, digest
from .repairs import RECOVERY
from .session import MAX_REPLY, MODES, OPERATIONS, encoded
from .topics import BATCH, CLI, FLOW, MODULE, SEQUENCE, STORE, records

SCHEMA = 1
PREVIOUS = "0.1.0.dev34"
VERSIONS = (
    "0.1.0.dev1",
    "0.1.0.dev2",
    "0.1.0.dev3",
    "0.1.0.dev4",
    "0.1.0.dev5",
    "0.1.0.dev6",
    "0.1.0.dev7",
    "0.1.0.dev8",
    "0.1.0.dev9",
    "0.1.0.dev10",
    "0.1.0.dev11",
    "0.1.0.dev12",
    "0.1.0.dev13",
    "0.1.0.dev14",
    "0.1.0.dev15",
    "0.1.0.dev16",
    "0.1.0.dev17",
    "0.1.0.dev18",
    "0.1.0.dev19",
    "0.1.0.dev20",
    "0.1.0.dev21",
    "0.1.0.dev22",
    "0.1.0.dev23",
    "0.1.0.dev24",
    "0.1.0.dev25",
    "0.1.0.dev26",
    "0.1.0.dev27",
    "0.1.0.dev28",
    "0.1.0.dev29",
    "0.1.0.dev30",
    "0.1.0.dev31",
    "0.1.0.dev32",
    "0.1.0.dev33",
    PREVIOUS,
    VERSION,
)
ACTIONS = ("start", "get", "search", "error", "index", "changes", "check")
OPTIONS = ("query", "since", "type", "offset", "limit", "version", "budget")


@lru_cache(maxsize=1)
def catalog():
    """Only trusted, product-owned static data is indexed."""
    index, content = {}, {}
    for record in records():
        key = record["id"]
        if key in index or not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_-]+", key):
            raise Fault("documentation", at=key)
        content[key] = record
        index[key] = {
            k: record[k] for k in ("id", "summary", "types", "aliases", "related") if k in record
        }
        index[key].update(availability="available", digest=digest("record", record))
    for k, item in index.items():
        if not item["summary"] or set(item.get("related", ())) - index.keys():
            raise Fault("documentation", at=k)
    version = digest("reference", [VERSION, SCHEMA, index, card.start()])
    return index, content, version


def coverage():
    index, _content, identity = catalog()
    return dict(
        status="checked",
        digest=identity,
        records=len(index),
        commands=len(CLI),
        module_commands=len(MODULE),
        flow_commands=len(FLOW),
        batch_commands=len(BATCH),
        sequence_operations=len(SEQUENCE),
        batch_examples=sum("batch" in item for item in _content.values()),
        flow_examples=sum("flow" in item for item in _content.values()),
        module_examples=sum(
            "module" in item or "draft_module" in item for item in _content.values()
        ),
        administration=len(STORE),
        operations=len(OPERATIONS),
        edits=len(MODES),
        types=len(TYPES),
        operators=len(ARITY),
        diagnostics=len(RECOVERY),
        examples=sum("source" in item for item in _content.values()),
        repairs=sum("example" in item for item in _content.values()),
    )


def migration(since):
    if since not in VERSIONS:
        raise Fault("doc_version", available=list(VERSIONS))
    return {
        "since": since,
        "changes": []
        if since == VERSION
        else [
            *(
                [
                    "New offline records. Retrieve them with axc docs search, get or error, or use the session docs operation."
                ]
                if since == "0.1.0.dev1"
                else []
            ),
            *(
                [
                    "Use axc module verify FILE for typed calls and bounded tail groups. Module documents are separate from scalar workspace databases."
                ]
                if since in ("0.1.0.dev1", "0.1.0.dev2")
                else []
            ),
            *(
                [
                    "Use session.guide after begin on one editable binding for a live menu and an optional decoder grammar."
                ]
                if since in ("0.1.0.dev1", "0.1.0.dev2", "0.1.0.dev3")
                else []
            ),
            *(
                [
                    "Use module.revise to verify successive changes to one module body. Saving requires an owner-selected new output path and a full independent rebuild."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev5")
                else []
            ),
            *(
                [
                    "Use verify FILE --enumerate for an independent finite proof. Familiar edits now accept literal set and list membership and boolean xor."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev6")
                else []
            ),
            *(
                [
                    "In a delta, return prior(field=value) to rerun the original with updated inputs. The local name prior is now reserved in delta edits."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev7")
                else []
            ),
            *(
                [
                    "Use axc docs get language.flow for bounded tables, UTF-8 records and verified simultaneous changes. Native flow programs require explicit --stdio."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev8")
                else []
            ),
            *(
                [
                    "Right shifts consumed by a bit operation use bit-vector logic with checked counts. Existing syntax and runtime behavior are unchanged."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev9")
                else []
            ),
            *(
                [
                    "The owner can persist flow histories with flow.journal. Journal effects alone cannot grant file access. Use --stdio and an explicit log."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev10")
                else []
            ),
            *(
                [
                    "Use flow.compare to check legacy events across schema revisions. Use flow.migrate on a stopped journal with explicit defaults. See language.compatibility."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev11")
                else []
            ),
            *(
                [
                    "Let flow.suggest search one decision from public examples. Use flow.pick to recheck a selected guard and save to a fresh file. Regenerate menus made by other builds."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev12")
                else []
            ),
            *(
                [
                    "Function edits now support parallel name bindings, word updates and numeric tests. Boolean &, | and ^ are eager. Infix still requires boolean conditions."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev13")
                else []
            ),
            *(
                [
                    "Flow builds discharge freshly proved transition assertions and selected arithmetic checks. Pass --guarded to flow.build or flow.inspect for a fully guarded audit build."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev14")
                else []
            ),
            *(
                [
                    "Use axc docs get language.batch to process bounded binary slices. Require explicit temporary allocation and a --stdio grant for binary programs."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev15")
                else []
            ),
            *(
                [
                    "Rebuild standalone flows for the owned32-v1 storage boundary. Inspect object.inputs.abi. Use --guarded for old-row checks."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev16")
                else []
            ),
            *(
                [
                    "Use axc flow locate FILE EXAMPLES to inspect possible condition changes before spending time on suggestions. Regenerate saved menus after upgrading."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev17")
                else []
            ),
            *(
                [
                    "Rebuild binary programs for bounded frequency counting and stable ranks. Source and batch32-v1 storage requirements are unchanged."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev18")
                else []
            ),
            *(
                [
                    "Regenerate policy menus for path-based exception ranking. Inspect every changed condition, including the first choice, and run independent behavior checks."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev19")
                else []
            ),
            *(
                [
                    "Use module.compose to fill one function body from existing components. Review the proposed calls. The compiler checks the complete graph, including every caller."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev20")
                else []
            ),
            *(
                [
                    "Use module.suggest with one to eight typed calls and expected results. Select explicitly with module.connect, repeating --examples when provided. Both commands accept a verified non-tail definition or a bare gap. A menu cannot establish user intent."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev21")
                else []
            ),
            *(
                [
                    "Checked familiar edits now expand abs(x - y) as the distance max(x,y) - min(x,y) and abs(x) as distance to zero. Recheck infix sources including flow and batch formulas. Stored prefix programs retain their original meaning."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev22")
                else []
            ),
            *(
                [
                    "Use axc flow suggest FILE EXAMPLES --relative for changes involving differences between fields. Existing paths and --local keep their ordering. Regenerate saved menus with the current compiler before picking."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev23")
                else []
            ),
            *(
                [
                    "Flow verification now checks small rule witnesses against the full formula and can reuse the last witness to diagnose a false postcondition. The report adds witness_search counters. Regenerate proofs and any outstanding menus."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev24")
                else []
            ),
            *(
                [
                    "Use axc module compare BEFORE AFTER to verify equal entry behavior across refactorings with the same interface. Replayed differences refer to entry inputs. Unknown and unsupported do not certify a replacement."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev25")
                else []
            ),
            *(
                [
                    "Use axc module retire FILE OLD --using LIB --as DEST to replace a dependency with verified calls preserving existing results. The owner selects three disjoint namespaces. Add -o NEW for a fresh file only after review."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev26")
                else []
            ),
            *(
                [
                    "A module revision can use formula with a checked infix expression over parameters and preceding call results. Use axc module edit FILE NAME FORMULA to preview and add -o NEW for a fresh file. The original edit operation still takes prefix syntax."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev27")
                else []
            ),
            *(
                [
                    "Scalar multiplication checks can certify factor bounds or replay an attainable overflowing pair before an exact query. Recheck proofs under this version. Accepted syntax and checked arithmetic are unchanged."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev28")
                else []
            ),
            *(
                [
                    "Scalar overflow evidence may report operand_ranges for arithmetic on literal-divisor quotients or remainders. Reverify to refresh evidence. Syntax and arithmetic are unchanged."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev29")
                else []
            ),
            *(
                [
                    "Native scalar and module entry checks now support mathematical int when conservative intermediate bounds fit 256 signed bits. Logical ints remain exclusive to contracts. Rebuild old artifacts."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev30")
                else []
            ),
            *(
                [
                    "Use axc module retire FILE OLD --using LIB --as DEST --defaults for one verified call with one or two new literal settings per adapter. The ordinary search stays unchanged. See recipe.defaults."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev31")
                else []
            ),
            *(
                [
                    "Module retirement with --defaults tries universal settings on exhaustion within the same budget. Read restarted in each endpoint's search counters. See recipe.defaults."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev32")
                else []
            ),
            *(
                [
                    "Module suggest accepts optional --hint TEXT to score existing verified choices by name and call overlap. Read advice.best and check the behavior before connecting. Hints never write or run. See recipe.wiring."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev33")
                else []
            ),
            *(
                [
                    "In module retire --defaults, expect defaults/direct. If initial outputs agree, the fitter can ask for changing neighbors before proposing settings. Inspect probe_queries, probe_unknown and restarted. Verification remains mandatory. See recipe.defaults."
                ]
                if VERSIONS.index(since) < VERSIONS.index("0.1.0.dev34")
                else []
            ),
            "On a guided verify, add preview=true to see up to six legal inputs with original and edited results after a successful change. The display is advisory. See session.guide.",
            "Scalar syntax and definition IDs remain compatible. The verifier policy includes the compiler version.",
            "Workspace owner reads axc store head DB and audits the trusted tip. Run axc store revalidate DB REV before further writes. Drop old refs and begin again.",
        ],
    }


def weight(item, query):
    """Exact identifiers and aliases first, then term recall, with stable ties."""
    if not query:
        return 1
    key = item["id"]
    aliases = set(item.get("aliases", ()))
    if query in (key, *aliases):
        return 1000
    tokens = set(re.findall(r"[a-z0-9_]+", query))
    title = {*key.split("."), *aliases}
    words = set(re.findall(r"[a-z0-9_]+", item["summary"].casefold()))
    if key.startswith("arithmetic."):
        words |= {"safe", "integer", "numeric"}
    return 8 * len(title & tokens) + len(words & tokens)


def bounded(doc, limit):
    body = {"version": VERSION, "schema": SCHEMA, **doc}
    size = len(encoded(body))
    if size > limit:
        raise Fault("context_overflow", required_bytes=size, maximum=MAX_REPLY, hint="raise budget")
    return body


def page(action, query, ty, offset, limit, budget):
    index, _, _ = catalog()
    scores = []
    for key, item in index.items():
        if ty and ty not in item.get("types", ()):
            continue
        score = weight(item, query)
        if score:
            scores.append((-score, key))
    scores.sort()
    items = []

    def result():
        stop = offset + len(items)
        return dict(
            total=len(scores), offset=offset, items=items, next=stop if stop < len(scores) else None
        )

    for _, key in scores[offset : offset + limit]:
        entry = index[key]
        items.append(entry if action == "index" else {"id": key, "summary": entry["summary"]})
        try:
            bounded(result(), budget)
        except Fault:
            if len(items) == 1:
                raise
            items.pop()
            break
    return bounded(result(), budget)


def lookup(action="start", **opts):
    if action not in ACTIONS or opts.keys() - set(OPTIONS):
        raise Fault("usage", expected=ACTIONS)
    allowed = {"version", "budget"}
    if action in ("get", "search", "error", "index"):
        allowed.add("query")
    if action in ("index", "search"):
        allowed.update(("type", "offset", "limit"))
    if action == "changes":
        allowed.add("since")
    if opts.keys() - allowed:
        raise Fault("usage", expected=sorted(allowed))
    for k, v in opts.items():
        if type(v) is not (int if k in ("budget", "offset", "limit") else str):
            raise Fault("usage", k)
    if opts.get("version", VERSION) != VERSION:
        raise Fault("doc_version", available=[VERSION])
    budget = opts.get("budget", 4096)
    if not 256 <= budget <= MAX_REPLY:
        raise Fault("limit", resource="budget", minimum=256, maximum=MAX_REPLY)
    key = opts.get("query", "").strip().casefold()
    if action in ("search", "error", "get") and not key:
        raise Fault("usage", expected="query")
    if len(key) > 128:
        raise Fault("limit", resource="query")
    if action == "start":
        return bounded(card.start(), budget)
    if action == "changes":
        return bounded(migration(opts.get("since", "")), budget)
    if action == "check":
        return bounded(coverage(), budget)
    if action in ("search", "index"):
        ty, offset, limit = opts.get("type"), opts.get("offset", 0), opts.get("limit", 10)
        if ty is not None and ty not in TYPES:
            raise Fault("bad_type", expected=TYPES)
        if not 0 <= offset <= 100000 or not 1 <= limit <= 100:
            raise Fault("limit", resource="page")
        return page(action, key, ty, offset, limit, budget)
    _, content, _ = catalog()
    if action == "error" and not key.startswith("error."):
        key = "error." + key
    if key not in content:
        raise Fault("topic", hint="search the installed version", id=key)
    return bounded(content[key], budget)


def command(args):
    action = args[0] if args else "start"
    args = args[1:]
    opts = {}
    if args and not args[0].startswith("--"):
        opts["query"] = args[0]
        args = args[1:]
    if len(args) % 2:
        raise Fault("usage", expected="--option value")
    for flag, value in zip(args[::2], args[1::2], strict=True):
        k = flag.removeprefix("--")
        if not flag.startswith("--") or k in opts or k not in OPTIONS:
            raise Fault("usage", expected=OPTIONS)
        if k in ("budget", "limit", "offset"):
            if not re.fullmatch("[0-9]{1,6}", value):
                raise Fault("usage", k)
            value = int(value)
        opts[k] = value
    return lookup(action, **opts)


if __name__ == "__main__":
    import json
    from pathlib import Path

    Path("docs/agent/coverage.json").write_text(
        json.dumps(lookup("check"), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
