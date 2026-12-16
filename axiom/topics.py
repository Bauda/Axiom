"""Offline agent records. The CLI, session and index share this inventory."""

from .card import EXAMPLE
from .core import ARITH, ARITY, BITS, BOUNDS, LOGIC, ORDER, TYPES
from .parse import MAX_ARGS, MAX_BYTES, MAX_DEPTH, MAX_NODES
from .repairs import RECOVERY, example
from .session import MODES, OPERATIONS

BATCH = {
    "check": (
        "FILE",
        "Resolve binary formats, effects, formula types, stage names, storage ceilings, interface and program ID. A typed document can fail verification.",
    ),
    "verify": (
        "FILE",
        "Prove element safety and output constraints, prove accumulator induction and key bounds, then run the sample. Refutations can use unreachable states. Inspect the obligation path and witness.",
    ),
    "fmt": (
        "FILE",
        "Return canonical source with typed prefix formulas. Names are retained. Write the source field to a fresh .axb file.",
    ),
    "sample": (
        "FILE",
        "Prove and execute the declared nonempty example with the interpreter. Compare input_hex and output_hex with independently derived bytes.",
    ),
    "run": (
        "FILE --stdio",
        "Verify, then read one binary batch through EOF and emit raw bytes. Supply a file for the source. Errors go to stderr. Partial records or excess data fail the whole run.",
    ),
    "edit": (
        "FILE STAGE FORMULA [-o NEW_PATH]",
        "Replace an existing map, where, group, scan or reduce expression by stage name. Reprove both versions. Compare the sample in the receipt. Save only to a new file. The contract, layout, initial state and permissions stay fixed.",
    ),
    "build": (
        "FILE -o NEW_PATH [--guarded]",
        "Verify and emit a standalone x86-64 binary. Launch NEW_PATH --stdio. Use --guarded to retain proved assertions in an audit build. Check the process status before using output.",
    ),
    "inspect": (
        "FILE ir|optimized|assembly [--guarded]",
        "Verify and inspect generated LLVM or assembly and object evidence. Sorting and grouping call native library helpers.",
    ),
}

SEQUENCE = {
    "map": (
        'map = "x // 2"',
        "Replace each x with a checked u32 expression. Prove totality under the preceding filters.",
        "01010001",
    ),
    "where": (
        'where = "x < 3"',
        "Keep each x for which the boolean expression holds. Prove possible on the abstract incoming domain. Supply a sample that survives all stages or a terminal reduction.",
        "0102",
    ),
    "sort": (
        'sort = "asc"',
        "Order unsigned values by increasing asc or decreasing desc. Use bounded frequencies for few distinct words and four stable byte passes otherwise. Reserve two scratch word spans. The verifier assumes a permutation. Test order independently.",
        "01020303",
    ),
    "group": (
        'group = "x % 2"\ngroups = 2',
        "Stable partition by ascending u32 key. Supply 1 to 65536 groups. Prove key below groups. A final group can scatter directly by stable rank. Other groups use growable vectors. Time and storage linear in records plus groups. Allocation may fail.",
        "02030301",
    ),
    "unique": (
        "unique = true",
        "Keep the first item of each consecutive run of equal values. For distinct sorted values put sort before unique.",
        "030102",
    ),
    "take": (
        "take = 2",
        "Keep at most this many leading elements. Use an integer from 1 to 1048576. A later stage can reduce the length further.",
        "0303",
    ),
    "scan": (
        'scan = "max(x, acc)"\ninitial = 0\ninvariant = "acc <= 255"',
        "Emit each updated u32 accumulator. Empty input emits nothing. Prove the initial invariant and its preservation from any admitted state and element.",
        "03030303",
    ),
    "reduce": (
        'reduce = "min(x, acc)"\ninitial = 255\ninvariant = "acc <= 255"',
        "Final stage only. Emit one final u32 accumulator even when the stream is empty. The initial value must satisfy the invariant. The invariant alone must imply output requirements.",
        "01",
    ),
}

FLOW = {
    "locate": (
        "FILE EXAMPLES",
        "Find nonfinal conditions that might explain all failing histories. Report the first wrong reply per failure. A rule changing a stored row earlier can be responsible. No search or write. See recipe.policy.",
    ),
    "suggest": (
        "FILE EXAMPLES [--local | --relative] [-o NEW_MENU]",
        "Find changes to one existing rule guard. Use request and histories in the examples JSON. Rank exceptions using neighboring rules and stated boundaries. Use --local for small substitutions on complex rules. Use --relative for a change to the gap, ordering or difference between two quantities. Check both directions and equality. The order and choices are advisory. Save the menu to use flow.pick. See recipe.policy.",
    ),
    "pick": (
        "FILE EXAMPLES MENU INDEX -o NEW_PATH",
        "Select a one-based option from a menu made by flow.suggest. Rebuild the guard, reverify both programs, replay every example, regenerate choices and contrasts and save only to a new file. Test the behavior independently.",
    ),
    "compare": (
        "BEFORE AFTER [--default NAME=VALUE ...] [--except FORMULA]",
        "Prove equal admission, selected rows, updates and old output fields at the given defaults. The optional exception is a total predicate on old input fields. See language.compatibility.",
    ),
    "migrate": (
        "BEFORE AFTER LOG -o NEW_LOG [--default NAME=VALUE ...] [--expect TIP]",
        "Owner only. Require a higher schema and full compatibility. Recompute the checked history under the new flow. Refuse an existing destination, corrupt log, mismatch or unproved change.",
    ),
    "check": (
        "FILE",
        "Resolve typed record fields and ordered rule frames. Show effects, state bytes and identities. This does not prove the rules.",
    ),
    "verify": (
        "FILE",
        "Prove zero initialization, safe arithmetic, row invariants and transition guarantees. Guarded table bounds reject the frame before loading any row. Read witness_search for confirmed feasibility probes, fallbacks and replayed postcondition failures detected from a recent input. A witness cannot prove universal safety.",
    ),
    "fmt": (
        "FILE",
        "Render canonical TOML. Expression strings starting with @ use checked prefix syntax. Comments and original whitespace are omitted.",
    ),
    "sample": (
        "FILE",
        "Verify the flow and return its sample input and output as complete records with final line feeds.",
    ),
    "run": (
        "FILE --stdio [--journal LOG [--native] [--expect TIP]]",
        "Verify and stream LF-terminated tab-separated records. Use a file for the program. Replies go to stdout and errors to stderr. With a journal, replay first and sync complete records before replying. --native builds a fresh executable connected by pipes.",
    ),
    "journal": (
        "FILE init LOG | FILE audit LOG [--expect TIP] | FILE recover LOG -o NEW_LOG [--expect TIP]",
        "Owner only. Require read.journal and append.journal in addition to stdio. Create a fresh log, audit all frames by replay, or copy a checked prefix after a torn final entry. Use a local ordinary file in a trusted directory. See language.journal.",
    ),
    "build": (
        "FILE -o NEW_PATH [--guarded]",
        "Verify the flow and link a checked x86-64 native program. Execute it with --stdio. The process owns a private zero-initialized store. Fresh proofs can discharge row invariants and update assertions as well as add, subtract and multiply checks. Append --guarded for all checks. Input, key, field type, division, cast and shift guards remain.",
    ),
    "inspect": (
        "FILE ir|optimized|assembly [--guarded]",
        "Verify and inspect generated LLVM IR, optimized IR or assembly for the decoder and step. See object.inputs.abi for the store boundary and object.inputs.discharged for proof-guided checks. Append --guarded to compare.",
    ),
    "edit": (
        "FILE RULE SLOT FORMULA [-o NEW_PATH]",
        "Change a guard except the last, an existing set.FIELD or emit.FIELD. Use when for a guard. Verify before and after. Return source or save a new canonical file, preserving interface, effects and writable fields.",
    ),
}

