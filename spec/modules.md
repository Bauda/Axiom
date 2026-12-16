# Closed modules 1

A module is a UTF-8 JSON object with exactly three fields. Use integer `format` 1, an `entry` binding and an object of `bindings`. Every name is a [qualified binding](workspaces.md). The last segment must be the name of its definition. Duplicate keys, free references and holes fail. The document is self-contained. No source path, mutable library or ambient effect is resolved during execution.

A binding is a complete [scalar definition](scalars.md) string or an object with a `signature` string ending just before the body keyword, an optional `let` array, an optional `tail` array and a required `body` prefix expression string. Contracts can use only the external signature. For the common case of a call pipeline see [parcel](../examples/parcel.axm).

## Calls

Each element of `let` has the form `["fresh_name","qualified.target","expr1","expr2"]` with as many expression strings as the target takes parameters. Evaluate steps in order, even unused ones. Evaluate arguments from left to right with the target parameter types. Only parameters and prior step results are visible. Local names are immutable. No shadowing. Check the callee precondition and append its returned value. The final body has the declared result type.

## Tail calls

An optional `tail` entry has the form `["guard","target","arg1",...]`. After all ordinary steps, evaluate the boolean guard. If true, evaluate the arguments in order and transfer to the named member. Otherwise evaluate the current body. A returned value must meet the postconditions of every active call. See [mutual parity](../examples/parity.axm).

Every tail edge must be part of a closed cycle. Each cycle has one successor per member, identical ordered parameter types, identical result type and a first parameter of type u8. Its value must strictly decrease on each transfer. Verification checks the recursive precondition and the decrease before assuming the target postcondition. Induction on this finite rank justifies the mutual use of contracts. Publication requires all members to verify. Recursion through ordinary calls is rejected.

The source interpreter checks every deferred postcondition on return. Native execution keeps the input checks, call preconditions, arithmetic guards and explicit decrease check. It uses direct control-flow edges inside one shared stack frame per group. Postconditions are proof-only in the object. No native heap allocation is needed in the module evaluation function. Native input, output and platform assumptions are as in [the scalar backend](native.md).

## Proof scope

The entry domain must be nonempty for every definition. The checker verifies each actual argument and the target's precondition. It models the result as a fresh value constrained by the return type and the target's written postcondition, including all of its safety checks. It assumes no hidden implementation detail or additional correlation between calls. This can rule out a modular proof of a correct implementation.

A failed condition is replayed with the root input on the exact linked interpreter. An abstract counterexample with no corresponding execution failure yields `unknown` and `insufficient_contract`. It includes the hypothetical call results. This diagnostic can justify strengthening a guarantee with appropriate authority or changing a caller to handle all permitted results. A concrete `refuted` result includes the observed failure. All unresolved obligations block native builds.

The per-routine default solver budget is 3,000 ms. The input limit is 16 MiB, 16,384 bindings and 32 ordered calls per binding. Every expression has the scalar limits. At most 16 members form a tail group. Ordinary calls form a DAG of height at most 32 after collapsing groups. The static worst-case visit count for any root must be at most one million. Acyclic costs are one plus the sum of called costs. A tail group costs 256 times the maximum such cost among its members. These are conservative admission bounds.

## Identity and reuse

Domain-separated hashes use the scalar encoding convention. A routine identity includes its own interface, positional argument expressions, target interfaces, body, guard and tail argument expressions. Callee names and local names are excluded. The linked hash extends each routine with its ordered callee implementation hashes. For a tail cycle, follow successors once from the selected root, assigning slots by traversal. Each member therefore has a deterministic rooted encoding under simultaneous renaming and permutation. Symmetric equivalent rooted encodings can share a hash. The snapshot additionally covers the complete parsed document including names, source strings and the binding-to-linked-hash map. A snapshot can change while the entry's linked hash stays fixed.

Proof reuse is internal to one engine process. The key covers the routine identity, scalar proof policy, module source and checker fingerprints and timeout. A changed implementation with the same interface can reuse a caller proof. Every affected implementation is relinked. A changed target contract changes the caller's proof key. No new proof set is installed after a failure. A native build runs verification in a fresh engine and accepts no supplied certificate.

## Commands

