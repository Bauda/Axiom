"""Curated causes, recovery actions and executable negative/positive example pairs."""

# A third field names the first useful record to read in full.
RECOVERY = {
    "example_conflict": (
        "Invalid examples or a different observed result",
        "Use one to eight distinct legal argument lists with permitted results. Check the target signature. On a replay mismatch, keep the intended result and revise the expression.",
        "recipe.wiring",
    ),
    "journal_identity": (
        "Unknown log header or wrong flow",
        "Use the original flow and an intact journal with the same semantic identity. Check the owner-selected file.",
        "language.journal",
    ),
    "journal_partial": (
        "Interrupted final record",
        "Keep the original. Recover into a new path and check the returned tip against a separately retained record. Reconcile any unacknowledged operation.",
        "language.journal",
    ),
    "journal_corrupt": (
        "Invalid journal record or checksum",
        "Keep the source for inspection and restore a trusted copy. Do not ignore a complete corrupt record.",
        "language.journal",
    ),
    "journal_replay": (
        "Replaying a record returned a different answer",
        "Stop the writer, keep the exact history and audit against the original verified build. Investigate a possible runtime mismatch.",
        "language.journal",
    ),
    "journal_lock": (
        "Another writer is active or locking failed",
        "Close the active owner and use one writer on a local volume with file locking.",
        "language.journal",
    ),
    "journal_full": (
        "Journal record or byte ceiling reached",
        "Keep the current log. Audit before exporting to a separate store. No implicit eviction or automatic rollover.",
        "language.journal",
    ),
    "flow_menu": (
        "A selection is stale, malformed or fails its examples",
        "Run flow suggest again on the current source and unchanged examples with a fresh menu path. Pick a listed number only. A preview cannot authorize an edit.",
        "recipe.policy",
    ),
    "flow_schema": (
        "Unsupported schema projection, layout or defaults",
        "Preserve effects, tables, old field names and types, text bound and frame capacity. Provide --default NAME=VALUE once per new input. Migration requires a higher schema number.",
        "language.compatibility",
    ),
    "batch_format": (
        "Malformed bounded sequence document",
        "Use batch = 1 with all required fields. Each named stage has exactly one operation. For scan and reduce include initial and invariant.",
        "language.batch",
    ),
    "batch_group": (
        "A grouping key can fall outside the bucket range",
        "Prove 0 <= key < groups on each item. Check the key formula or use an earlier where stage to narrow the admitted range.",
        "sequence.group",
    ),
    "flow_format": (
        "Malformed bounded flow document",
        "Use UTF-8 TOML flow = 1. Check exact field names, types, output arity, table sizes and a final True rule.",
        "language.flow",
    ),
    "flow_sample": (
        "The sample fails to enter the state machine",
        "Set sample to one concrete list in input order. Include a final string when text is enabled. Check requires and key ranges.",
        "language.flow",
    ),
    "invariant": (
        "The zero row or a simultaneous update violates a table invariant",
        "Check the initial row, the old row witness and all writes together. Preserve the existing invariant on every admitted path.",
        "language.rows",
    ),
    "guide_action": (
        "Unavailable or malformed guided command",
        "Send one listed action. Write needs a complete function body and docs needs a topic ID. Use the latest ref. To request examples, set preview on the verify request and keep text equal to verify.",
        "session.guide",
    ),
    "module_shape": (
        "Malformed closed module",
        "Use a format 1 object with one entry and bindings. Check names, exact keys and ordered calls.",
        "language.module",
    ),
    "insufficient_contract": (
        "A symbolic result allowed by a callee contract differs from concrete execution",
        "Inspect abstract_results. Prove a stronger interface with owner approval or make the caller safe for the entire specified range.",
        "module.verify",
    ),
    "cycle": (
        "An ordinary call cycle or an unclosed tail chain",
        "Use an acyclic call graph or form a closed group of tail calls with proven descent.",
        "language.tail",
    ),
    "tail_signature": (
        "Tail group types differ or the rank is unavailable",
        "Use identical ordered types and return type. Put a decreasing u8 argument first.",
        "language.tail",
    ),
    "decrease": (
        "Tail step does not strictly lower the first argument",
        "Guard the zero case and pass a strictly smaller u8 on every recursive step.",
        "language.tail",
    ),
    "documentation": (
        "Reference index inconsistent",
        "Reinstall a matching distribution and run the documentation check.",
        "cli.docs",
    ),
    "doc_version": (
        "Unsupported reference version",
        "Use the installed version or request changes since a known version.",
        "cli.version",
    ),
    "topic": (
        "No installed topic with this ID",
        "Search by intent or inspect the current index before choosing a supported operation.",
        "cli.docs",
    ),
    "active_session": (
        "Already editing",
        "Keep current refs or abort before beginning again.",
        "session.begin",
    ),
    "ambiguous": (
        "Several legal answers",
        "Review the witness and alternatives. Supply an explicit body or ask the owner to resolve the requirement.",
        "cli.solve",
    ),
    "arity": ("Wrong argument count", "Supply every input in declared order.", "cli.run"),
    "backend_missing": (
        "Missing LLVM binding",
        "Install the native extra for this build.",
        "cli.build",
    ),
    "bad_name": (
        "Reserved or malformed name",
        "Use a fresh ASCII identifier. For a qualified binding check every segment.",
        "language.definition",
    ),
    "bad_type": ("Unknown type", "Choose a listed executable type.", "language.definition"),
    "behavior_change": (
        "Output changed inside the protected domain",
        "Replay the witness. Restrict the change to the authorized cases.",
        "cli.compare",
    ),
    "comparison": (
        "Independent executions disagree",
        "Stop publication and retain the failing input for investigation.",
        "cli.demo",
    ),
    "conflict": (
        "Expected snapshot or event differs",
        "Refresh, inspect the current change and reapply only after review. Never override an unexpected audit tip.",
        "session.commit",
    ),
    "context_overflow": (
        "Reply exceeds budget",
        "Use required_bytes or request a smaller page. Nothing has been silently omitted.",
        "cli.docs",
    ),
    "contract_unproved": (
        "New body fails the original contract or proof is incomplete",
        "Read detail, repair the body and verify again.",
        "contracts.post",
    ),
    "corrupt_store": (
        "Workspace contents failed validation",
        "Stop writes, preserve evidence and audit a trusted backup with an external event digest.",
        "store.audit",
    ),
    "prior_call": (
        "Invalid call to the original version",
        "In a delta, return prior() or prior(field=value) with distinct original parameter names. Use a direct return or conditional return. Avoid shadowing prior.",
        "edit.delta",
    ),
    "domain_change": (
        "Incompatible preservation domains",
        "Use a verified base with matching parameter types, return type and precondition.",
        "cli.solve",
    ),
    "duplicate": (
        "Repeated identifier or binding",
        "Use distinct parameter names and create each binding only once.",
        "language.definition",
    ),
    "edit_mode": ("Unknown patch mode", "Use a mode returned by hello.", "session.patch"),
    "effect": (
        "Undeclared effect or unavailable effect form",
        "Keep a pure signature and use only pure expressions.",
        "effects.pure",
    ),
    "extra_input": (
        "Trailing tokens",
        "Submit one complete definition or expression with no commentary.",
        "language.definition",
    ),
    "foreign_snapshot": (
        "Snapshot belongs to another workspace",
        "Read a fresh head from the destination workspace before editing.",
        "store.head",
    ),
    "grammar_types": (
        "Signature outside the grammar subset",
        "Use the general checked edit interface.",
        "cli.grammar",
    ),
    "hole": (
        "Unfilled expression",
        "Fill every path with the expected type, then verify.",
        "session.holes",
    ),
    "hole_in_contract": (
        "A specification contains a hole",
        "Obtain the complete owner-approved condition. Holes are body-only.",
        "contracts.post",
    ),
    "impossible_at": (
        "No legal output at the witness",
        "Escalate conflicting requirements to the owner. Do not silently narrow the input domain.",
        "cli.solve",
    ),
    "incompatible": (
        "Reuse signatures differ",
        "Match ordered parameter types and result before reusing a body.",
        "edit.reuse",
    ),
    "inconsistent": (
        "Internal consistency check failed",
        "Stop publication and keep the input and tool version for investigation.",
        "cli.verify",
    ),
    "input": (
        "Invalid boolean, decimal or range",
        "Use true or false for booleans. Check signedness and integer bounds.",
        "cli.run",
    ),
    "intent_unproved": (
        "Translation could not establish the requested calculation",
        "Inspect detail. Simplify the formula or use an explicit checked expression and verify.",
        "edit.math",
    ),
    "interface_change": (
        "Contracts or signature changed",
        "Use the original interface for body edits. A new interface needs explicit owner action.",
        "language.identity",
    ),
    "invalid_definition": (
        "Definition failed validation",
        "Round trip through fmt, then recheck its interface before staging.",
        "cli.fmt",
    ),
    "io": ("File access or encoding error", "Check authorized paths and UTF-8 input.", "cli.check"),
    "limit": (
        "Resource limit exceeded",
        "Check resource, reduce expression expansion or page size and retry.",
        "language.limits",
    ),
    "link_error": (
        "System linker failed",
        "Inspect tool diagnostics in an isolated build directory.",
        "cli.build",
    ),
    "linker_missing": (
        "System linker unavailable",
        "Provide cc or the x64 MSVC tools and Windows SDK.",
        "cli.build",
    ),
    "literal_range": (
        "Literal outside contextual type",
        "Use a fitting literal. Check the units and intended bounds.",
        "language.definition",
    ),
    "missing_return": (
        "Function path has no result",
        "Return a value of the declared type on every path.",
        "edit.function",
    ),
    "native_unsupported": (
        "Unsupported target or executable construct",
        "Inspect target and op. If logical width is too large, use the interpreter or prove an equivalent smaller precondition. Do not silently drop a check.",
        "cli.build",
    ),
    "no_change": (
        "Nothing to commit",
        "Abort or stage a real change before committing.",
        "session.commit",
    ),
    "no_session": (
        "No active transaction",
        "Begin a transaction before using workspace operations.",
        "session.begin",
    ),
    "node": (
        "Unknown subtree path",
        "Inspect the current source. Count child positions from zero below body.",
        "session.choices",
    ),
    "object_format": (
        "Unexpected emitted object format",
        "Check the supported architecture and toolchain.",
        "cli.build",
    ),
    "operation": (
        "Unknown protocol operation",
        "Read the operation list in hello.",
        "session.hello",
    ),
    "output_exists": (
        "Build output already present",
        "Use a fresh destination and keep the published artifact.",
        "cli.build",
    ),
    "overflow": (
        "Intermediate or conversion out of range",
        "Guard the failing path or reorder arithmetic without changing the specified result. Reprove.",
        "arithmetic.add",
    ),
    "permission": (
        "Binding is read-only",
        "Limit changes to a granted editable binding. Only the owner can change grants.",
        "cli.session",
    ),
    "postcondition": (
        "Result violates the contract",
        "Replay the witness and correct the implementation.",
        "contracts.post",
    ),
    "precondition": (
        "Input violates the contract",
        "Validate the argument before the call.",
        "contracts.pre",
    ),
    "projection_roundtrip": (
        "Expression cannot be printed and parsed identically",
        "Keep a small reproducer. Do not publish this translation.",
        "cli.fmt",
    ),
    "proof_only": (
        "Logical integer in executable code",
        "Remove int from the body and check the arithmetic at machine width.",
        "conversion.int",
    ),
    "replay_mismatch": (
        "Symbolic evidence could not be replayed",
        "Stop publication. Keep the witness, version and source.",
        "cli.verify",
    ),
    "request": (
        "Malformed request or wrong field type",
        "Check required fields and exact JSON types. Remove duplicate and extra fields.",
        "cli.protocol",
    ),
    "revision": (
        "Invalid or missing revision",
        "Use a nonnegative revision returned by head or history.",
        "store.history",
    ),
    "roundtrip": (
        "Synthesized body changed on decoding",
        "Stop publication and retain the contract for investigation.",
        "cli.solve",
    ),
    "search_exhausted": (
        "Search found no supported implementation",
        "Supply an explicit body and verify it.",
        "cli.solve",
    ),
    "shift_range": (
        "Shift count reaches the word width",
        "Check the count first and handle excluded counts explicitly.",
        "bits.shl",
    ),
    "signature": (
        "Function signature mismatch",
        "Use exactly the base name and ordered parameters. Append previous for a full delta definition.",
        "edit.function",
    ),
    "solver_error": (
        "Solver failed",
        "Check the pinned verify extra and preserve the source if reproducible.",
        "cli.verify",
    ),
    "solver_missing": (
        "Solver unavailable",
        "Install the verify extra for the current compiler.",
        "cli.verify",
    ),
    "solver_unknown": (
        "Solver could not decide",
        "Simplify the calculation and retry. The proof is still open.",
        "cli.verify",
    ),
    "stale_ref": (
        "Expired or foreign reference",
        "Use the latest ref returned by a successful patch, begin or search.",
        "session.search",
    ),
    "storage": (
        "Workspace database failed",
        "Check authorized storage, free space and contention. Review the head before retrying.",
        "store.head",
    ),
    "store_policy": (
        "Verifier identity changed",
        "Have the owner audit and revalidate the workspace before writing.",
        "store.revalidate",
    ),
    "store_version": (
        "Unsupported store format",
        "Open a backup with a matching compiler. Never edit database tables directly.",
        "store.audit",
    ),
    "syntax": (
        "Unexpected token or unsupported spelling",
        "Use the exact form and expected token for the selected mode.",
        "language.definition",
    ),
    "timeout": (
        "Time budget expired",
        "Simplify the obligation or retry verify with a bounded larger timeout.",
        "cli.verify",
    ),
    "tool_failure": (
        "External tool failed",
        "Check tool availability and run the relevant demo in a clean environment.",
        "cli.demo",
    ),
    "transaction_required": (
        "Write attempted outside a transaction",
        "Use a supported owner command or a granted session.",
        "cli.store",
    ),
    "truncated": (
        "Missing token or operand",
        "Complete every operator with its fixed number of arguments.",
        "language.definition",
    ),
    "type": (
        "Expression has the wrong type",
        "Check expected and actual. Use an explicit checked conversion only when appropriate.",
        "language.definition",
    ),
    "unbound": (
        "Unknown name or malformed literal",
        "Inspect case-sensitive names in context and the operator index.",
        "session.context",
    ),
    "unknown_binding": (
        "Binding absent in this snapshot",
        "Check the selected revision and granted names.",
        "store.show",
    ),
    "unnecessary_change": (
        "Preservation check failed",
        "Keep the original output whenever it still satisfies the new rule.",
        "cli.solve",
    ),
    "unsupported": (
        "Construct unavailable in this mode",
        "Use the supported subset or submit a typed prefix expression.",
        "edit.prefix",
    ),
    "unverified": (
        "Publication requires a proof",
        "Fix the nested detail and verify all affected definitions.",
        "cli.verify",
    ),
    "unverified_operand": (
        "Operand failed verification",
        "Run verify on the indicated side before comparing.",
        "cli.compare",
    ),
    "usage": (
        "Invalid command arguments",
        "Read the matching cli record. Put --json last.",
        "cli.docs",
    ),
    "vacuous": (
        "Empty verification domain",
        "Inspect pre and the exception. Obtain owner review for any change of scope.",
        "contracts.pre",
    ),
    "zero_divisor": (
        "Denominator can be zero",
        "Test the denominator first and handle zero according to the requirement.",
        "arithmetic.div",
    ),
}


