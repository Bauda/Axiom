# 066 · Find a safe order from a short precedence request

**16 December 2026 · Compiler development protocol** · [Exact feasibility labels](065-results.md) · [Paired checker](064-design.md)

A change can be safe as a whole even when each route by adjacent swaps fails. Here the owner states a precedence requirement between named operations. The compiler may rearrange other unpinned operations. It may never change a formula, the binary interface, an operation's name, a pinned position or the declared length bound.

The immediate question is how much of the exact 650-request ceiling a practical checker can recover. A second question is how many failed proof attempts one distinguishing input can save. [Oracle-guided component synthesis](https://www.microsoft.com/en-us/research/publication/oracle-guided-component-based-program-synthesis/) uses examples and constraints to find programs. This search has an executable specification for every input, the previous version of a stateful stream. It must handle filters, changing histories, quotas and repeated words, and preserve the order of emitted values.

## Protocol

Replay the [120 starting programs](065-programs.csv) under all ten pair reversals. Fix the initial alphabet map in place. Pass the original program, pin and requested pair to the search. Use no other knowledge of the fixture, reference model, accepted orders, reachability counts or distinguishing words. Keep the labels outside the search process until all choices are sealed. These are engineering measurements on previously examined programs.

Try orders by increasing inversion count with the original indices as the lexicographic tiebreaker. Bound the number of movable stages at nine, generated complete orders at 1,024 and comparison attempts at eight per request. Use five seconds per request including preparation. Apply the same stage limits and mandatory safety requirements as in 064. Require a fresh successful comparison with the Word method for **every** accepted revision. A demonstration that fails or times out gives no approval.

1. **Sample.** Screen each proposal on the supplied sample. Compare the survivors, discarding the information from failed proof attempts.
2. **Replay.** Also reuse earlier paired comparisons' directly replayed counterexamples on every subsequent candidate for that request.
3. **Probes.** Also try deterministic additional words derived from the input format, the sample, its order and repeated values. Use a fixed small budget for these probes. Do not tailor them to the alphabet, library or expected outputs.

For each arm also measure what would happen if the first proposal passing the initial concrete screen were trusted without comparison. This observational diagnostic must not publish such a revision. The independent graph exploration in 065 is a stronger but specialized conventional oracle on the same small domain. It already obtains all 650 answers. This experiment makes no language superiority claim.

## Measures and decisions

Shuffle 1,200 requests with seed 660122. Rotate the first method over consecutive tasks. Use one process per operating system, one fresh search per request and arm. Publish the exact ranks, selected permutations, attempt counts, probe counts, tested candidates, stops, times and final proof identities. A fixed five-stage population has 60 possible orders for each reversal before screening. Count every request, including the 550 impossible ones. Check the original and selected operations by name and definition. Replay selected solutions against the independently computed labels, including named order and pinned position. Report the distance penalty when a more distant schedule succeeds.

For an implementation candidate require **at least 618 of 650** feasible requests, no invalid approval, no acceptance on impossible requests and overall p95 below two seconds on both systems. Require independent native replay of all distinct selected revisions before release. Prefer a method that retains the others' approvals. With the same solved set prefer the fewest proof attempts, then lower median time. Measure whether reusing counterexamples removes at least one quarter of Sample's proof attempts without losing approvals. Compare Probes against Replay on the same criterion. If neither additional method meets this criterion, require a coverage gain or a p95 improvement of at least one quarter before adding it.

A negative result can be incomplete. An induction failure, skipped order, search cap, proof timeout or missing solver never justifies claiming impossibility. Actual compiler proofs and native agreement do not measure whether a language model understands a request. A follow-up should test new tasks with wider input domains and independently constructed conventional tooling.