```sh
axc module check examples/parcel.axm --json
axc module verify examples/parity.axm --json
axc module run examples/parcel.axm 255 --json
axc module impact examples/parcel.axm examples/parcel.axm --json
axc module inspect examples/parity.axm ir --json
axc module build examples/parcel.axm -o parcel.exe --json
```

The parcel result is 215. Impact verifies both inputs and reports changes to interfaces, local proofs and linked dependencies. Module documents and [scalar workspace transactions](sessions.md) are separate interfaces in this version. Module commands do not update a workspace.

## Entry equivalence

Use `axc module compare BEFORE AFTER` when a change is meant to preserve what callers observe. At most one input may be `-` for stdin. There is no write. The checker verifies **both entire documents afresh** and requires equal positional parameter types, return type, precondition and postcondition at the entry point. Spelling can differ. This is a structural interface check, so a logically equivalent but differently expressed precondition can be rejected.

```sh
axc module impact examples/parcel.axm examples/parcel-refactor.axm
axc module compare examples/parcel.axm examples/parcel-refactor.axm --json
axc module run examples/parcel-refactor.axm 255
```

The implementation, local names and calls changed. The entries still return the same amount, including 215 for 255 pieces. The identity of a proof covers both verified snapshots in order, the policy, method and bounds. A `proved` result covers the returned value on every admitted input. It says nothing about internal values, cost, native lowering, different interfaces or external code.

**Reasoning across calls.** Equal linked IDs give identical rooted implementations under the content-hash assumption. For matching local routines, pair their calls by position. If the callees agree over their whole admitted domains, induction over the call sequence gives identical argument environments and results. In a tail group match all members in successor order. Equal ordinary calls give equal guards, transfers and exit values. Both programs already proved strict decrease. Check each paired dependency at most once.

For other acyclic code, symbolically expand the ordered calls and compare the two entry expressions under their common domain and precondition. Memoize exact linked applications with equal symbolic inputs. An internal difference may be invisible at the entry. Try its input on the caller only if parameter types and precondition allow it. If that fails to show a change, compare the caller itself. Only a disagreement replayed on both original entry points earns `refuted` with `behavior_change`. The witness uses the earlier entry's parameter names.

Both operands must pass ordinary modular verification first. The additional relation has a five-second cooperative budget, up to 2,048 expanded calls and 65,536 expression nodes. A solver query or a single reference evaluation can return after the budget. A changed tail group requiring symbolic expansion is unsupported. An incompatible interface, unproved operand, failed replay, resource limit or unknown solver result cannot certify a replacement. Results include work, proof keys and separate timings. See [the comparison study](../research/042-results.md).

## Retire a dependency

Use `axc module retire FILE OLD --using LIB --as DEST [--defaults] [-o NEW]` to replace the entire package under `OLD.` with adapters that use the approved package under `LIB.`. The owner chooses all three namespaces. Check the preview and retain the original. With `-o` the command repeats the work on the input it reads and creates a new file only on success. Compare `before` and `snapshot` with the preview if the files might have changed. The command never updates an existing output.

```sh
axc module retire examples/points.axm loyalty --using points --as bridge --json
axc module retire examples/points.axm loyalty --using points --as bridge -o upgraded.axm
axc module impact examples/points.axm upgraded.axm
axc module compare examples/points.axm upgraded.axm
axc module run upgraded.axm 40
```

The example keeps the maximum of 30 counted visits. The new library can triple a number only after that limit has been applied. Forty visits still earn 90 regular points and 10 bonus points. The receipt calculation still returns 90 even though it is outside the entry call tree.

### Scope