# Each pair is an independent teaching fixture, separate from evaluation tasks.
# Values are the invalid source, bad arguments, repaired source, good arguments, result.
def example(code):
    base = "def f x:u8 -> u8 effects pure "
    examples = {
        "overflow": ("body add x 1", [255], "body if lt x 255 add x 1 x", [255], 255),
        "zero_divisor": ("body div 9 x", [0], "body if eq x 0 0 div 9 x", [0], 0),
        "shift_range": ("body shr 1 x", [8], "body if lt x 8 shr 1 x 0", [8], 0),
        "postcondition": ("post le result 8 body x", [9], "post le result 8 body min x 8", [9], 8),
        "precondition": ("pre gt x 0 body x", [0], "pre gt x 0 body x", [1], 1),
        "arity": ("body x", [], "body x", [2], 2),
        "input": ("body x", [256], "body x", [255], 255),
    }
    fragments = {
        "hole": "body ?",
        "hole_in_contract": "post ? body x",
        "literal_range": "body 256",
        "truncated": "body min x",
        "extra_input": "body x x",
        "proof_only": "body int x",
        "type": "body false",
        "unbound": "body y",
        "syntax": "return x",
    }
    for key, fragment in fragments.items():
        examples[key] = (fragment, [2], "body x", [2], 2)
    if code in examples:
        bad, args, fix, corrected, result = examples[code]
        return dict(
            invalid=base + bad, args=args, repair=base + fix, retry=corrected, result=result
        )
    return None
