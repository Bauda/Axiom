# 033 · Use the hypothetical API outputs as extra tests

**16 December 2026 · Follow-up development protocol.** [Original matrix](032-design.md) · [Failure analysis](032-results.md)

The most expensive 032 case consumed 60% of the adaptive search's work. Preserving every tree involving an uncertain function throws away much of the benefit of grouping by observations. A smaller distinction might suffice.

[Counterfactual symbolic execution](https://www.cs.yale.edu/homes/piskac/papers/2019HallahanETALSymbolicExecution.pdf) uses hypothetical return values to diagnose modular verification failures. [Modular specification inference](https://simons.berkeley.edu/sites/default/files/docs/17452/williamhallahantfcssynthesisslides.pdf) can use abstract counterexamples when searching for better contracts. Here every published contract and every component stays fixed. Use hypothetical results to search for a different composition.

## Prediction

Suppose a failed modular proof includes an input and a sequence of permitted results for calls in the candidate. Replay the hypothetical calls in order. Check that the input, preconditions, result types and written postconditions permit those values. Construct a second test with the same outer input and a finite table of overrides for named APIs on those particular arguments. Other calls run normally. Reapply the same table to every candidate in that search. Group intermediate terms by their vectors of observed results across both ordinary and hypothetical tests.

Only the generated call edges are overridden during screening. Nested library implementations either run normally or are replaced as a complete external call. A hypothetical row is never evidence of a concrete error. If a single implementation and argument vector would need conflicting answers, do not claim a deterministic interpretation. Retain the structural fallback for that case or a repeated unhelpful table. The acceptance boundary remains a fresh proof and checked reconstruction of the entire module. No override can reach a normal execution, compiler object or saved document.

Predict fewer retained terms and fewer attempted applications than 032's adaptive method without losing a success. Test the original 48 problems and a separate set of components whose contracts determine only a quotient of the result. The latter challenges a policy of simply using exact equations. Each calculation has the same four library treatments. All comparisons retain the budgets of 032, including the total number of ordinary plus hypothetical test rows.

Compare original adaptive and equation-first search with two alternatives. The first preserves a single extra bit per term indicating whether any component lacks a syntactically exact result. The second uses the new hypothetical tests, with and without equation preference. Include a variant that permits only syntactically exact components. If a simpler policy matches coverage and costs less, use it. Prefer larger coverage, then fewer examined applications, then fewer solver queries, subject to all external checks. Treat host timing as secondary. Keep all data and limitations, including cases already used in development.

## Fixed workload

Eight [additional computations](../bench/assembly_partial.py) use equivalence classes such as a four-item block index, an offset, a residue or a threshold. A guaranteed relation on the returned class must suffice for a later step. Include the twelve earlier tasks and all four catalog variants. The six methods are `equations`, `adaptive`, `exact`, `flag`, `probe` and `hybrid`. Flag and hybrid use equation preference. Probe uses name order. The new rows use a table keyed by qualified API name and concrete argument tuple for the duration of a single search. Cap test rows at 24 including ordinary examples. Shuffle all 480 jobs with seed 330409 and report paired intervals by base calculation as in 032. Report old and new families separately.
