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
