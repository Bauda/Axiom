# Agent entry point

Run `axc docs start --json` in the installed environment for the versioned bootstrap, types, exact operator arities, example and checks. The command needs no workspace or network.

For a new change, save a single UTF-8 definition with a `?` body. Call `axc check FILE --json` to see the required type. Replace the hole with a prefix expression and recheck. Call `axc run FILE ARG... --json` on boundary inputs. Use `axc fmt FILE --json` to retrieve normalized source. A file argument of `-` reads stdin.

For precise evaluation rules see [scalars](../../spec/scalars.md). A successful run establishes behavior for that input only.

For integer formulas try `axc put clamp.ax --math "return min(x, 10)" --json`. Use the returned `source` after both proofs succeed. `--infix` and `--prefix` only check types. Retrieve `axc grammar FILE --json` for constrained prefix decoding. See [edit rules](../../spec/edits.md).

Run `axc verify FILE --json` for all-input verification. Only `proved` discharges the contract. If a checked expression fails, replay the witness with `axc run` using the signature order. Fix the failing operation, preserve the precondition and recheck. For example, on unsigned inputs, `max 0 sub x y` underflows before the maximum. Use `if ge x y sub x y 0` for subtraction floored at zero.

Use `axc build FILE -o NEW_PATH --json` to prove, compile and link a standalone program. Run it with the same arguments as `axc run`. `axc inspect FILE ir`, `optimized` or `assembly` shows the lowering. `axc demo midpoint` and `axc demo retry` exercise broken edits, witness replay and a native repair without a workspace. See [native limits](../../spec/native.md).

Run `axc compare BEFORE AFTER --json` to check two verified implementations of the same interface. To authorize a bounded difference append `--except "eq x 0"` before `--json`, with a boolean prefix expression over the original parameters. The remaining domain must be nonempty. On a difference the witness includes both results. Build with `axc build FILE -o FRESH_PATH --guarded --json` to retain the arithmetic guards for diagnosis.

With one body hole run `axc solve examples/coverage.ax --preserve examples/selection.ax --json`. It keeps all previous outputs permitted by the new postcondition. Omit the base to require a unique answer from the contract alone. The coverage example then returns `ambiguous` with two choices. Review the proposed source before applying a change. See [synthesis](../../spec/synthesis.md).

For a whole function use `axc put examples/midpoint.ax --function "return (lo+hi)//2" --json`. To state only a change use `axc put examples/selection.ax --delta "if all_areas: return paid" --json`. Other inputs retain the old result, available as `previous`. Both commands recheck the original interface. For multiline edits supply `-` instead of the quoted code and send the code on stdin.

Use `bor shl hi 8 lo` on two u32 parameters bounded by 255 to pack two bytes. In `--function` use `return (hi << 8) | lo`. Check the shift count first, then bound the high field to avoid overflow. A local initialized with `n = 0` can later use `n += 1`.

To clear unsigned bits in a mathematical function edit, use `return word & ~mask`. Both operands must fit u32. A standalone mathematical complement is unsupported.

Owners can initialize a verified workspace with `axc store init project.axdb` and `axc store add project.axdb 0 examples.retry examples/retry.ax`. Read it with `axc store show project.axdb examples.retry`. Keep the returned event digest separately for `axc store audit project.axdb EVENT`. See [workspace administration](../../spec/workspaces.md) for rollback and verification after upgrades.

For a partial change try `axc grammar examples/selection.ax --delta --json`. Pass the returned grammar to a compatible decoder. Submit the code to `axc put FILE --delta TEXT` for verification.

For an owner-granted session, send `{"op":"begin"}` and keep the returned `ref`. Use `context`, `patch`, `verify` and `commit`. After each successful patch use the new ref. `axc protocol --json` gives the schema and [scoped sessions](../../spec/sessions.md) has a full example.