MODULE = {
    "edit": (
        "FILE NAME FORMULA [-o NEW]",
        "Replace the final expression with checked infix using parameters and earlier call results only. Keep the calls, types and contracts. Read the proof and before and snapshot IDs. Add -o for a new file. See recipe.formula.",
    ),
    "retire": (
        "FILE OLD --using LIB --as DEST [--defaults] [-o NEW]",
        "Remove OLD. Adapt incoming calls to the approved, closed LIB using a fresh DEST. Recheck every preserved routine against its previous behavior. Save a complete new module only if proved. Read recipe.retire. For a single call with extra literal settings per adapter, opt in with --defaults. See recipe.defaults.",
    ),
    "compare": (
        "BEFORE AFTER",
        "Prove equal entry results on all valid inputs. Verify both documents and require the same positional types and contract. A behavior_change gives an entry input replayed on both. Unknown and unsupported do not certify a replacement. See recipe.equivalence.",
    ),
    "suggest": (
        "FILE NAME EXAMPLES [--hint TEXT]",
        "List checked calls that agree with the examples. A rough call expression may help. Use --hint to compare names and links, then inspect advice.best. Follow decision.tree with intended results. Missing branch means abstain. Review the expression and use module.connect. See recipe.wiring.",
    ),
    "connect": (
        "FILE NAME EXPR [--examples CASES] [-o NEW_PATH]",
        "Replace one complete non-tail function or fill a gap with an explicit call expression. Verify every binding and replay the supplied examples at NAME. Save only on success. See recipe.wiring.",
    ),
    "compose": (
        "FILE NAME [-o NEW_PATH]",
        "Fill one whole body ? with verified calls to existing functions. Keep the signature and all other bindings. Return a replacement and proof, or report ambiguity or a bounded search failure. See recipe.compose.",
    ),
    "check": (
        "FILE",
        "Resolve typed calls and compute snapshot identity, linked entry and worst-case function visits.",
    ),
    "verify": (
        "FILE",
        "Prove every definition against declared callee interfaces. Tail calls need strict decrease. A counterexample using abstract results can indicate an insufficient postcondition.",
    ),
    "revise": (
        "FILE NAME [-o NEW_PATH]",
        "Keep a verified module in memory. Change only NAME's final expression. Use edit for prefix or formula for checked infix. Send a head request on stdin for scope and revision. Save once with an owner-supplied new path after a fresh proof. See recipe.revise.",
    ),
    "impact": (
        "BEFORE AFTER",
        "Verify both documents in order. List changed interfaces and local bodies, proof reuse and relinking. Any unresolved callee blocks publication.",
    ),
    "run": (
        "FILE [ARG ...]",
        "Interpret the selected entry for one input. Check every nested call and contract including pending tail postconditions.",
    ),
    "build": (
        "FILE -o NEW_PATH",
        "Verify the entire document and link a checked native executable for its entry. Tail cycles use a loop. Same build prerequisites as cli.build.",
    ),
    "inspect": (
        "FILE ir | optimized | assembly",
        "Verify, lower reachable groups and inspect the native code before linking.",
    ),
}

CLI = {
    "batch": (
        "OP FILE [ARGS]",
        "Transform bounded binary slices with checked element formulas, filters, folds, sorting and stable grouping. See language.batch.",
    ),
    "flow": (
        "OP FILE [ARGS]",
        "Verify, edit and build bounded row machines with strict record decoding and an explicit stream grant. Start at language.flow.",
    ),
    "module": (
        "OP FILE [ARGS]",
        "Check, verify, compose, retire, suggest or connect calls, edit or revise, compare behavior or impact, interpret, build or inspect a self-contained module. See language.module.",
    ),
    "version": ("[--json]", "Get the exact compiler version. --version is equivalent."),
    "docs": (
        "[start | search QUERY | get ID | error CODE | index | changes --since VERSION | check]",
        "Retrieve offline records. Options --type TYPE, --offset N, --limit N, --budget N and --version VERSION. Use --json last.",
    ),
    "protocol": ("", "Read the generated JSON Schema for all session requests."),
    "session": (
        "DB [--read NAME | --edit NAME]...",
        "Owner starts a process with fixed grants. Send one JSON object per line. EOF discards drafts. Begin with hello or docs.",
    ),
    "store": (
        "OP DB [ARGS]",
        "Owner only. Manage verified snapshots. Save the event digest independently after writes.",
    ),
    "check": (
        "FILE",
        "Check structure and types. A draft can have holes. Only a separate verify discharges obligations.",
    ),
    "verify": (
        "FILE [--enumerate] [--timeout-ms 0..60000]",
        "Prove safety and the written postcondition over the entire nonempty precondition. Default 3000 ms and verify extra. For a solver-free cross-check use --enumerate over up to 65536 typed input tuples. Incomplete enumeration never passes. A product_bounds obligation certifies both factor ranges. product_extreme reports an actual replayed overflow. operand_ranges proves the outer guard from bounds valid for arbitrary typed numerators of quotients or remainders. Treat every status other than proved as unresolved or failed.",
    ),
    "fmt": (
        "FILE",
        "Get normalized prefix source including both effective contracts. The file stays unchanged.",
    ),
    "solve": (
        "FILE [--preserve OLD]",
        "Synthesize a unique answer to a contract with body ?. With OLD retain every legal prior output. A witness with two answers means ambiguous. Search is incomplete.",
    ),
    "compare": (
        "BEFORE AFTER [--except GUARD]",
        "Verify both at the same interface. Prove equal results outside a pure boolean prefix guard over the first definition's parameters. The protected domain must be nonempty.",
    ),
    "grammar": (
        "FILE [--delta]",
        "Bounded GBNF for prefix bodies at depth 5 with one numeric type plus bool. For u32 and bool use --delta for one to three guarded returns. Regenerate after signature changes. Always verify.",
    ),
    "put": (
        "FILE MODE TEXT",
        "Replace a body in memory. Get source from the reply. Modes --prefix --infix --math --function --delta. For the last two, TEXT of - reads stdin. Only one input may use stdin.",
    ),
    "build": (
        "FILE -o NEW_PATH [--guarded]",
        "Verify, emit an LLVM object and link it on x86-64 Linux or Windows. Requires verify and native extras plus cc or MSVC. Mathematical int in pre supports conservative bounds through 256 signed bits. Wider bounds return native_unsupported. Use --guarded to retain arithmetic guards.",
    ),
    "demo": (
        "midpoint | retry",
        "Exercise refutation, replay and a verified native repair in temporary storage. Requires native build tools.",
    ),
    "inspect": (
        "FILE ir | optimized | assembly",
        "Verify and inspect generated LLVM IR, optimized IR or machine assembly.",
    ),
    "run": (
        "FILE [ARG ...]",
        "Interpret one input including pre and post. Use decimal integers or true and false. A tested result covers just the supplied input.",
    ),
}

