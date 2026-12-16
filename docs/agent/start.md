# Agent entry point

Run `axc docs start --json` in the installed environment for the versioned bootstrap, types, exact operator arities, example and checks. The command needs no workspace or network.

## Discover installed features

```sh
axc docs search "safe integer arithmetic" --type u32 --json
axc docs get arithmetic.add --budget 400 --json
axc docs error overflow --json
axc docs index --limit 4 --offset 0 --json
axc docs changes --since 0.1.0.dev1 --budget 16384 --json
axc docs check --json
```

Place the optional `--json` flag last. These documentation commands return schema 1 with the exact compiler version. Optional `--version VERSION` rejects a mismatch. Follow `next` with `--offset` until null. The index includes availability, summaries, links and per-record digests. A missing ID returns `topic`. For compact views use search. Request one exact ID with get.

The budget is 256 to 262144 ASCII bytes of compact JSON, default 4096. This conservatively bounds byte-based tokenization of the message content. Account separately for wrappers and conversation history. Lookups that cannot fit even one complete record report `context_overflow` with `required_bytes`. For a long upgrade history retry the read with that byte budget if it fits your context and the maximum. The current [coverage and digest](coverage.json) count records, examples and illustrated repairs. CI checks the inventory and exercises these examples. An inventory check alone cannot establish that an agent learned the language.

In a session, `{"op":"docs","action":"get","query":"recipe.change"}` retrieves a complete edit sequence. Use `{"op":"docs","action":"error","query":"overflow"}` for the same repair as the CLI. Replace `REF` placeholders with current session refs. The compiler version is part of the proof policy. Have the owner audit and revalidate workspaces created by an earlier build.

## Work with a scalar definition

For a new change, save a single UTF-8 definition with a `?` body. Call `axc check FILE --json` to see the required type. Replace the hole with a prefix expression and recheck. Call `axc run FILE ARG... --json` on boundary inputs. Use `axc fmt FILE --json` to retrieve normalized source. A file argument of `-` reads stdin.

For precise evaluation rules see [scalars](../../spec/scalars.md). A successful run establishes behavior for that input only.

For integer formulas try `axc put clamp.ax --math "return min(x, 10)" --json`. Use the returned `source` after both proofs succeed. `--infix` and `--prefix` only check types. Retrieve `axc grammar FILE --json` for constrained prefix decoding. See [edit rules](../../spec/edits.md).

Run `axc verify FILE --json` for all-input verification. Only `proved` discharges the contract. If a checked expression fails, replay the witness with `axc run` using the signature order. Fix the failing operation, preserve the precondition and recheck. For example, on unsigned inputs, `max 0 sub x y` underflows before the maximum. Use `if ge x y sub x y 0` for subtraction floored at zero.

To get the absolute distance between two unsigned values, use `abs(x - y)` with `--infix`. Run `axc docs get recipe.distance --json` for the core form, its contract and a test. The larger value comes first in the actual subtraction. Verify the surrounding computation as usual.

Use `axc build FILE -o NEW_PATH --json` to prove, compile and link a standalone program. Run it with the same arguments as `axc run`. `axc inspect FILE ir`, `optimized` or `assembly` shows the lowering. `axc demo midpoint` and `axc demo retry` exercise broken edits, witness replay and a native repair without a workspace. See [native limits](../../spec/native.md).

Run `axc compare BEFORE AFTER --json` to check two verified implementations of the same interface. To authorize a bounded difference append `--except "eq x 0"` before `--json`, with a boolean prefix expression over the original parameters. The remaining domain must be nonempty. On a difference the witness includes both results. Build with `axc build FILE -o FRESH_PATH --guarded --json` to retain the arithmetic guards for diagnosis.

With one body hole run `axc solve examples/coverage.ax --preserve examples/selection.ax --json`. It keeps all previous outputs permitted by the new postcondition. Omit the base to require a unique answer from the contract alone. The coverage example then returns `ambiguous` with two choices. Review the proposed source before applying a change. See [synthesis](../../spec/synthesis.md).

For a whole function use `axc put examples/midpoint.ax --function "return (lo+hi)//2" --json`. To state only a change use `axc put examples/selection.ax --delta "if all_areas: return paid" --json`. Other inputs retain the old result, available as `previous`. Both commands recheck the original interface. For multiline edits supply `-` instead of the quoted code and send the code on stdin.

Use `bor shl hi 8 lo` on two u32 parameters bounded by 255 to pack two bytes. In `--function` use `return (hi << 8) | lo`. Check the shift count first, then bound the high field to avoid overflow. A local initialized with `n = 0` can later use `n += 1` or `n |= 4`. Swap names simultaneously with `a, b = b, a`. In a function test `if n` means `if n != 0`. Keep boolean operands in `--infix`. Boolean `&` and `|` evaluate both operands. Prefer `and` or `or` when guarding a division.

To clear unsigned bits in a mathematical function edit, use `return word & ~mask`. Both operands must fit u32. A standalone mathematical complement is unsupported.

