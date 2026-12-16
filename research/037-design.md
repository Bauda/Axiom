# 037 · A checked distance in familiar edits

**16 December 2026 · Compiler diagnostic.** [Observed failure](031-results.md#comparison) · [Original edit semantics](https://github.com/Bauda/Axiom/blob/34f82fe/spec/edits.md)

Two otherwise correct scorekeeper edits failed after subtracting two unsigned scores and then asking for an absolute value. A smaller bug affects even `abs(x)` for positive unsigned `x`. The current translation eagerly evaluates `0 - x` while taking a maximum. An absolute value should only require a representable magnitude.

For checked familiar expressions recognize the complete syntactic form `abs(a - b)` as the nonnegative distance between two same-typed integers. Compile it to `max(a, b) - min(a, b)`. Treat `abs(a)` as distance to zero. Retain the checked subexpressions, subtraction and final range test. Preserve signed minimum and division errors, outer expressions, bare subtraction and the behavior of stored prefix programs. This is a deliberate change in the interpretation of a checked familiar edit. Do not silently reinterpret archived core code or broaden a precondition.

Require the following checks before shipping.

1. Prove agreement with an independent conditional distance contract over the full unsigned domains and a representable signed domain. Check all 65,536 u8 pairs with the interpreter and the guarded and optimized native backends. Probe signed minimum, reordered inputs, zero, extreme differences, unrelated overflow, assigned names and nested operations.
2. Replay all 360 existing direct familiar edit attempts from [020](020-design.md) and [031](031-design.md), retaining every rejected answer and both existing location treatments. These are known answers, with two predicted gains on a single change. No new model calls or new study result. Verify the original digests, metering and receipts before regrading. Use the same independent executable judge, oracle and deadline. Avoid changing the approved results or publishing answer bodies.
3. Reject the translation on any new wrong result from a previously correct edit, a missing arithmetic check or an unresolved proof for either unsigned domain. Track edits that become executable but still fail the oracle.

Safe checked distance is worth supporting even with no measurable population effect. This small fix cannot explain the much larger gap between verified suggestions and correct repairs. Test the latter separately.
