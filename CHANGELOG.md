# History

## 0.1.0.dev33 · Development · 16 December 2026

- `axc module suggest ... --hint TEXT` adds [read-only advice](spec/modules.md#read-a-rough-draft) to the existing list. The hint is never executed. Review the decision tree and call `module connect` explicitly. Omitting the flag preserves the earlier output. The [evaluation](research/053-results.md) reused tasks, with mixed results.

## 0.1.0.dev32 · Development · 16 December 2026

- `axc module retire ... --defaults` can [retry with a quantified search](spec/modules.md#infer-new-settings) within its existing budget. The strategy label changes from `defaults/boundary` to `defaults/fallback`. Existing source remains valid. Revalidate before publishing and rebuild native objects.

## 0.1.0.dev31 · Research preview · 16 December 2026

[GitHub prerelease](https://github.com/Bauda/Axiom/releases/tag/v0.1.0.dev31) · [Artifact checks](research/036-candidate.md) · [Measured revision](https://github.com/Bauda/Axiom/tree/d1eea9868fb241defff6c021389dc38c1e939666)

This candidate targets x86-64 Windows and Linux with CPython 3.13. It has no production stability guarantee. Back up workspaces before upgrading. Compare installed changes with `axc docs changes --since YOUR_VERSION --budget 16384`. Audit the current head and revalidate it before further writes. Discard old session handles, regenerate menus and rebuild native objects.

- Added `axc module retire ... --defaults` in 0.1.0.dev31 to [infer new literal arguments](spec/modules.md#infer-new-settings) for a single verified library call. Try `axc docs get recipe.defaults`. Ordinary retirement keeps the original grants.

- Extended [native mathematical preconditions](spec/native.md#mathematical-checks) through 256 signed bits under conservative bounds in 0.1.0.dev30. Wider estimates give an explicit unsupported result.

- Added [independent quotient and remainder checks](spec/scalars.md#pairs-of-divisions) in 0.1.0.dev29. Arithmetic terms and postconditions retain exact semantics.

- Added [product range checks](spec/scalars.md#products) with actual endpoint reachability and overflow replay in 0.1.0.dev28.

### Earlier development versions

- Added `axc module edit` and the `formula` revision operation in 0.1.0.dev27. [Checked infix](spec/modules.md#edit-a-return-expression) can use parameters and earlier call results while keeping the original calls and contracts.

- Added `axc module retire` in 0.1.0.dev26 for [checked library replacement](spec/modules.md#retire-a-dependency). Try `axc docs get recipe.retire`. The distribution check now exercises the migration, comparison and upgrade history from an installed build.

- Added `axc module compare` in 0.1.0.dev25 to [check refactorings across calls](spec/modules.md#entry-equivalence). A replayed difference refers to the actual entry point. The onboarding client can request longer upgrade histories within the documented reply limit.

- Added [faster rule feasibility and postcondition diagnostics](research/041-results.md) in 0.1.0.dev24. Flow verification reports `witness_search` counters. Successful postconditions still require full proof.

- Added `axc flow suggest FILE EXAMPLES --relative` for [repairs involving quantities](examples/flows/README.md#distinguish-a-gap-from-a-cutoff) in 0.1.0.dev23. Refresh saved menus after upgrading.

- Corrected unsigned `abs` and added explicit [checked distance](spec/edits.md#checked-magnitude-and-distance) for familiar formulas in 0.1.0.dev22. Recheck infix edits across the upgrade. Existing core expressions keep their semantics.

- Added `axc module suggest` to distinguish valid compositions with real examples and `axc module connect` to verify an explicit selection or new expression in 0.1.0.dev21.

- Added `axc module compose` to fill one function with existing API calls, preserving its declared contract and checking all callers.

- Added the scalar language, structured CLI, executable reference semantics and offline agent bootstrap.
- Introduced midpoint and bounded retry examples.
- Added path-sensitive Z3 verification, witness replay and a regression for formatting postconditions that refer to the result.
- Added the x86-64 native backend, LLVM inspection and replayable midpoint and retry demos.
- Added familiar expression edits, checked mathematical translation and bounded GBNF export.
- Added verified behavior comparisons with scoped exceptions and a native proof-guided optimization policy. Use `--guarded` to retain arithmetic guards.
- Added `solve` with ambiguity witnesses and optional preservation of all legal prior results.
- Added finite function edits and explicit partial changes with verified fallback.
- Added checked unsigned bit operations, arithmetic updates to locals and proved alternatives for large product comparisons.
- Supported masked complement in mathematical edits and reduced bit-vector translation overhead in synthesis.
- Added verified SQLite workspaces with rollback, audit and body edit conflict checks, plus a bounded grammar for partial changes.
- Added scoped JSON edit sessions, fresh handles, typed node replacement, verified reuse and a generated request schema.
- Added versioned offline reference lookup, example and repair coverage and session access in 0.1.0.dev2. Audit and revalidate workspaces after upgrading.
- Preserved unsigned widths when capturing previous values. Checked exact bit operands, local rebinding and bounded tuple membership in mathematical edits.
- Added closed modules, modular proofs, impact analysis and native bounded tail recursion in 0.1.0.dev3. Audit and revalidate older scalar workspaces.
- Added a guided session for one editable binding, live command menus and per-step grammar in 0.1.0.dev4. Audit and revalidate older scalar workspaces.
- Added live, single-body module revisions in 0.1.0.dev5. A save recomputes the module and every proof from source. Audit and revalidate older scalar workspaces.
- Added exhaustive small-domain verification, width-aware symbolic conversions, boolean XOR and literal set and list membership in 0.1.0.dev6. Audit and revalidate older scalar workspaces.
- Added checked recalculation of a pinned implementation with keyword argument updates in 0.1.0.dev7. The local name `prior` is reserved in deltas. Audit and revalidate older scalar workspaces.
- Added bounded row machines, strict UTF-8 and numeric framing, inductive transition verification and an independent native stream backend in 0.1.0.dev8. Audit and revalidate older scalar workspaces.
- Added checked bit-vector encoding for masked shifts, a synthetic alert outbox and a versioned key-value example in 0.1.0.dev9. Audit and revalidate older scalar workspaces.
- Added explicit journal capability grants, checked replay, native supervised execution and prefix recovery in 0.1.0.dev10. Audit and revalidate older scalar workspaces.
- Added checked schema comparison, defaulted journal migration and ordered contract clauses in 0.1.0.dev11. Audit and revalidate older scalar workspaces.
- Added guard suggestions from example histories, distinguishing requests and independently rechecked selection in 0.1.0.dev12. Regenerate older menus. Audit and revalidate older scalar workspaces.
- Preserved checked numeric tests, tuple rebinding and eager boolean operations in familiar edits in 0.1.0.dev13. Strengthened exact-equation proofs.
- Discharged specific transition checks at proved paths in 0.1.0.dev14. Use `--guarded` for direct comparison.
- Added bounded binary pipelines, checked integer codecs, per-element proofs, ordered grouping and native sequence programs in 0.1.0.dev15.
- Standalone flows own their state in 0.1.0.dev16. Fresh initialization and preservation proofs discharge repeated invariant checks. The external-state ABI keeps those checks. Strict UTF-8 decoding now processes one scalar per iteration.
- Added `axc flow locate` in 0.1.0.dev17 to report first wrong replies and possible guard locations, including earlier silent state changes.
- In 0.1.0.dev18, sorting can use bounded frequency counting and a final grouping can write directly to stable positions. The guarded grouping path still uses growable vectors.
- In 0.1.0.dev19, guard search ranks small exceptions using neighboring conditions and named comparisons. Pass `--local` for the previous ordering. Regenerate menus and inspect the new order.

After an upgrade audit and revalidate older scalar workspaces. There is no stable release yet.