Owners can initialize a verified workspace with `axc store init project.axdb` and `axc store add project.axdb 0 examples.retry examples/retry.ax`. Read it with `axc store show project.axdb examples.retry`. Keep the returned event digest separately for `axc store audit project.axdb EVENT`. See [workspace administration](../../spec/workspaces.md) for rollback and verification after upgrades.

For a partial change try `axc grammar examples/selection.ax --delta --json`. Pass the returned grammar to a compatible decoder. Submit the code to `axc put FILE --delta TEXT` for verification.

For an owner-granted session, send `{"op":"begin"}` and keep the returned `ref`. Use `context`, `patch`, `verify` and `commit`. After each successful patch use the new ref. `axc protocol --json` gives the schema and [scoped sessions](../../spec/sessions.md) has a full example.

See `axc docs get language.familiar` for local rebinding, finite literal membership and bitwise operands. In function edits, `x += 1` creates a path-local value. The pinned `previous` stays immutable. In contracts, `to_u8 add int x 1` must fit in the range 0 to 255 before use.

For a complete call graph use `axc docs get language.module`. Save its `module` object as JSON, then use `axc module verify FILE` and `axc module run FILE 6`. The output is 6. See `language.tail` for bounded recursion and [module rules](../../spec/modules.md) for proof scope.