STORE = {
    "init": ("", "Create a new workspace with revision zero."),
    "head": ("", "Read the published revision, root, event and verifier policy."),
    "show": ("NAME [REV]", "Read a binding in the selected or current snapshot."),
    "history": ("[COUNT]", "Read recent events, default 20."),
    "audit": (
        "[EXPECTED_EVENT]",
        "Check the history, objects and proofs. Supply a trusted tip to detect history replacement.",
    ),
    "gc-plan": ("", "Check reachability without deleting data or reproving definitions."),
    "add": (
        "REV NAME FILE [NAME FILE]...",
        "Verify new definitions together against the expected snapshot. Use distinct bindings.",
    ),
    "rename": ("REV OLD NEW", "Change a binding while preserving the underlying definition."),
    "rollback": (
        "REV TARGET",
        "Restore a historical root as a new verified revision. History remains available.",
    ),
    "revalidate": (
        "REV",
        "Reverify the snapshot under the current compiler and proof policy before further edits.",
    ),
}

SESSION = {
    "guide": (
        "One editable binding. Use its ref without text to start. Show display to the model. Send one command in text with the latest ref. Use the returned GBNF only for the next command. Follow inspect, verify, write BODY, verify, commit. On the second verify set preview=true for up to six checked old and edited results in display. Compare these samples with the request before committing. A proof only covers the contract. Abort discards the whole transaction.",
        {"ref": "REF"},
    ),
    "hello": ("Discover operation names, modes and versions. No active transaction needed.", {}),
    "docs": (
        "Retrieve the installed reference. Default action start. Use get, search, index, error, changes or check. No transaction needed.",
        {"action": "get", "query": "session.patch"},
    ),
    "begin": (
        "Pin the current snapshot and return bindings. Supply revision to reject a different head.",
        {},
    ),
    "commit": (
        "Reprove and publish all changes atomically. Conflicts invalidate the transaction. Other failures leave drafts open for repair.",
        {},
    ),
    "abort": ("Drop all drafts and expire refs.", {}),
    "search": (
        "Find granted definitions by name or parameter substring, result or exact ordered types. Page with limit 1..32 and offset.",
        {"query": "clamp"},
    ),
    "context": (
        "Read the complete current body, signature, effects, holes and fixed contracts.",
        {"ref": "REF"},
    ),
    "source": ("Get the normalized draft source.", {"ref": "REF"}),
    "choices": (
        "Get candidate operators, literals and variables at a typed path. Syntax only. Child positions start at zero.",
        {"ref": "REF", "path": "body"},
    ),
    "holes": ("List unfinished paths and required types.", {"ref": "REF"}),
    "patch": (
        "Stage a body change on an editable ref. Replace the ref with the returned one on success. Use prefix, infix, math, function, delta, solve or reuse.",
        {"ref": "REF", "mode": "prefix", "text": "min x 9"},
    ),
    "check": ("Read the draft type status and pending holes.", {"ref": "REF"}),
    "verify": (
        "Prove the current draft. Supply full true for details. Commit only after proved.",
        {"ref": "REF"},
    ),
    "run": ("Test positional JSON arguments on the current draft.", {"ref": "REF", "args": [42]}),
    "compare": (
        "Check the draft against the pinned base. Optional except is a boolean prefix guard. A comparison is advisory.",
        {"ref": "REF"},
    ),
}

EDIT = {
    "prefix": (
        "Use a typed prefix expression in text. Optional session path defaults to body. A ? leaves a hole. Verify after editing.",
        {"text": "min x 9"},
    ),
    "infix": (
        "Python expression syntax with checked machine arithmetic and division toward zero. Type check only. Verify separately.",
        {"text": "min(x, 9)"},
    ),
    "math": (
        "Python expression syntax with mathematical integers and floor division. Proves the translation and the original contract. Machine intermediates must remain safe.",
        {"text": "return min(x, 9)"},
    ),
    "function": (
        "Use a matching definition or body with mathematical expressions. Assign locals, branch and return on every path. Even unused assignments must be safe. Both intent and contract must verify.",
        {"text": "if x > 9: return 9\nreturn x"},
    ),
    "delta": (
        "Use a Python-style function body with mathematical expressions. Return a new result on changed paths only. Falling through keeps previous, the verified original result. In a full definition append previous as the last parameter. Return prior(field=value) to run the original with updated inputs. Both intent and contract must verify.",
        {"text": "if x > 9: return 9"},
    ),
    "solve": (
        "Request a unique body from the written contract. No text. Ambiguous or unresolved results leave the current draft unchanged.",
        {},
    ),
    "reuse": (
        "Copy from another granted ref with matching ordered parameter and result types. Verify the copied body under the destination contract. No text.",
        {"from": "OTHER_REF"},
    ),
}

BEHAVIOR = {
    "add": ("Add without wrapping.", "4 2", 6),
    "sub": ("Subtract without wrapping or underflow.", "4 2", 2),
    "mul": ("Multiply without wrapping.", "4 2", 8),
    "div": (
        "Machine quotient truncates toward zero. Logical int uses floor. Reject zero and machine signed minimum over -1.",
        "5 2",
        2,
    ),
    "mod": ("Dividend minus quotient times divisor. Same rounding and guards as div.", "5 2", 1),
    "min": ("Take the smaller value after checking both arguments.", "4 2", 2),
    "max": ("Take the larger value after checking both arguments.", "4 2", 4),
    "band": ("Bitwise AND.", "5 3", 1),
    "bor": ("Bitwise OR.", "5 3", 7),
    "bxor": ("Bitwise exclusive OR.", "5 3", 6),
    "shl": ("Shift left. Count below width. No set bit may be lost.", "3 2", 12),
    "shr": ("Shift right with zero fill. Count below width.", "9 2", 2),
    "lt": ("Strictly less than.", "4 2", False),
    "le": ("Less than or equal.", "4 4", True),
    "gt": ("Strictly greater than.", "4 2", True),
    "ge": ("Greater than or equal.", "4 4", True),
    "eq": ("Equal values of the same type.", "4 4", True),
    "ne": ("Different values of the same type.", "false true", True),
    "and": ("Skip the second argument if the first is false.", "false true", False),
    "or": ("Skip the second argument if the first is true.", "false true", True),
    "not": ("Boolean negation.", "false", True),
    "if": ("Boolean test then exactly one branch of two equal types.", "false 1 2", 2),
    "int": ("Widen a machine integer to mathematical int in contracts only.", "result", 1),
    **{
        f"to_{t}": (
            f"Convert an integer to {t}. Contracts also allow logical int. Reject out-of-range values.",
            "2",
            2,
        )
        for t in BOUNDS
    },
}