- Use an acyclic, verified module of at most 256 bindings. Each prefix follows the binding syntax. They must be disjoint, with no bare binding at a selected prefix, no existing descendant of the destination and no deletion of the entry point. Match complete path components. `old` never selects `older.rate`.
- All replacement-library dependencies must be inside that library. There must be at least one incoming call to the old namespace. For each old target reached directly from outside it, generate one new routine under the destination with the same suffix, formal names, types and contracts. By default its implementation can only pass input parameters and earlier call results to the replacement library and return a call result. An explicit [settings grant](#infer-new-settings) selects a different call language.
- Delete the old namespace including private helpers. Retarget all matching calls throughout the document and preserve everything else in the surviving definitions. The grant does not authorize different calculations in clients, additional permissions or a change to the entry point.

### Search and acceptance

Treat the previous implementation as the functional specification even if the contract leaves its output open. Search the [bounded components](#component-search) within the new library. Require a call at the root and retain its first representative separately from input variables. The initial probes are legal small and extreme inputs or a solver witness for the nonempty domain. Keep calls that agree with the old program on all current probes. Verify each proposal against the new library. An insufficient contract can force more distinctions among calls sharing an interface. A replayed failed obligation or a difference from the old behavior can add a probe and restart enumeration. A small or misleading sample can prevent discovery. It never suffices for acceptance.

Check the complete input, individual proposals and the rebuilt document. Re-read the emitted representation and independently check the edit scope. Apply [entry equivalence](#entry-equivalence) to every moved routine and every remaining routine, including unreachable clients, with one relation context for that final pair. Only a complete set of proofs earns `proved`. A failure in a proposed adapter can be diagnostic evidence about that adapter alone. No failed attempt creates a partial file. An unknown result is inconclusive.

Use up to five call occurrences in a tree, at most three parameters and 2,048 worst-case visits for library components, 24,576 examined trees, 65,536 distinct component evaluations, 24 input examples and 48 proposals per adapter. The cooperative twelve-second budget covers the migration including checks. Parsing the input file and installing the output file are separate. A single solver call or evaluation can overrun before a timeout is reported. The result includes snapshot IDs, moved names, adapters, redirected call count, proof keys and work counters. The scope covers the closed module only. A separately deployed caller of a removed name needs an explicit migration. See [measurements and failure cases](../research/043-results.md).

### Infer new settings

If a library now needs extra arguments, the owner can explicitly permit one direct call with new literal settings. This uses a separate search. Without `--defaults` the original search and grants above remain unchanged.

```sh
axc module retire examples/timer.axm old --using new --as bridge --defaults
axc module retire examples/timer.axm old --using new --as bridge --defaults -o timer2.axm
axc module compare examples/timer.axm timer2.axm
axc module run timer2.axm 900000
```

The previous function returned true after 15 complete minutes. The library takes a cutoff and a duration, both in milliseconds. The adapter supplies the constant 900000 and the previous input. The changed program must still return false at 899999 and true at 900000.

[A quieter interval](../examples/window.axm) illustrates the harder case. The service pauses from 13:15 through 13:29:59, taking seconds since midnight. Both low and high sample points fall outside this interval. Preview the migration with `axc module retire examples/window.axm old --using new --as bridge --defaults`. The two transitions identify inclusive bounds of 47700 and 48599.

* Replace each directly used old endpoint with a single call to an approved library binding of the same return type. Pass every original argument exactly once in any type-matching position. Require one or two original parameters and one or two extra canonical Boolean or machine integer literals. Thus the callee has at most four parameters. Reject computed arguments, additional calls and changes to the old interface. Check this form again on the reloaded document.
* Begin with legal example inputs and the previous results. If two rows differ along one numeric axis and have distinct results, try to narrow them to neighbors with unequal outputs. Stop at an illegal midpoint. No monotonicity assumption is needed. Fit constants for a candidate argument placement using the observed behavior and the new precondition. A solver witness of different behavior or a failed new precondition must reproduce on the original input. Add that example and retry. A weak modular contract can also block a candidate without supplying a real witness.
* The `defaults/direct` strategy asks for differing neighbors when all initial results are equal. On each numeric axis it may try two queries for distinct ordered result pairs, requiring both points to meet the original precondition and machine bounds. Each query gets up to 250 ms inside the existing deadline. Replay the two inputs in the old program before using them. A mismatch blocks publication. Inconclusive probes supply no evidence. Inspect `probe_queries` and `probe_unknown` in the endpoint's counters. A skipped probe can report an unknown without issuing a solver call. The direct SMT tactic applies only to these advisory queries. See [the comparison](../research/055-results.md).
* If fitting exhausts its examples or candidates with proposals left, restart once with a fresh initial sample, no bisection and no further neighbor queries. In this second pass a fit must also satisfy the new precondition and keep the result for **all** legal old inputs. These extra constraints may time out. They do not replace the ordinary concrete and symbolic checks. The same deadline and proposal count continue across the restart. A `restarted` value of 1 in an endpoint's search statistics indicates this second pass. Its work is included in all counts. The example count reports the larger retained set.
* Allow up to 24 stored examples at once, 48 proposals, 32 steps per bisection and 256 extra probes per endpoint. Each fit query can use up to 750 ms within the same 12-second overall cooperative budget. An inconclusive fit can be skipped. `search_exhausted` does not exclude other solutions. Inspect the returned adapters and counters. Different runs can choose different proved settings, including [equivalent intervals on sparse domains](../research/055-results.md#integration-and-the-exact-replay-failure). Preserve the published file and its snapshot when exact provenance matters.
* Require the actual new precondition and exactly equal results across the original domain. As in ordinary retirement, only fresh full verification and comparison of **every** survivor authorize a complete file. See the [first fitting study](../research/046-results.md) and [restart comparison](../research/051-results.md).

## Edit a return expression

`axc module edit FILE NAME FORMULA [-o NEW]` opens a single live revision, applies `formula` at base zero and, if requested, verifies the rebuilt graph before writing a fresh output. Only a proved or unchanged expression can be saved. Read `before`, `snapshot`, `event` and `proof` on success. A stale input file is a different snapshot. The command never writes over an existing file.

```sh
axc module edit examples/points.axm screen.total "base + extra if count >= 10 else base" -o reward.axm
axc module run reward.axm 8
axc module run reward.axm 10
```

This changes 26 to 24 for eight visits and keeps 32 for ten visits. The [checked expression](edits.md) uses machine types. Its names are the original arguments followed by the local names of all ordinary calls. Those calls still execute in order, even when the new result ignores them. In a tail routine this operation controls the base case only. The guard, tail destination, calls, effects and contracts stay fixed. A failure to prove a new result leaves the previous revision intact. An unchanged tree retains the earlier source spelling.

## Live module revisions

`axc module revise FILE NAME [-o NEW_PATH]` accepts one JSON object per line on stdin, with the [session framing limits](sessions.md). The input module must be a file. The owner selects a single editable final body, plus an optional new output path. The whole module must verify before the first request. No client-supplied paths, types, declarations, effects, references or certificates are accepted. Editing a member of a tail group only changes the base-case body.

| Request | Action |
| --- | --- |
| `{"op":"head"}` | Read current receipt, scope, contract, fan-out and save permission. |
| `{"op":"edit","base":0,"body":"min units 175"}` | Replace the current target's complete final expression in its original scope. Reject holes. A semantically identical syntax tree leaves the revision unchanged. |
| `{"op":"formula","base":0,"text":"min(units, 175)"}` | Replace the same expression using checked infix. Parameters and all earlier call results are in scope. |
| `{"op":"event","revision":0}` | Retrieve an accepted receipt including its canonical body. |
| `{"op":"restore","base":1,"revision":0}` | Verify a previous body, restoring its precise source and snapshot as a new revision. Restoring the current source is a no-op. |
| `{"op":"save","base":2}` | Reparse the complete projected document, compare it to the in-memory graph and verify in a fresh engine. Require an identical linked proof key. Publish once to the owner-selected unused path. |

A nonnegative integer base must exactly match the current revision, starting at zero. `proved` accepts a change, `unchanged` retains the head. Errors, unresolved proofs and invalid stale requests do not advance it. The limit is 512 accepted changes per process. Every receipt covers revision, action, previous event digest, binding, snapshot, linked entry, full proof key and body. Its event hash uses tag `module-event`. Retain the receipts externally for review. The history is process-local and discarded at EOF. The saved document contains only the ordinary module. The owner can version it in Git.

The editor keeps all signatures, call sites and tail edges fixed. The inbound closure follows both ordinary and tail edges, including each member of an affected cycle. Recompute linked identities of all affected roots in dependency order. Every proof key is checked against the current engine. Unchanged caller obligations can use the same key even when their linked code changes. A failure leaves the prior graph intact. The proof covers the stated contracts. Separate behavioral tests remain necessary.

Saving serializes compact sorted JSON up to the module size limit. A complete, synced temporary file in the destination directory is hard linked under the new name, then the temporary name is removed. Existing names are never replaced. Require a trusted directory and hard-link support. A crash can leave a temporary name, and media durability of the directory entry depends on the filesystem. The input file is a snapshot read at startup. No lock is held on it. Use the scalar workspace service when concurrent durable transactions are needed.

## Component search

`axc module compose FILE NAME [-o NEW_PATH]` accepts a draft with one missing, named pure function. Use a scalar definition ending in `body ?`, or an object with exactly `signature` and `body` where `body` is `"?"`. All other bindings must be complete. The two [example-guided commands](#choose-between-calls) also accept this draft. Without `-o` the proposed binding and evidence appear in the response. A requested save publishes a complete new file using an exclusive hard link. Existing paths are never replaced.

```sh
axc module compose examples/layout-gap.axm layout.border -o layout.axm --json
axc module verify layout.axm --json
axc module run layout.axm 4 --json
```

The [draft](../examples/layout-gap.axm) specifies eight pixels for every column plus one extra column. The response names `tiles.pad` and `tiles.pixels` and the run returns 40. Check which functions were used if you also care about cost, attribution or a particular dependency. The contract specifies the observable result. A parameter alone can satisfy an identity contract.

### Proof boundary

Verify the input domain and the closed library that remains after excluding the missing binding and its transitive callers, including tail groups. A temporary literal used for resolving graph edges cannot participate in candidate evaluation. Require that no admitted input permits two distinct results. A replayed pair yields `ambiguous`. This check alone does not establish that the result exists for every input.

The generator forms call trees using qualified library names and target parameters. It emits ordinary ordered `let` calls, binding repeated subtrees once. The result is a parameter or a named call result. No new arithmetic, implicit conversion, recursion, changed signature or extra effect is introduced. Every nominated solution must meet the missing binding's original contract, survive serialization with the same snapshot and interface and pass fresh verification of the **entire** module. A weak interface elsewhere can still block publication. Downstream contracts and all untouched bindings remain fixed.

The search accepts modules with at most 256 bindings. It uses APIs with zero to three parameters and at most 2,048 worst-case visits each. Try up to five call occurrences before sharing, 24,576 typed applications, 65,536 distinct concrete component evaluations, 24 test rows and 48 full proposals. The six-second budget is cooperative. A solver query, one interpreter call or a file operation can overrun a boundary. `unknown`, `timeout`, `limit` and `search_exhausted` do not establish impossibility. No failed search saves a program.

### Which candidate survives

Prefer components with an explicit result equation. Group terms by return type and the vector of their results on the current rows of examples. Initial examples include extreme values and single-parameter variations when admitted. If none are admitted, ask the solver for one. Concrete counterexamples that replay add new test inputs.

A failure under a permitted but hypothetical return value can instead add a new row for the same input. Collect the abstract call trace, including arguments calculated with earlier hypothetical results. Validate the admissibility, types and postcondition of each observed call. During screening for this row only, replay the permitted value for a matching component name and argument tuple. All other calls run normally. Conflicting results for one key cannot make a deterministic table. On a conflict or ineffective repeat, try preserving separate tree structures for terms involving the first divergent interface.

An event of kind `abstract` reports a possible API result alongside the actual result. It does not show a real execution failure. Only proposal screening sees the additional rows. The checker, interpreter, native backend and saved implementation always use ordinary module rules. Solver witnesses, time limits and search bounds can affect discovery. The language guarantees neither a minimal composition nor a complete search.

## Choose between calls

A weak postcondition may establish safety while several implementations fit a request. Supply examples at the **named target**, even if the entry point calls that target with different arguments or changes its return value.

```sh
axc module suggest examples/rows.axm view.limit examples/rows.json --json
axc module connect examples/rows.axm view.limit "size.compact(n)" --examples examples/rows.json -o short.axm --json
axc module run short.axm 8 --json
```

[The old rule](../examples/rows.axm) allows a display of up to twenty rows. Suppose the requested compact view allows four. [The example](../examples/rows.json) says input 3 returns 3. Both options fit. The decision tree asks about input 5. The compact view should return 4. Follow that branch and inspect its expression. The edited entry point returns 4 for input 8.

The examples file is UTF-8 JSON with one key `examples` and an array of one to eight pairs. Each pair is a positional argument array and expected result, as in `{"examples":[[[3],3]]}`. Use JSON booleans for booleans and integers in range for numeric values. Require distinct inputs admitted by the precondition and results allowed by the postcondition. The source and examples may each use stdin via `-`, one at a time. The examples payload limit is 131,072 bytes.

Both commands accept a component search draft or a complete module with a non-tail target. Verify a complete original before considering a replacement. Preserve all signatures, pure effects, the entry and every other binding. Exclude the target and its transitive callers as components. An edit replaces the entire sequence of local calls and the final expression. No database or running session is modified.

### Suggestions

`axc module suggest FILE NAME EXAMPLES` returns up to six choices. Start with the labelled rows. Add permitted small and extreme inputs, combinations using constants from the preconditions and library and perturbations of the supplied arguments. Start with at most 20 rows. Keep the limits from component search. Solver failures can add new real or hypothetical rows. Inspect `stop` to see which bound was reached. Use the same equation preference, structural refinement and modular proof rules as component search, without requiring unique results from the target contract.

Any option must verify in the complete graph, replay all labels, and differ from earlier choices on some real input in the test pool. The pool is finite. A valid implementation may have been discarded before selection, even if the response contains only one choice. The `suggested` response cannot save a program. An unsuccessful search with no choices reports `unknown`.

Start at `decision.tree`. A `choice` refers to the same numbered option. Otherwise inspect `args` and find the required result independently. Follow the branch with this `result` to its `then` node. If no branch fits, stop. The branches cover the displayed options, not all possible replies. Check the final expression against the request even if every answer was available.

Only real inputs and real execution results can become questions. For each group of options the planner evaluates every input partition with at least two different results. Its cost is the group size plus the sum of child costs. Singletons cost zero. Choose the smallest cost, breaking ties by maximum depth, sum of absolute input values and argument order. This minimizes expected questions under a uniform prior over the menu. `sum_depth` gives the total over all choices and `max_depth` the worst case.

### Read a rough draft

```sh
axc module suggest examples/rows.axm view.limit examples/rows.json --hint "return compact(n" --json
```

A hint supplies text for comparison **after** the ordinary menu has been verified. This example favors `size.compact(n)` even with the missing closing parenthesis. The output retains the original option numbers and decision tree. A hint cannot introduce a choice, validate an input, alter a binding, grant access or apply an edit. The tool never executes or imports the text. Leave it out to get the existing response without the `advice` field. Limit the hint to 4,096 characters. As with other command arguments, avoid passing private content on shared systems.

A bounded reader recognizes target input names and eligible library names. A function can be qualified with dots or double colons, or shortened to a unique last component. A call spelling takes function precedence over a similarly named input. Parentheses provide evidence for an apparent connection from a call to a nested call or input. Unrecognized calls interrupt that association. The scan stops at 256 recognized names or a nesting attempt beyond 64. Unknown text may still contain recognized names. Argument positions and repeated occurrences are ignored. There is no claim of equivalence or confidence.

The comparison uses a set of names and directed pairs for each expression. `advice.weights` reports the intersection size `matched` and sum of set sizes `combined` for each choice. Order by descending `2 × matched / combined` with zero for empty sets and original order on ties. Read `advice.order` for that ranking, `best` for all choices at the highest positive score and `preferred` for the first of them. With no overlap `best` is empty and `preferred` is null. A match can involve just an input parameter. Check behavior even for a unique match.

This ships the [short menu rule](../research/053-results.md). It can rank only choices in the menu. A separate experimental search explored more expressions. Both lost working solutions on some tasks.

### Explicit selection

`axc module connect FILE NAME EXPR [--examples CASES] [-o NEW_PATH]` accepts a parameter or a named call on zero or more such expressions. Use parentheses for calls, commas for separators and exact parameter types. Example expressions are `n`, `palette.default_color()` and `tiles.pixels(tiles.pad(n))`. The limit is 4,096 characters and 32 call occurrences. No literals, operators, arbitrary code, extra bindings or external names are allowed. Repeated subtrees are bound once. The caller can supply its own expression.

A fresh invocation reads the selected module, reconstructs the printed call tree and verifies the whole graph. It accepts no prior menu or proof as evidence. Repeat the examples on this command to require them. A mismatch returns `example_conflict` with expected and observed results. Only `proved` can publish a file under the same exclusive rules as component search. Check `before` for a complete original and `snapshot` for the produced graph. Keep input files immutable during review and use a trusted destination. Proof covers the stated contracts. Examples establish behavior only at specific inputs. Neither establishes the unwritten request.