For a small client repairing one editable binding, start with [guided edits](../../spec/sessions.md#guided-single-binding-edits). Call `begin`, then `{"op":"guide","ref":"CURRENT"}`. Keep each returned ref and show the model only the display. Send its next command in `text`. Optional GBNF is valid for one response. When verifying an edit, ask for a preview with `{"op":"guide","ref":"CURRENT","text":"verify","preview":true}`. Check the original and new outputs against the task before deciding to commit.

To use existing local results in a change, get `recipe.formula`. Try `axc module edit examples/points.axm screen.total "base + extra if count >= 10 else base"`. Use the live revision operation `formula` for repeated edits with `base` and `text`. Earlier calls remain strict. See [return expressions](../../spec/modules.md#edit-a-return-expression).

For a whole-library migration try `axc docs get recipe.retire`. The owner must designate a retired package, a closed replacement package and an empty destination. Preview `axc module retire examples/points.axm loyalty --using points --as bridge`. Inspect the two adapters and three redirected calls. Repeat with `-o NEW_PATH` for a fresh file. Verify the input and result snapshots and compare the modules. A failed migration produces no partial file. [Scope and limits](../../spec/modules.md#retire-a-dependency) include clients outside the entry path.

If the approved library needs new arguments, see `axc docs get recipe.defaults`. Preview `axc module retire examples/timer.axm old --using new --as bridge --defaults`. This permits one direct call per adapter with one or two inferred literals. When all initial results agree, the fitter can look for two neighboring inputs with different results. Its `probe_unknown` counter records inconclusive attempts. Keep the saved snapshot for exact replay since different settings can have equal behavior. [Inspect the new settings](../../spec/modules.md#infer-new-settings) before saving.

For a refactor, get `recipe.equivalence` and use `axc module compare BEFORE AFTER`. Keep types and contracts unchanged. Only `proved` establishes equal entry results. Use the earlier input names when replaying a behavior change. To see which bindings changed, use `axc module impact BEFORE AFTER`. Try [two shipping calculations](../../spec/modules.md#entry-equivalence).

To fill one missing function with existing calls, get `recipe.compose`. Save its `draft_module` as JSON or use [the layout draft](../../examples/layout-gap.axm). Run `axc module compose examples/layout-gap.axm layout.border -o layout.axm`. Inspect the replacement, verify the whole file and run `axc module run layout.axm 4`. Expect 40. See [component search](../../spec/modules.md#component-search).

For weak contracts, get `recipe.wiring`. Run `axc module suggest examples/rows.axm view.limit examples/rows.json`. With a rough draft, optionally add `--hint "return compact(n"`. Inspect `advice.best` for ties and use the choice numbers in `options`. No preference is reported without overlap. Hints never execute. Follow `decision.tree` with the results the request requires. If no branch fits, stop. For a four-row view use `axc module connect examples/rows.axm view.limit "size.compact(n)" --examples examples/rows.json -o short.axm`. Run `axc module run short.axm 8` and expect 4. Check other inputs. See [choosing between calls](../../spec/modules.md#choose-between-calls).

To change a shared rule with an unchanged signature, use `axc module revise examples/parcel.axm rules.base -o changed.axm`. Send `{"op":"head"}` then `{"op":"edit","base":0,"body":"min units 175"}`. After a proved reply save with `{"op":"save","base":1}`. Persist the replies for review. The previous file is untouched. Get `recipe.revise` for rollback or see [live module revisions](../../spec/modules.md#live-module-revisions).

For an independent check on a small input space run `axc verify FILE --enumerate --json`. Use `axc docs get recipe.enumerate` for the expected counts. An input product above 65,536 returns unsupported. In familiar edits, literal membership accepts tuples, sets and lists. Use `a ^ b` on booleans to require exactly one.

When an existing calculation should see a different input, use a delta such as `if waive: return prior(fee=0)`. Original values fill omitted arguments. See `axc docs get recipe.prior` for the complete example and [the checks](../../spec/edits.md#reusing-an-earlier-calculation).

For a checked scalar product, `axc verify FILE --json` can report `product_bounds`, `product_extreme` or `product_exact` at the operation path. Inspect the overall status. A failed product can have a witness even when no other test hit the overflow. Read [the proof rule](../../spec/scalars.md#products) for the scope of each answer. An `operand_ranges` step on a sum, difference or product of [two divisions](../../spec/scalars.md#pairs-of-divisions) checks the outer overflow guard only.

Use `int` in a contract to express mathematical arithmetic. For example, `pre le add int x int y 4294967295` admits exactly the pairs of u32 inputs whose sum fits. Native [entry checks](../../spec/native.md#mathematical-checks) reject intermediate bounds above 256 signed bits.

## Stateful programs

Use `axc docs get language.flow` for a complete TOML program. Follow `language.frames` for inputs, `language.rows` for the evaluation order and `flow.edit` for a scoped change. With the [running totals example](../../examples/flows/totals.axf), run `axc flow check examples/flows/totals.axf`, then `axc flow verify examples/flows/totals.axf`, then `axc flow sample examples/flows/totals.axf`.

Run a verified file with `axc flow run FILE --stdio` or build a native image with `axc flow build FILE -o APP`. Grant only stdin and stdout by launching `APP --stdio`. Frame errors use the [stream protocol](../../spec/flows.md). Never interpret those lines as a successful response.

See the [application wire formats](../../examples/flows/README.md) for a map, running totals and a deduplicated outbox. The outbox includes a verified retry-policy change. With a masked variable shift, preserve the declared count bounds. A faster proof encoding does not alter the valid input range.

## Persistent histories

Retrieve `axc docs get language.journal`. For a flow declaring both journal effects, the owner creates an empty log with `axc flow journal FILE init LOG` and runs `axc flow run FILE --stdio --journal LOG`. Add `--native` to compile a fresh worker. The program itself receives no path. Stop the writer before audit or recovery. Keep trusted tip values outside the log. See the [journal protocol](../../spec/journal.md).

## Change a protocol

Retrieve `axc docs get language.compatibility`. Use `axc flow compare BEFORE AFTER --default enabled=false` for one new boolean field. A changed reply or row can yield an abstract counterexample. Compare a narrower business policy with `--except "op == 3"` only when that is the intended scope. [Migrating an old journal](../../spec/journal.md#change-the-program) requires full preservation and a new path.

## Repair one policy decision

In `axc flow verify FILE`, read `witness_search` only for solver diagnostics. A fallback is another proof attempt within the same budget. Rely on top-level `status` and replay a failing event on the stated rows. Reachability from zero may be unknown.

Use `axc docs get recipe.policy` for a complete program and expected history. Save the two fields `flow` and `example_data` to separate files as TOML and JSON. Run `axc flow locate FILE EXAMPLES`. Read the first mismatch per failing history and the possible condition names. An earlier update can cause a later wrong reply. Try an edit using `axc flow edit` or request a list with `axc flow suggest FILE EXAMPLES -o NEW_MENU`. Inspect the numbered conditions and the concrete differences before choosing. The first suggestion favors existing decision boundaries. Test exceptions the examples omit. If the options add incidental tests, use `axc flow suggest FILE EXAMPLES --local -o OTHER_MENU` for smaller changes. For an order or distance between two fields try `axc flow suggest FILE EXAMPLES --relative -o GAP_MENU`. Check swapped values, ties and limits. Use `axc flow pick FILE EXAMPLES NEW_MENU INDEX -o NEW_FILE` only for an option that matches the requirement. Add tests outside the examples. See [policy search](../../spec/policy.md) and the [map exercise](../../examples/flows/README.md#repair-an-expiry-rule).

## Audit a compiled stream

Run `axc flow inspect examples/flows/totals.axf ir --json` and check `object.inputs.discharged`. Standalone applications use `object.inputs.abi = owned32-v1` with private zero-initialized tables. Executing a new process starts a fresh store. For a fully guarded comparison append `--guarded` before `--json`. Use `axc flow build examples/flows/totals.axf -o checked --guarded` for the audit executable. Both modes require a new proof and an unused output path for the build.

## Transform binary data

Use `axc docs get language.batch` for a complete UTF-8 TOML document and `axc docs get sequence.group` for a tested stable partition. Each `sequence.OP` record contains a complete program and expected output hex. For example, save the `batch` field as `units.axb` and run `axc batch sample units.axb`. Use `axc batch edit units.axb scale "x // 20"` to check a replacement. Run `axc docs get language.batchabi` before connecting binary streams. Use `axc batch inspect FILE ir` to check `object.inputs.helpers`. `ax_ranks` means a stable scatter to final positions, `ax_groups` means intermediate vectors and `ax_radix` can also handle repeated values by counting. See [sequence semantics](../../spec/batches.md).