def operator(op):
    group, signature, types, result = (
        "conversion",
        ("machine integer -> " if op == "int" else "integer -> ") + op.removeprefix("to_"),
        tuple(BOUNDS),
        op.removeprefix("to_"),
    )
    if op in ARITH:
        group, signature, result = (
            "arithmetic",
            "T T -> T, same numeric type, each machine intermediate checked",
            "u8",
        )
    elif op in BITS:
        group, signature, types, result = (
            "bits",
            "T T -> T, same unsigned type",
            ("u8", "u32"),
            "u8",
        )
    elif op in (*ORDER, "eq", "ne"):
        group, signature, result = "comparison", "T T -> bool, like numeric types", "bool"
        if op in ("eq", "ne"):
            types = TYPES
            signature += " or two booleans"
    elif op in (*LOGIC, "not"):
        group, signature, types, result = (
            "logic",
            "bool " * ARITY[op] + "-> bool",
            ("bool",),
            "bool",
        )
    elif op == "if":
        group, signature, types, result = "control", "bool T T -> T", TYPES, "u8"
    summary, operands, value = BEHAVIOR[op]
    expr = f"{op} {operands}"
    source = f"def f -> {result} effects pure body {expr}"
    if op == "int":
        source = f"def f -> u8 effects pure post eq {expr} 1 body 1"
    return dict(
        id=f"{group}.{op}",
        summary=summary,
        aliases=[op],
        types=types,
        signature=signature,
        arity=ARITY[op],
        effects=[],
        order="left to right, subject to short circuit",
        source=source,
        result=value,
        related=["language.definition"],
    )


