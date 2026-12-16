# 051 · Find a rare result before fitting library settings

**16 December 2026 · Compiler development protocol.** [Original migration study](046-results.md) · [Current behavior](../spec/modules.md#infer-new-settings)

The `duty` rule in 046 accepts a one-hour interval in a 32-bit domain. Bisection starts with two legal inputs that give different results. Its first 24 retained inputs were all negative. The fitted program could keep proposing new false positives, and the next disagreeing input need never land inside the intended window. Quantification solved the problem but left other tasks unresolved on one host. A general-purpose solver can also be asked a much smaller question about **only the old program**.

The [syntax-guided synthesis framework](https://www.microsoft.com/en-us/research/wp-content/uploads/2013/05/fmcad13.pdf) studies finding a program inside a prescribed grammar. [Feldt and Dobslaw](https://arxiv.org/abs/1905.11198) study seeking small input changes with large output changes. [Automated black-box boundary value detection](https://pmc.ncbi.nlm.nih.gov/articles/PMC10702978/) develops a related testing approach. Here we have the exact old code and its verified input domain. We will compare two ways to obtain extra examples for API migration. We claim no priority for searching for boundaries or counterexamples.

## Alternatives

Keep the [046 grants and final proofs](046-design.md), positional permutations, at most 24 observations retained at once, 48 proposals, 256 extra concrete probes and a twelve-second cooperative migration budget. Retain the fit query limit of 750 ms. Scalar inputs and outputs, terms and contracts use the existing language. All observations must be legal and independently executed. The benchmark will supply the original document only. Reference adapters, external calculations and test tables are never inputs to search.

* **Boundary** uses the previous fitting method with numeric bisection. **Quantified** asks for settings satisfying a universal condition over the admitted domain. **Edges** mines settings explicitly with bisection. All three are unchanged controls.
* **Fallback** tries boundary fitting first and starts quantification if it exhausts examples or call shapes with proposal budget remaining. Retain the wall budget, all failed work and the remaining proposal count. A quantified query starts with fresh initial samples. Report any restarted work. This tests whether it suffices to chain two reliable algorithms.
* **Missing** uses one additional query when every initial result is the same. Ask for a legal old input whose result is different. Replay it and, for two arguments, try the legal points that replace one coordinate of an existing input. Then use ordinary bisection and fitting. No query is needed when two outputs already occur.
* **Adjacent** asks directly for legal x and y differing by one on a numeric coordinate with identical other inputs and unequal old results. For each numeric axis, seek up to two such pairs with distinct *ordered output pairs*. Replay both sides. Fit the resulting observations without bisection. No query success is assumed. The solver may also encounter functions that change on every input, where two such pairs need not be informative.

Extra queries on the old program have a 250 ms limit each. A failed or inconclusive probe must never weaken an obligation or stop normal fitting while budget remains. No external oracle and no inference at search time. Stop on any wrong answer, invalid scope, stale snapshot, disagreement in replay, partial file or inconsistent proof.

## Test

Write and publish 24 new development projects before any search on them. Eight should have sparse Boolean results, eight should return integers including nontrivial plateaus and scale conversions, and eight should have two old inputs. Include both Boolean and numeric source arguments, signed inputs, holes in the legal domain, derived constants, weak postconditions and controls without a rare result. Use two different library orderings for each and the same independent verification of every published adapter and both clients as 046. Check the original and every distinct proposed solution using all legal byte combinations, other small finite domains in full and otherwise boundary samples with at least 4,096 deterministic draws before deduplication. Recheck all old 046 projects separately with the selected method.

Interleave methods in a random order with seed 510607. Collect on Windows and Linux under WSL2. Compare quality in percentage points, paired ratios for total elapsed time and proposals, retained witnesses, old calls and solver work including exploratory queries. Count two layouts within each project using 10,000 paired project bootstrap resamples at 95% with seed 510611. List each lost project and whether changing the library order mattered.

## Decision

Predict that asking directly for changing neighbors will solve sparse windows on which ordinary probing takes no steps. Primary comparison is adjacent against boundary. Require an increase of at least five observed points with a positive lower bound for a quality claim. Compare with missing, quantified, fallback and edges regardless of the result. For integration require at least 90% on each host and no lost previously successful 046 boundary result. To replace a control with equal or higher quality, require at least 25% less total time or at least 30% fewer full proposals without increasing time by more than 20% on both hosts. Favor the simpler method if tied. A win at finding constants in these projects would be evidence about the compiler. Model capability requires a separate study.

## Programs frozen before search

The [24 projects](../bench/window_cases.py) include new windows as short as a single tick. The `badge` domain has an illegal interval. The `archive` inputs are near the signed minimum. `alignment` and `batching` each cover all 65,536 byte pairs. The `drift` rule uses every integer between −500 and 500 inclusive. In total there are 203,481 distinct project and input pairs per layout. Before search both systems verified the old and reference graphs in both layouts and compared the two endpoints. Their results matched the independent formulas over all these inputs in the reversed layout.

The ordered 48 pairs of original and reference snapshots have digest `d65969c6aca8e86f4edea8e84a4dcb65925a2de13d2f040de9ee7b5b56b4788b` under `051-admission`. As in 046, the search receives only the original document and the owner's selected namespaces.
