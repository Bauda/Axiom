# Design decisions

## 2026-12-15 · Start with an independent, executable semantic core

Use Python for compiler iteration. Keep the executable path independent of Python by targeting native objects through LLVM. This lets us test contract extraction, solver witnesses and optimized code without first building two backends. Compare the same LLVM version with optimized Rust. Revisit the host language if measured interactive latency demands it.

Use SHA-256 over an explicit canonical tree for early identities. Positional binders make local renames cheap. A content digest never constitutes proof.

## 2026-12-15 · Make familiar mathematical intent an explicit edit

The [projection experiment](research/002-projections.md) found that a grammar fixed parsing while leaving every task unsolved. Retain the compact core for review and exact machine control. Provide an agent-facing expression mode that proves safe compilation of mathematical intent, including the final narrowing, without changing existing contracts. Reject ambiguous semantics instead of trusting arbitrary Python. Test this on fresh tasks before changing the default.

## First research question

Can a compiler generate safe code directly from a functional postcondition, defer only genuinely ambiguous decisions and reduce agent turns? Compare against explicit bodies and bounded search on public development fixtures. Abandon the shortcut if it silently picks policy, accepts unsafe intermediates or saves effort only by shifting it into contracts. Charge for the specification in requirements trials.

## 2026-12-15 · Prove behavior before eliminating redundant work

Use exact path obligations and translation validation for the [measured arithmetic bottlenecks](research/004-scalar.md). Recheck every definition before lowering. Use the same relation checker for human or model edits through `axc compare`. Retain the fully guarded path as an independent control. Disable either optimization on a mismatch. Larger workloads, including memory access, still require separate evidence.

## 2026-12-15 · Let the previous version constrain a repair

Offer pointwise preservation only on explicit request. A new contract can be incomplete. An old answer that still satisfies it fixes the result for that input. If the remaining relation still admits two outputs, show both and decline to choose. [The contract experiment](research/005-synthesis.md) supports exposing this operation. The cost of writing the rules remains an open question.

## 2026-12-15 · Publish immutable snapshots with a single transactional head

Store normalized definitions separately from names and projections. Rebuild only the affected name buckets. Pin the verifier policy and require fresh proof for each new body. Use the same SQLite transaction for history and the current root. The [workspace tests](tests/test_store.py) cover process termination inside the transaction, competing writers, stale reads, rollback, corruption and upgrades. Trust the local database owner and keep authority out of agent requests.

## 2026-12-15 · Use full functions as a control

[Study 008](research/008-results.md) found more successful complete functions from the same model with bounded reasoning than from the compact guarded interface. Keep guarded edits for partial changes. Use ordinary full functions and a reasoning budget when testing a language benefit. Accept more exact familiar expressions under the same independent verification rules. Retain the explicit decline for unsupported floating-point semantics.

## 2026-12-15 · Separate modular assumptions from linking