def records():
    yield dict(
        id="language.definition",
        summary="Declare one UTF-8 scalar definition. Whitespace separates tokens. Prefix operators have fixed arity. Parameters are immutable.",
        syntax="def NAME (NAME:TYPE)* -> TYPE effects pure [pre BOOL] [post BOOL] body EXPR",
        names="[A-Za-z_][A-Za-z_0-9]{0,62} excluding keywords, operators and types",
        literals="Decimal, no leading zero, plus or negative zero. Boolean true false. Body hole ?.",
        types=TYPES,
        source=EXAMPLE,
        args=[42],
        result=10,
        related=["language.limits", "contracts.pre", "contracts.post", "effects.pure"],
        aliases=["syntax", "def", "body", "hole"],
    )
    yield dict(
        id="language.limits",
        summary="Finite expression trees. No loops, recursive calls or executable allocation.",
        bytes=MAX_BYTES,
        parameters=MAX_ARGS,
        nodes=MAX_NODES,
        depth=MAX_DEPTH,
        related=["language.definition"],
    )
    yield dict(
        id="language.identity",
        summary="SHA-256 over positional structure. Renaming a binder preserves the semantic hash. The interface covers ordered types, effects and contracts. A body change creates a new definition.",
        related=["store.history", "store.audit"],
    )
    yield dict(
        id="effects.pure",
        summary="Scalar expressions have no effects. No I/O, allocation, mutation of external state or imports. The native driver handles input and output.",
        syntax="effects pure",
        related=["language.definition"],
    )
    yield dict(
        id="contracts.pre",
        summary="Boolean entry rule over parameters. Defaults to true. Must be defined for every typed input and admit at least one. Untrusted entry checks it.",
        source="def f x:u8 -> u8 effects pure pre gt x 0 body sub x 1",
        args=[2],
        result=1,
        related=["contracts.post", "cli.verify"],
    )
    yield dict(
        id="contracts.post",
        summary="Boolean obligation for every admitted input. Only post can use result. Defaults to true, which leaves only safety. Widen explicitly with int.",
        source=EXAMPLE,
        args=[20],
        result=10,
        related=["contracts.pre", "conversion.int", "cli.verify"],
    )
    yield dict(
        id="recipe.prior",
        summary="Save the source as fare.ax. Run axc put fare.ax --delta with the change text. Only a direct return or conditional return may use prior. It calls the verified original with simultaneous keyword updates. Omitted inputs retain their original values even after local rebinding.",
        source="def fare ride:u8 fee:u8 waive:bool -> u8 effects pure pre le fee 10 body add min ride 240 fee",
        change="if waive: return prior(fee=0)",
        args=[60, 6, True],
        result=66,
        after=60,
        limits="Every updated argument must fit its original type. The original precondition must hold at the new arguments. The returned value must meet the existing postcondition at the original call. Expansion counts toward expression limits. No recursion or new effects.",
        related=["edit.delta", "error.prior_call", "error.intent_unproved"],
    )
    yield dict(
        id="recipe.enumerate",
        summary="Save the source as field.ax. Check all 256 inputs with axc verify field.ax --enumerate. Expect proved with pre_checked 256, admitted 128, executed 128. Compare to the separate symbolic verifier without --enumerate.",
        source="def field code:u8 -> u8 effects pure pre lt code 128 post eq band result 15 band code 15 body to_u8 bxor to_u32 code 32",
        args=[8],
        result=40,
        related=["cli.verify", "error.timeout"],
    )
    yield dict(
        id="recipe.distance",
        summary="For unsigned scores use abs(x - y) in a checked infix edit. It subtracts the smaller score from the larger. Bare x - y still requires x >= y. For a signed result the distance must fit.",
        aliases=["magnitude", "gap", "absolute"],
        types=["u8", "u32", "i64"],
        source="def gap x:u32 y:u32 -> u32 effects pure post eq int result if ge x y sub int x int y sub int y int x body sub max x y min x y",
        infix="abs(x - y)",
        args=[1, 4],
        result=3,
        related=["language.familiar", "edit.infix", "error.overflow"],
    )
    yield dict(
        id="language.familiar",
        summary="ASCII Python-style expressions, never executed as Python. Optional return, names, integer and boolean literals, + - * // %, comparisons, and or not, conditional expression, min max abs. Unary minus on literals only. Single in or not in against 1..16 like-typed nonnegative integer or boolean literals in a tuple, list or set. Boolean &, | and ^ evaluate both sides. Boolean ^ means inequality.",
        locals="A parameter name can be rebound locally. Write a, b = b, a for simultaneous assignment to 2..16 distinct names. Use += -= *= //= %= &= |= ^= <<= >>= on bound names. The original inputs and previous stay immutable. Do not assign previous, min, max or abs.",
        tests="In math, function and delta tests, an integer is true when nonzero. This also applies under not. Use boolean operands for and/or in value position and in checked infix.",
        bitwise="Numeric & | ^ << >> require like unsigned types. In math each operand must fit u32 before the operation. One complemented operand of & is allowed. Standalone shifts of two nonnegative literals fold in math if the left and result fit i64 and count < 63.",
        limits="4096 characters and 256 syntax nodes. Function edits allow 8192 characters, 512 syntax nodes and 192 continuation visits. Expanded core limits also apply.",
        distance="In checked edits abs(a - b) computes distance after checking both endpoints. abs(a) is distance to zero. Signed distances must fit. See recipe.distance.",
        related=["edit.math", "edit.infix", "edit.function", "edit.delta", "recipe.distance"],
    )
    yield dict(
        id="recipe.change",
        summary="Use one authorized transaction. Replace REF and NEW below with the latest successful handles. Keep the contract fixed.",
        base=EXAMPLE,
        requests=[
            {"op": "begin"},
            {"op": "context", "ref": "REF"},
            {"op": "patch", "ref": "REF", "mode": "delta", "text": "if x > 9: return 9"},
            {"op": "run", "ref": "NEW", "args": [42]},
            {"op": "verify", "ref": "NEW"},
            {"op": "commit"},
        ],
        expected=["editing", "context", "proved", 9, "proved", "committed"],
        related=["session.patch", "session.verify", "session.commit"],
    )
    yield dict(
        id="language.module",
        summary="Closed JSON module with a qualified entry and bindings. Each is a scalar definition or a signature without body plus optional let calls, optional tail and final prefix body. Let calls evaluate in order even if unused. The binding suffix matches its definition name.",
        syntax="let holds arrays [local, target, arg ...]. Arguments are prefix strings over parameters and prior locals. Only pure, complete definitions.",
        module={
            "format": 1,
            "entry": "total",
            "bindings": {
                "fee": "def fee n:u8 -> u8 effects pure post le result 5 body min n 5",
                "total": {
                    "signature": "def total n:u8 -> u8 effects pure",
                    "let": [["added", "fee", "n"]],
                    "body": "add added 1",
                },
            },
        },
        args=[6],
        result=6,
        related=[
            "module.verify",
            "module.build",
            "language.tail",
            "module.revise",
            "module.compare",
            "recipe.equivalence",
            "recipe.retire",
        ],
    )
    yield dict(
        id="recipe.equivalence",
        summary="Save the module from language.module as old.axm. Save this record's module as new.axm. Both calculate a fee and add one. Compare the full entries before using a refactoring.",
        syntax=[
            "axc module impact old.axm new.axm",
            "axc module compare old.axm new.axm",
            "axc module run new.axm 6",
        ],
        module={
            "format": 1,
            "entry": "total",
            "bindings": {
                "caps.fee": "def fee size:u8 -> u8 effects pure post le result 5 body if le size 5 size 5",
                "total": {
                    "signature": "def total size:u8 -> u8 effects pure",
                    "let": [["value", "caps.fee", "size"]],
                    "body": "add value 1",
                },
            },
        },
        args=[6],
        result=6,
        interpretation="Expect proved, even with new names. Change the last literal 5 in caps.fee to 4. Both modules still verify, but compare reports behavior_change. Reproduce the input with both entries.",
        limits="Keep identical positional interfaces including contracts. Only entry behavior is covered. Expanding changed tail groups is unsupported. The relation has a five-second budget, 2048 expansions and 65536 nodes.",
        aliases=["behavior preservation", "refactor", "equivalence"],
        related=["language.module", "module.compare", "module.impact", "error.behavior_change"],
    )
    yield dict(
        id="recipe.retire",
        summary="Save module as points.axm. Replace every call to loyalty with a verified adapter built from points. Keep the screen total and the receipt calculation unchanged, including the cap at 30 visits.",
        syntax=[
            "axc module retire points.axm loyalty --using points --as bridge -o upgraded.axm",
            "axc module impact points.axm upgraded.axm",
            "axc module compare points.axm upgraded.axm",
            "axc module run upgraded.axm 40",
        ],
        module={
            "format": 1,
            "entry": "screen.total",
            "bindings": {
                "loyalty.visits": "def visits count:u8 -> u8 effects pure post le result 90 body mul min count 30 3",
                "loyalty.bonus": "def bonus count:u8 -> u8 effects pure post le result 63 body div count 4",
                "points.limit": "def limit n:u8 -> u8 effects pure post le result 30 body min n 30",
                "points.triple": "def triple n:u8 -> u8 effects pure pre le n 30 post le result 90 body mul 3 n",
                "points.quarter": "def quarter n:u8 -> u8 effects pure post le result 63 body div n 4",
                "screen.total": {
                    "signature": "def total count:u8 -> u8 effects pure post le result 153",
                    "let": [
                        ["base", "loyalty.visits", "count"],
                        ["extra", "loyalty.bonus", "count"],
                    ],
                    "body": "add base extra",
                },
                "receipt.stamp": {
                    "signature": "def stamp count:u8 -> u8 effects pure",
                    "let": [["value", "loyalty.visits", "count"]],
                    "body": "value",
                },
            },
        },
        args=[40],
        result=100,
        interpretation="With status proved expect two adapters and three redirected calls. bridge.visits must limit the count before tripling it. Validate the output using the returned snapshot. Try removing points.triple from the original. The complete migration should now fail and publish nothing.",
        limits="Owner chooses disjoint prefixes. No tail cycles. Only calls inside the closed replacement library. Fresh output with -o. Up to 256 bindings and five component calls per tree. A twelve-second cooperative search may report unknown.",
        aliases=["migrate", "deprecate", "dependency", "remove library", "upgrade"],
        related=[
            "language.module",
            "module.retire",
            "module.compare",
            "recipe.equivalence",
            "recipe.defaults",
            "error.search_exhausted",
        ],
    )
    yield dict(
        id="recipe.defaults",
        summary="Save module as timer.axm. A library now needs a cutoff in milliseconds. Use --defaults to infer literal settings while preserving the previous timer on every legal input.",
        syntax=[
            "axc module retire timer.axm old --using new --as bridge --defaults",
            "axc module retire timer.axm old --using new --as bridge --defaults -o upgraded.axm",
            "axc module compare timer.axm upgraded.axm",
            "axc module run upgraded.axm 900000",
        ],
        module={
            "format": 1,
            "entry": "client.due",
            "bindings": {
                "old.overdue": "def overdue n:u32 -> bool effects pure body ge div n 60000 15",
                "new.due": "def due threshold:u32 n:u32 -> bool effects pure body ge n threshold",
                "client.due": {
                    "signature": "def due n:u32 -> bool effects pure",
                    "let": [["due", "old.overdue", "n"]],
                    "body": "due",
                },
            },
        },
        args=[900000],
        result=True,
        interpretation="Expect one call to new.due with 900000 and n. Check both snapshots. The upgraded program returns false at 899999 and true at 900000. Without this option the ordinary adapter search fails here.",
        limits="Keep all retirement grants. Use one direct call per adapter. Pass each original argument exactly once, in any matching position. Supply one or two typed literal settings. One or two old parameters only. If ordinary fitting exhausts examples or candidates, the same 12-second cooperative search may retry with all legal inputs quantified. With defaults/direct, equal initial results can trigger up to two advisory queries per numeric input. Inspect probe_queries, probe_unknown and restarted. An inconclusive query adds no example. The search may still report unknown. Only a complete rechecked proof permits a fresh output.",
        aliases=["infer", "threshold", "constant", "new argument", "signature change"],
        related=["recipe.retire", "module.retire", "module.compare", "error.search_exhausted"],
    )
    yield dict(
        id="recipe.compose",
        summary="Save draft_module as layout-gap.axm. Call axc module compose layout-gap.axm layout.border -o layout.axm. Review replacement. Run axc module verify layout.axm and axc module run layout.axm 4. Expect 40.",
        draft_module={
            "format": 1,
            "entry": "display.width",
            "bindings": {
                "layout.border": "def border columns:u8 -> u8 effects pure pre le columns 30 post eq int result mul 8 add int columns 1 body ?",
                "tiles.pad": "def pad n:u8 -> u8 effects pure pre lt n 255 post eq int result add int n 1 body add n 1",
                "tiles.pixels": "def pixels count:u8 -> u8 effects pure pre le count 31 post eq int result mul 8 int count body mul count 8",
                "display.width": {
                    "signature": "def width columns:u8 -> u8 effects pure pre le columns 30 post le result 248",
                    "let": [["measured", "layout.border", "columns"]],
                    "body": "measured",
                },
            },
        },
        target="layout.border",
        args=[4],
        result=40,
        limits="Only one missing pure scalar binding. No let or tail in the gap. A solution must have a unique result per admitted input. Use existing functions of at most three parameters. Search tries up to five calls in a tree. The entire module is checked again. Unknown means no certified replacement.",
        aliases=["components", "call tree", "assemble", "existing functions", "wiring"],
        related=[
            "module.compose",
            "language.module",
            "cli.solve",
            "error.ambiguous",
            "error.insufficient_contract",
        ],
    )
    yield dict(
        id="recipe.wiring",
        summary='Save module and example_data as rows.axm and rows.json. Limit the view to four rows. Run axc module suggest rows.axm view.limit rows.json. The example alone fits two choices. At input 5 choose result 4. Run axc module connect rows.axm view.limit "size.compact(n)" --examples rows.json -o new.axm. Check axc module run new.axm 8 gives 4.',
        module={
            "format": 1,
            "entry": "ui.rows",
            "bindings": {
                "ui.rows": {
                    "signature": "def rows count:u8 -> u8 effects pure",
                    "let": [["visible", "view.limit", "count"]],
                    "body": "visible",
                },
                "view.limit": {
                    "signature": "def limit n:u8 -> u8 effects pure post le result 20",
                    "let": [["old", "size.full", "n"]],
                    "body": "old",
                },
                "size.full": "def full n:u8 -> u8 effects pure post eq result min n 20 body min n 20",
                "size.compact": "def compact n:u8 -> u8 effects pure post eq result min n 4 body min n 4",
            },
        },
        example_data={"examples": [[[3], 3]]},
        target="view.limit",
        hint="return compact(n",
        advice='Try axc module suggest rows.axm view.limit rows.json --hint "return compact(n". Find size.compact(n) by matching advice.preferred to options[].choice. Check all advice.best ties. A null preference means no overlap. Hints up to 4096 characters only compare names and apparent calls. They cannot run or write. Recheck even a unique match.',
        expression="size.compact(n)",
        args=[8],
        result=8,
        edited_result=4,
        syntax="JSON examples is a list of one to eight [arguments, result] pairs. Arguments are a list in target order. For EXPR use a parameter or an existing function called on expressions. Up to 32 call occurrences. No literals or operators.",
        limits="Suggestions can miss the intended code. At each tree node provide the result required for args. Follow the matching branch to then. A leaf names a choice. Stop if none fit. Confirm with new tests. Proof covers the declared contracts only. An explicit edit need not be on the list.",
        aliases=[
            "module",
            "examples",
            "wire",
            "disambiguate",
            "nested calls",
            "components",
            "hint",
            "draft",
        ],
        related=[
            "module.suggest",
            "module.connect",
            "recipe.compose",
            "module.verify",
            "error.example_conflict",
        ],
    )
    yield dict(
        id="recipe.formula",
        summary="Save the module from recipe.retire as points.axm. Award the bonus only from 10 visits. The total routine already binds base and extra. Replace only its return expression.",
        syntax=[
            'axc module edit points.axm screen.total "base + extra if count >= 10 else base" -o reward.axm',
            "axc module run reward.axm 8",
            "axc module run reward.axm 10",
        ],
        expected=[24, 32],
        protocol={"op": "formula", "base": 0, "text": "base + extra if count >= 10 else base"},
        interpretation="Check status proved. At 8 visits the old total was 26. At 10 both versions give 32. The program still calls both routines on every input. An edit requiring a different call must use a separate operation.",
        limits="Checked machine arithmetic. Every caller still needs to verify. No new names or calls. Unchanged means the expression has the same typed tree. An older revision number fails.",
        aliases=["infix", "edit body", "call result", "local variable", "return expression"],
        related=[
            "module.edit",
            "module.revise",
            "recipe.retire",
            "language.familiar",
            "error.overflow",
        ],
    )
    yield dict(
        id="recipe.revise",
        summary="Save the module from language.module as fee.axm. Start axc module revise fee.axm fee -o changed.axm. Send one JSON object per line. Only proved edits advance the revision. Any error leaves the current body available.",
        commands=[
            {"op": "head"},
            {"op": "edit", "base": 0, "body": "min n 4"},
            {"op": "event", "revision": 0},
            {"op": "restore", "base": 1, "revision": 0},
            {"op": "edit", "base": 2, "body": "min n 3"},
            {"op": "save", "base": 3},
        ],
        expected=["ready", "proved", "recorded", "proved", "proved", "saved"],
        limits="Initial verification covers the entire module. Up to 512 changes. A stale base fails. Save verifies again, writes only a new file and requires hard links. EOF drops the in-memory history.",
        related=[
            "language.module",
            "module.revise",
            "module.edit",
            "recipe.formula",
            "error.conflict",
        ],
    )
    yield dict(
        id="language.tail",
        summary="Bounded mutual recursion. A tail array [guard, target, arg ...] replaces the body when the boolean guard holds. The first parameter must be u8 and strictly decrease. All members of the cycle have the same ordered types and result. The body handles the base case.",
        module={
            "format": 1,
            "entry": "sum",
            "bindings": {
                "sum": {
                    "signature": "def sum n:u8 acc:u32 -> u32 effects pure pre le acc sub 255 to_u32 n post eq int result add int n int acc",
                    "tail": ["gt n 0", "sum", "sub n 1", "add acc 1"],
                    "body": "acc",
                }
            },
        },
        args=[7, 8],
        result=15,
        related=["language.module", "error.decrease"],
    )
    for ty in TYPES:
        yield dict(
            id="type." + ty,
            summary="Boolean" if ty == "bool" else "Checked machine integer",
            types=[ty],
            values=["false", "true"] if ty == "bool" else BOUNDS[ty],
            related=["language.definition"],
        )
    for op in ARITY:
        yield operator(op)
    for name, (args, summary) in CLI.items():
        yield dict(
            id="cli." + name,
            summary=summary,
            syntax=f"axc {name} {args}".strip(),
            aliases=[name],
            related=["cli.docs"] if name != "docs" else ["language.definition"],
        )
    yield dict(
        id="language.batch",
        summary="Bounded binary sequence. Copy the batch field to a UTF-8 TOML .axb file. Run axc batch verify FILE then axc batch sample FILE. Build with axc batch build FILE -o APP and launch APP --stdio.",
        syntax="Require batch = 1, name, input and output in u8 u16le u16be u32le u32be, limit from 1 to 1048576, effects, ensures on each final x and 1 to 64 sample integers within limit. Use up to 32 ordered [[stage]] blocks with unique names. Select one operation per block. Use checked infix or @prefix. x and acc are u32.",
        batch='batch = 1\nname = "units"\ninput = "u16be"\noutput = "u8"\nlimit = 10\neffects = ["read.stdin","write.stdout","alloc.temp"]\nensures = "x <= 250"\nsample = [100, 4, 5000]\n[[stage]]\nname = "valid"\nwhere = "x <= 2500"\n[[stage]]\nname = "scale"\nmap = "x // 10"\n',
        result="0a00",
        errors="Reject over-limit or truncated input before external output. Empty input is legal. The sample must yield a nonempty output. Allocation and I/O can fail. The proof covers scalar safety and per-element guarantees. Test ordering and completeness separately.",
        related=[
            "batch.verify",
            "batch.build",
            "batch.edit",
            "language.batchabi",
            "error.batch_format",
        ]
        + ["sequence." + op for op in SEQUENCE],
    )
    yield dict(
        id="language.batchabi",
        summary="Use private binary input and output until success. Only --stdio grants streams. Each item occupies 1, 2 or 4 bytes in the selected byte order. No header or padding. Verify the input bound before allocation.",
        limits="Output capacity is the input count times output width, or one output item for reduce. Permutations require two extra u32 spans. Optimized final grouping adds one counter per key. Earlier or guarded groups use a directory plus up to four vector words per key, twice the incoming count and one old vector during growth.",
        errors="Native status 0 succeeds. 2 means invalid length, 18 insufficient buffers, 20 allocation failed, 21 I/O failed, 64 missing --stdio. Any other status needs investigation. A physical output error can leave a written prefix.",
        related=["language.batch", "batch.check", "batch.run", "batch.inspect"],
    )
    for name, (syntax, summary, result) in SEQUENCE.items():
        yield dict(
            id="sequence." + name,
            summary=summary,
            syntax=syntax,
            types=["u32"],
            effects=["alloc.temp"] if name in ("sort", "group") else [],
            cost="Linear in elements plus group count. See language.batchabi."
            if name in ("sort", "group")
            else "One bounded pass with constant extra state per stage.",
            verification="Requires fresh stage proofs and a nonempty sample. Arithmetic faults block publication. Test the full output independently.",
            batch='batch = 1\nname = "example"\ninput = "u8"\noutput = "u8"\nlimit = 20\neffects = ["read.stdin","write.stdout","alloc.temp"]\nensures = "True"\nsample = [3,3,1,2]\n[[stage]]\nname = "operation"\n'
            + syntax
            + "\n",
            result=result,
            related=["language.batch", "batch.sample", "batch.edit", "error.overflow"],
        )
    yield dict(
        id="language.flow",
        summary="Bounded stateful stream. Save the flow string as UTF-8 TOML in a .axf file. Verify with axc flow verify FILE. Try axc flow sample FILE. Build with axc flow build FILE -o APP and launch APP --stdio.",
        syntax='Set flow to 1, name, positive schema, effects, input and output. Use ordered [[table]] and [[rule]] arrays. Include at least one rule, ending with when = "True". All formulas are checked infix or @ followed by checked prefix. Types are bool, u8 and u32. Use True or False in infix.',
        flow=(
            'flow = 1\nname = "recent"\nschema = 1\neffects = ["read.stdin", "write.stdout"]\n'
            'input = "key:u32 value:u32"\noutput = "peak:u32"\nsample = [1, 8]\n'
            'ensures = "new_high >= high and out_peak == new_high"\n'
            '[[table]]\nname = "history"\nrows = 32\nkey = "key"\nfields = "high:u32"\n'
            '[[rule]]\nname = "keep"\nwhen = "True"\nset.high = "max(high, value)"\nemit = ["new_high"]\n'
        ),
        result="8\n",
        aliases=["stream", "flows", "table", "stateful"],
        related=[
            "language.rows",
            "language.compatibility",
            "recipe.policy",
            "language.frames",
            "flow.edit",
            "flow.build",
            "flow.run",
            "flow.verify",
        ],
    )
    yield dict(
        id="language.rows",
        summary="Each table owns zero-initialized fixed rows. Give a name, rows, key expression over inputs, fields and optional invariant over those fields. Require the invariant at zero and after every update. All table fields and input names must be distinct.",
        syntax='Top-level requires checks event inputs before access. Define ordered locals with let = ["fee:u32 = min(cost, 6)"]. Ordered rule entries contain a name, when guard, optional set.FIELD assignments, and an emit array in output order. First match wins. Guards, locals and assignments read old values. Emissions may read new_FIELD. Top-level ensures may also read out_FIELD.',
        limits="1..16 inputs, 1..8 outputs. Up to 8 tables, 65536 rows per table, 16 fields per table, 32 fields total, 4 MiB fixed state. Up to 32 locals and 32 rules. One key per table per frame. No escaping references, allocation or foreign calls in a native step. Reads and writes require the driver.",
        safety="Bounds and contracts are checked before the first store. A refutation on an abstract row need not be reachable from an actual prefix. A proof does not check the business request. A failed output write can occur after state advances.",
        related=["language.flow", "language.frames", "flow.verify", "error.invariant"],
    )
    yield dict(
        id="language.frames",
        summary="One UTF-8 record per LF. Use decimal schema, then decimal input fields, all separated by tabs. Encode bool as 0 or 1. No signs, leading zeroes, carriage returns or missing final LF. Optional text is a final tab-separated string. Output fields follow output order with no schema.",
        syntax="Set text to a byte bound from 1 to 4096 to enable nbytes, nchars (Unicode scalar count) and hash32 (FNV-1a on bytes, not a unique identifier). Text excludes NUL, TAB, CR and LF. A record is at most 4096 bytes without LF. sample is a TOML list of typed inputs plus the optional string, with no schema. Default values are zero, false and empty.",
        errors="!frame for malformed or truncated input, !schema for a different version, !type for numeric range, !text for invalid text, !requires for a rejected event and !bounds for a key outside its table. Each leaves rows unchanged. Treat !invariant, !ensures and !internal as compiler or runtime failures. Stop using that executable.",
        related=["language.flow", "flow.run", "flow.sample"],
    )
    yield dict(
        id="language.journal",
        summary="Persist a stream through an owner-selected append-only journal. Declare both read.journal and append.journal in effects. The owner initializes a new file, opens one locked writer and keeps trusted tip digests separately. The guest sees frames only.",
        syntax=[
            "axc flow journal FILE init LOG",
            "axc flow run FILE --stdio --journal LOG --native",
            "axc flow journal FILE audit LOG",
            "axc flow journal FILE recover LOG -o NEW_LOG --expect TIP",
        ],
        limits="Up to 65536 completed records and 64 MiB total. Linear replay on open. The header pins the whole program identity. The optional expected tip must match the complete prefix exactly. A digest chain alone cannot authenticate its author or detect removal of a complete suffix.",
        failure="A reply may be lost after the sync. Use application-level request IDs for retries. Reopen after every error. Restore a separately checked copy only for an incomplete final record. Fully corrupt entries, incompatible programs and mismatched responses are refused.",
        related=[
            "flow.journal",
            "flow.run",
            "language.flow",
            "error.journal_partial",
            "error.journal_corrupt",
        ],
    )
    yield dict(
        id="language.compatibility",
        summary="Check legacy histories from zero against a changed flow. Keep table layout, effects and text limit. Retain every input and output field by name and type. Reordering is allowed. Give each new input one explicit literal default. New outputs are ignored by legacy readers.",
        syntax=[
            "axc flow compare old.axf next.axf --default paused=false",
            'axc flow compare old.axf changed.axf --except "op == 3"',
            "axc flow migrate old.axf next.axf old.log -o next.log --default paused=false --expect TIP",
        ],
        scope="Prove both flows, then compare all equal rows satisfying both sets of invariants. Each old event outside the exception must give matching admission, keys, row values and old output fields. From zero, this inductively covers histories made only of these events. A refutation can involve unreachable rows or abstract text metadata.",
        limits="Keep both sides of any exception inhabited. Only explicit inputs may appear in its formula. For migration stop writers first, keep the old log and use no exception. Audit the new tip before switching clients. Clauses in requires, invariant and ensures may be lists of 1 to 16 checked formulas conjoined in order.",
        related=[
            "language.flow",
            "language.journal",
            "flow.compare",
            "flow.migrate",
            "error.flow_schema",
        ],
    )
    yield dict(
        id="recipe.policy",
        summary="Use reported traces to change one existing nonfinal condition. Write a UTF-8 JSON object with request and histories. Each history starts at zero and lists pairs of input and expected output arrays. Omit the schema number. Use JSON booleans. Append text after numeric inputs if declared.",
        syntax=[
            "axc flow locate FILE EXAMPLES",
            "axc flow suggest FILE EXAMPLES -o NEW_MENU",
            "axc flow suggest FILE EXAMPLES --relative -o OTHER_MENU",
            "axc flow pick FILE EXAMPLES NEW_MENU 1 -o CHANGED",
            'axc flow compare FILE CHANGED --except "account == 2"',
        ],
        flow='flow = 1\nname = "cart"\nschema = 1\neffects = ["read.stdin", "write.stdout"]\ninput = "key:u32 account:u8 price:u8"\noutput = "code:u8 value:u8"\nrequires = "account <= 3 and price <= 2"\n[[table]]\nname = "carts"\nrows = 2\nkey = "key"\nfields = "stored:u8"\n[[rule]]\nname = "read"\nwhen = "account == 0"\nemit = ["1", "stored"]\n[[rule]]\nname = "save"\nwhen = "account == 1"\nset.stored = "price"\nemit = ["0", "0"]\n[[rule]]\nname = "ignore"\nwhen = "True"\nemit = ["0", "0"]\n',
        result="1\t0\n",
        example_data={
            "request": "Also save for account 2",
            "histories": [[[[0, 2, 1], [0, 0]], [[0, 0, 0], [1, 1]]]],
        },
        interpretation="Save flow and example_data as separate files. In this example choice 1 preserves account 1 and excludes 3. Read choices and contrasts before picking. Each contrast replaces a field at a one-based step in a supplied history, stops there and compares a projection of replies and new rows. These are predictions. The model or owner must decide which behavior to require.",
        limits="1 to 16 histories, 64 admitted events total. Search is incomplete. Use one strategy per menu. Relative search can combine four conditions and misinterpret an absolute cutoff as a gap. Zero choices may mean the examples already pass or a different kind of change is necessary. A screened option has no publication proof. Use a fresh name and the exact same inputs and compiler to save a choice.",
        aliases=["suggestions", "guard repair", "policy changes"],
        related=[
            "flow.locate",
            "flow.suggest",
            "flow.pick",
            "flow.edit",
            "flow.compare",
            "language.rows",
            "error.flow_menu",
        ],
    )
    for name, (args, summary) in BATCH.items():
        yield dict(
            id="batch." + name,
            summary=summary,
            syntax=f"axc batch {name} {args}",
            related=["cli.batch", "language.batch", "language.batchabi"],
        )
    for name, (args, summary) in FLOW.items():
        yield dict(
            id="flow." + name,
            summary=summary,
            syntax=f"axc flow {name} {args}",
            related=["cli.flow", "language.flow", "language.rows", "language.frames"]
            + (["language.journal"] if name in ("journal", "run", "migrate") else [])
            + (["language.compatibility"] if name in ("compare", "migrate") else [])
            + (["recipe.policy"] if name in ("locate", "suggest", "pick") else []),
        )
    for name, (args, summary) in MODULE.items():
        yield dict(
            id="module." + name,
            summary=summary,
            syntax=f"axc module {name} {args}",
            related=["language.module", "cli.module"]
            + (["recipe." + name] if name in ("revise", "compose") else [])
            + (["recipe.wiring"] if name in ("suggest", "connect") else []),
        )
    for name, (args, summary) in STORE.items():
        yield dict(
            id="store." + name,
            summary=summary,
            syntax=f"axc store {name} DB {args}".strip(),
            authority="owner",
            related=["cli.store"],
        )
    for op, (required, optional) in OPERATIONS.items():
        summary, args = SESSION[op]
        yield dict(
            id="session." + op,
            summary=summary,
            required=required,
            optional=optional,
            request={"op": op, **args},
            related=["cli.protocol", "recipe.change"],
        )
    for mode in MODES:
        summary, fields = EDIT[mode]
        related = ["session.patch"]
        if mode == "delta":
            related.append("recipe.prior")
        if mode in ("infix", "math", "function", "delta"):
            related.append("language.familiar")
        yield dict(
            id="edit." + mode,
            summary=summary,
            request={"op": "patch", "ref": "REF", "mode": mode, **fields},
            related=related,
        )
    for code, (cause, repair, topic) in RECOVERY.items():
        pair = example(code)
        yield dict(
            id="error." + code,
            summary=cause,
            action=repair,
            related=[topic],
            **(
                {"example": pair, "check": "axc run FILE ARG... then axc verify FILE"}
                if pair
                else {}
            ),
        )
