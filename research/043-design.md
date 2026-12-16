# 043 · Can the previous library specify its own replacement?

**16 December 2026 · Development protocol.** [Assembly](033-results.md) · [Equivalence](042-results.md) · [Module conventions](../spec/modules.md)

The owner wants to drop a dependency and has approved a different library. Clients must keep working, including clients outside today's entry call tree. Existing composition requires the owner to supply a contract that permits only one answer per input. A common application contract such as a score within a range does not say which score is correct. The previous verified implementation has that information. Can the compiler use it without making a model reconstruct the missing specification?

This builds on [SOAR](https://aidanby.github.io/files/splash2020.pdf), [work on removing deprecated Java APIs](https://cristina-david.github.io/refactoring.pdf) and counterexample-guided synthesis. We study a restricted but checkable setting. Given three disjoint namespace prefixes in one verified, closed, acyclic module, remove every binding in the first, use only calls to the second plus the original parameters for new adapters under the third, and change only corresponding call targets in remaining code. Require the replacement library to be self-contained. No edits to existing signatures, client expressions or capabilities. Match complete path components, preserve suffixes, reject collisions and never remove the entry point.

## Proposed experiment

Build twenty original small migrations spanning numeric conversions, ranges, selectors, encodings and Boolean decisions. Each has two retired functions referenced from outside the retired package. Include five straightforward cases where single calls can suffice, ten needing compositions and five with longer chains or branching arguments. Include weak guarantees, near matches, different argument order, internal helpers, repeated dependencies and a client ignored by the primary entry. Supply legal inputs and expected answers in a separate implementation for **both retired functions and the external entry**. Check full byte domains where possible, and selected boundaries for larger products. Do not select or order proposals with the external tables.

For each migration run two library layouts. In the first use normal names. In the second apply a deterministic name permutation within the replacement library, including internal links, to disturb search order. Use the same retired code and answers. Run these controls on all forty migration instances.

| Method | Enumeration | Exercise during search |
| --- | --- | --- |
| single | Single calls, no observational merging | Parameters and one component, all legal argument orders |
| trees | Unmerged typed trees | Filter by the old program's answers on the standard small seed |
| observed | Group by observed results | Same fixed seed |
| edges | Group by observed results | Extend to at most 24 legal input rows with boundary and literal neighborhoods from the old code |
| adaptive | Group by observed results | Start on the small seed, split on replayed differences and actual failing inputs. Separate component interfaces after insufficient contracts. |

For every method require a component call at the root. Use the [existing call universe](../axiom/components.py) through five call occurrences, API arity up to three, 24,576 examined trees, 65,536 distinct component evaluations, 24 test rows and 48 proposals per endpoint. Use at most 12 seconds per complete migration including proof checks. A timeout, exhaustion, unsupported result or incomplete set of adapters counts as a failure. No partial publication. Shuffle jobs with seed 430429. Run Windows and Linux separately. Report verified whole migrations, pairwise differences with 10,000 resamples of entire original migrations at seed 430441, queries, typed trees, concrete and abstract failures, median and p95 elapsed time, and differences across systems. Times are development measurements under load.

Use identical proof gates even for the simple baselines. Every retained proposal needs a fresh proof of its obligations against a verified library and equality to the old implementation for every admitted input. Rebuild and recheck the complete graph, each moved boundary and the entry before making a new file visible. Validate saved documents separately against the declared edit scope. On Linux compare interpreted and independently compiled executions with the external tables for originals and each distinct successful outcome. Exercise withdrawals of necessary APIs, a plausible wrong output still satisfying the loose contract, a replacement reaching outside the approved namespace and a failed second adapter. Reject publication on every such error.

## Decision

Offer migration only if there are no wrong results, scope violations or partial writes, at least 32 of 40 complete on **each** host by a single method, and that method beats single calls by at least 20 percentage points with a positive lower bound. Prefer the method with the most complete migrations on the weaker host. For ties use fewer examined trees summed across both machines, then fewer queries. Report the comparison against the strongest simple multi-call method even if no improvement remains. Retain the plain method if it does just as well with less work. The core hypothesis is that existing code can replace a new precise contract during a migration. Adaptive refinement is a second, separable hypothesis.

These supplier-controlled examples measure compiler capability. They cannot establish productivity gains on external migrations, compare language models, or decide which package the owner authorizes. A follow-up should test how often agents can select and complete a requested change using the shipped tools, with conventional language and automatic search controls.