Use [declared contracts](https://verus-lang.github.io/verus/guide/requires_ensures.html) at calls and require a [decreasing measure](https://dafny.org/latest/OnlineTutorial/Termination) on every recursive step. Acyclic calls and tail cycles cover two distinct control-flow requirements. Restrict mutual recursion to one tail successor per member and a u8 rank. This permits an explicit loop and a canonical rooted slot order without a general graph isomorphism procedure.

As in [Unison's structural hashing](https://www.unison-lang.org/docs/language-reference/hashes/), names do not belong in semantic keys. Use different keys for a caller proof and a linked entry so changing the callee body can preserve one and change the other. The [module tests](tests/test_modules.py) compare incremental checks with clean verification, rename the recursive group and exercise the native ABI.

## 2026-12-15 · Keep transaction state on the client

In [009](research/009-results.md), repeating the entire API consumed context and still yielded no complete repair. Test a narrower guided client on a single authorized binding. Keep state, grant validation and reference handling inside tools. Preserve explicit inspection, verification and the model's decision to commit. A state-specific grammar can constrain an action while leaving the implementation to the model.

## 2026-12-15 · Let the client retain the current edit handle

The [raw protocol study](research/009-results.md) failed on every task. A single-binding client can track the active reference and ask the offline tool for available actions after each response. This removes mechanical ref management and request construction. It also exposes a function-body projection and limits the actions shown. Keep inspection, verification and publication explicit. The [new trial](research/011-results.md) gained four of eight new repairs with the live command menu. Prefer that workflow in the agent entry point. The raw protocol remains necessary for multi-binding changes, custom retrieval and precise node edits. The menu cannot check an unstated business rule.

## 2026-12-15 · Stage a complete row transition

A language model that can write one predicate can still miss a second write, a stale row or an error exit. Try ordered rules with simultaneous field updates, one keyed row per table and no exposed pointers. The state machine owns each table. Treat byte validation, traversal, framing, rejection and the order of stores as compiler responsibilities. A separate supervisor can own persistence. Test if this reduces real editing failures against idiomatic programs with equivalent information.

[Lustre](https://homepage.cs.uiowa.edu/~tinelli/classes/181/Spring08/Papers/Halb91.pdf) supplies a precedent for synchronous updates. [P4](https://p4.org/wp-content/uploads/sites/53/2024/10/P4-16-spec-v1.2.5.html) supports atomic state changes in packet processing. [DBSP](https://arxiv.org/abs/2203.16684) addresses incremental queries over streams. Axiom currently uses a single ordered frame stream, bounded row maps, checked scalar expressions and explicit owner grants. It offers neither distributed transactions nor arbitrary queries. The research question is how much implementation work a verified change to this representation saves a small model.

## 2026-12-15 · Keep the shifted bits when masking a flag

The alert outbox checks a province bit selected at runtime. Expanding every possible shift count to an integer quotient and converting the result back to a bit vector exhausted a ten-second feasibility budget. A logical shift with the same count check proved the unchanged transition system. Keep the quotient representation for arithmetic contexts. The caller's type and operation select the encoding, independent of application or field names.

## 2026-12-15 · Compare complete transitions and test repair by example

A request can return the right answer while corrupting a row. Check preservation of the projected old outputs and all updated rows at the same time. A [three-application exercise](research/017-upgrades.md) now checks both code and actual journal contents. The projection deliberately requires identical table layouts.

The next experiment asks how often a model can select a policy change once the compiler has generated candidates consistent with a reported failure. [Oracle-guided synthesis](https://people.eecs.berkeley.edu/~sseshia/pubdir/icse10-TR.pdf), [Learn2Fix](https://mboehme.github.io/paper/TSE24.pdf) and [Socrates](https://doi.org/10.1145/3808279) motivate the use of distinguishing examples and multiple-choice questions. Here the teacher is the same inexpensive model that would otherwise write the change. It has only the original request, public cases and program. Test against the simplest automatic edit, a direct edit in ordinary code and selection without distinguishing examples. If the correct change is frequently absent, expand or replace the search before testing a more elaborate selector.

## 2026-12-15 · Remove redundant checks under an explicit proof boundary

An expensive part of a verified change can be disproving the old implementation. Rejecting that proposal on a few deterministic inputs leaves more time for the requested change. A stronger uniqueness query that omits the original implementation also reduces the work of checking preservation. [Replaying known answers](research/021-replay.md) measured the combined change with support for additional forms of binding. Correctness still depends on the all-input checks.

For compiled transitions, separate externally supplied data and existing state from properties freshly proved for a successful update. Preserve checks on the former, and provide `--guarded` to re-evaluate every assertion. In Linux x86-64 assembly this cut conditional and unconditional jump instructions in `ax_step` from 59 to 39 for the map and 51 to 42 for the alert planner. Counting static instructions does not establish a speedup. Test both builds under [the same protocol](research/022-design.md), checking every result and final state.

## Fuse local batch stages and materialize only at permutations

A bounded binary sequence gives the agent one element at a time for arithmetic, filtering and induction. The compiler supplies byte order, iteration, storage and stable permutations. The [stream fusion literature](https://www.cs.tufts.edu/~nr/cs257/archive/duncan-coutts/stream-fusion.pdf) and [formal account](https://isa-afp.org/entries/Stream-Fusion.html) motivate eliminating intermediate lists. Here fusion is a direct lowering of bounded stages. The reference interpreter materializes every result. Ordering uses [stable counting passes](https://www.cs.princeton.edu/courses/archive/spring09/cos226/handouts/Algs3Ch10.pdf) on unsigned bytes. Grouping preserves arrival order in bounded vectors. The shared storage is exclusive to a call.

A generated filter after two XOR scans exceeded the proof deadline despite a supplied example yielding an element. The checker now records a concrete survivor for existential feasibility when available, retaining a solver path on empty samples after filtering. A failed sample can refute an output guarantee. Only a fresh universal query can establish it. Reuse an already discharged wire bound solely for that output during that invocation. Compare the controls on independent generator seeds before attributing an improvement.

## 2026-12-16 · Keep the API contract fixed and change the search

Calling two components with equal behavior can lead to different obligations. [032](research/032-results.md) found that collapsing them under ordinary input-output observations could lose the only useful one. Preserving whole trees was costly. [033](research/033-results.md) reused the permitted hypothetical return values as extra observations for the other candidate callers. Prefer explicitly determined APIs, then use these extra rows to keep distinctions that matter. Search can be incomplete. Always reparse and prove the full graph before saving. Keep the five original search variants and three follow-up controls for replication.

## 2026-12-16 · Ask about behavior when contracts leave a choice

Small legal input probes prevent the [component search](spec/modules.md#component-search) from merging all terms with identical outputs on the few labelled cases. Use a minimum expected depth tree over real observations to expose concrete distinctions. [034](research/034-results.md) increased six-option coverage but showed that even perfect answers can pick an incorrect program. Separate suggestions from authorization. The owner selects a call expression and supplies the examples again. Verify every binding before saving. Keep the original unique-answer command for exact contracts.

## Preserve the first offer and repair absolute distance

[031](research/031-results.md) rejected default model review of ranked guards. The first suggestion still requires an explicit decision. Presenting the same candidates in a second order changed measured success substantially. Prefer asking for evidence about a behavior when the choice is ambiguous.

In [037](research/037-results.md), recognize a checked familiar distance before evaluating a potentially negative intermediate. Both endpoints and the final difference retain machine checks. Revalidate affected sources after upgrading. No stored primitive or accepted proof changes retroactively.

## Keep relative quantities as a separate repair strategy

[039](research/039-results.md) found a correct choice somewhere in the list on 76 of 80 known changes, up from 63. First choices still lost seven earlier successes. Keep the current ranking and offer `--relative` to an agent with evidence of a relationship between fields. Require the exact strategy and a new proof when saving.

## 2026-12-16 · Keep the most recent rule witness through the postcondition

[040](research/040-results.md) found a feasible input quickly but lost one diagnosis under the simpler control. In [041](research/041-results.md) retain the current assignment for a possible concrete refutation. Check all conditions on the full symbolic query and replay any claimed failure at the identical interpreter location. No successful guarantee can be derived from an example. Restrict preliminary substitutions to the existential part of flow verification and count all query attempts against the original budget.

## 2026-12-16 · Compare the caller before reporting a difference

[042](research/042-results.md) found that checking a repeated dependency once can avoid exhausting symbolic expansion. Prove matching callers by the dependency results and preserve full entry replay for changes. A private implementation difference alone does not establish a regression. The command keeps a fixed comparison budget and refuses certificates for unresolved comparisons.

## 2026-12-16 · Use verified prior behavior to retire a library

[043](research/043-results.md) showed that a weak application contract need not force an author to restate a complete specification. Accept an explicit grant covering one retired package, one closed library and a fresh destination. Build adapters from calls and parameters, split on observed failures and compare every retained routine at its original interface. A migration is all or nothing. The strongest unmerged alternative failed four instances on both systems and took more time in aggregate. The effect size remains uncertain outside these examples.

## 2026-12-16 · Product overflows

Use the [048 verifier](research/048-results.md) for nonconstant machine products in scalar bodies. Candidate intervals must be independently proved on the exact branch before using the endpoint rule for safety. Query actual simultaneous reachability before replaying a bad corner. Use equal named factors for the exact fallback. A range-only trial [missed an overflow under its time limit](research/047-results.md). Preserve all child checks and the exact product in surrounding expressions.

## 2026-12-16 · Independent division checks

Adopt [049](research/049-results.md) when both operands are quotients or remainders by literal nonzero divisors and all four endpoint calculations fit. Demand an independent solver proof of both ranges over arbitrary typed numerators. Keep all earlier guards and the exact result. The alternative using actual numerators lost previously decided programs on both hosts.

## 2026-12-16 · Mathematical entry checks

Preserve [logical arithmetic in entry checks](research/050-results.md) by sizing every intermediate over the full typed domain. Retain the checked machine operations, cast guards and division semantics. Use a bounded wide division loop without an additional runtime. Report a conservative native width ceiling explicitly.

## 2026-12-16 · Inferring literal settings

Keep the existing call language by default. Allow an owner to explicitly request a single approved API call with one or two extra typed literals. [Fitting with boundary probes](research/046-results.md) met the acceptance and work requirements on both systems. Preserve every caller and recheck all surviving behavior. A search failure cannot justify a partial file. Investigate sparse predicates that provide no initial positive example.

## 2026-12-16 · Rare results in previous behavior

On exhaustion, allow a [single quantified retry](research/051-results.md) within the same `--defaults` budget. Preserve the accounting and every verification step. It completed 48/48 new and 48/48 earlier cases per system. Directly seeking neighboring inputs with different results reduced the old evaluations but missed its primary threshold. Keep it as a benchmark control.

## 2026-12-16 · Ask for fewer concrete output predictions

Keep concrete [distinguishing questions](research/034-results.md) available for inspection. In [035](research/035-results.md) every constrained digit was valid, yet the reasoning agent declined 46 of 66 times with a correct option present. It solved 15/120 versus 31 with a menu. Avoid making this sequence the default. Test which names an agent can supply before asking it for an exact calculation.

## 2026-12-16 · Keep the common native comparison

[Two clean builds of dev31](research/036-results.md) met the aggregate speed and memory targets against both optimized Rust controls. Retain the 80-round extension for the noisy duplicate sort. Keep full process and memory checks alongside kernel measurements. Investigate decimal decoding on service frames independently. A later compiler change needs its own measurements before inheriting these results.

## 2026-12-16 · Keep an independent gate on edits

The [candidate installation study](research/054-results.md) found 15 wrong guided commits on new tasks, despite a correct proof and mentions of all required inputs. A repeated request led to 2/12 successes on new exercises and 7/8 on repeats. Preserve the command guide, record the gap and test feedback about behavior before publishing an edit. Keep the installer and the evaluated model separate.

## 2026-12-16 · Validate advisory probes on new projects

[052](research/052-results.md) selected direct SMT queries for neighboring inputs on a constant initial sample. They completed all known cases and reduced proposal counts. Much of the measured time benefit came from a single application. Keep dev32 until an independent suite can discriminate between these probes, early universal fitting and the existing retry.

## 2026-12-16 · Treat a draft as evidence of intended calls

Replaying first visible answers in [053](research/053-results.md) gave 33/120 with Axiom call hints, below the registered threshold. Python and Rust hints met the development criteria for a fresh test. The shorter Python menu tied the expanded search at 45, losing seven and gaining seven. Keep hint use explicit, verify the returned expression independently and test equivalent conventional help before attributing any gain to the language.

## 2026-12-16 · Keep the short menu intact

Offer `module suggest --hint` as a read-only comparison. Preserve choice numbering and behavior questions. Show ties and abstain on zero overlap. All [360 earlier decisions](research/053-results.md#installed-integration-check) reproduced with the original first-option fallback. A higher score cannot approve or save a change.

## 2026-12-16 · Use direct SMT to find rare transitions

[055](research/055-results.md) met the proposal, latency, coverage and leave-one-project-out requirements on both systems. The early universal fit used fewer proposals but took longer. Choose direct SMT for optional adjacent-input questions when all initial answers agree. Replay the witnesses. Preserve verification, fallback and the shared deadline. Keep the two alternatives as research controls.

## 2026-12-16 · Separate source replay from migration correctness

The integrated `--defaults` strategy reports `defaults/direct`. Repeated fits can choose different equally legal settings. [All 32 nearby interval choices](research/055-results.md#integration-and-the-exact-replay-failure) were checked after an exact replay stopped. Preserve the artifact and its identity. Keep strict replay and report any equivalences separately. Never let a probe authorize a change.

## 2026-12-16 · Show the examples before a save

[057](research/057-results.md) selected six Corners examples for a prospective review experiment. Keep these observations optional. Use only checked program behavior. An example generated from the old and edited programs conveys no authority to save and no knowledge of the intended result.

## 2026-12-16 · Keep the top-down search experimental

[059](research/059-results.md) recovered 11 attempts and lost two against the earlier large pool. The paired lower bound was zero. Keep the bounded search out of the default compiler. A maximum possible score against a draft can still favor a wrong computation. Check the source of the missing behavior before spending more compute on reordering.
