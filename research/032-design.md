# 032 · When identical examples hide a useful contract

**16 December 2026 · Compiler development protocol**

A module may contain two functions that compute the same result. One guarantees only a range, the other states the exact relation. A client may require the latter guarantee. Collapsing choices by output on test inputs can remove the only function that proves a caller correct. Even adding every possible input may never separate these two implementations.

Consider a conversion that returns `x + 1` for `x < 100`. A promise of at most 100 permits a hypothetical zero for input 5. The real output is 6. The ordinary verifier already distinguishes a replayed failure from an abstract counterexample. Can we use this distinction to recover useful components within a small search budget?

## Mechanism to test

The owner chooses a single missing binding and its fixed contract. Enumerate type-correct compositions of the existing pure library in order of increasing calls. A term can be a parameter, a nullary API call or an application of an API to earlier terms. Compile proposals to ordinary module calls. Include no new arithmetic in the target. Exclude its callers from the search. Require a defined and inhabited input domain, no two distinct legal results for an admitted input, and a fresh proof of the complete filled module before returning any result.

Begin with concrete inputs chosen without reference to a solution. Discard expressions that fail to execute on a sample. Try one representative for each type and observed output vector. If an attempted proof fails concretely, replay and add that input. If it instead fails under a hypothetical legal call result, compare the abstract trace with actual execution. Find the first interface that permits the divergence. Preserve structural distinctions for expressions involving that interface, while continuing to merge unrelated terms. These refinements guide search only.

Closest mechanisms include [SyPet](https://www.cs.utexas.edu/~isil/sypet-popl17.pdf) for component construction, [Synquid](https://cseweb.ucsd.edu/~npolikarpova/publications/pldi16.pdf) for synthesis with refinements and [COGS](https://steuwer.info/files/publications/2026/FMCAD-2026.pdf) for observational equivalence refined by counterexamples. Here the question is what to do when additional concrete input-output examples cannot distinguish modular proof obligations. No claim of priority.

## Compare

* Keep every distinct typed tree, with the same samples, concrete refinements and resource caps.
* Merge by observations alone with concrete counterexample refinement.
* Order the APIs with syntactically exact result equations first, then merge by observations and refine on concrete failures.
* Add the targeted distinction for abstract traces. Also measure a version that makes every distinction up front for APIs lacking an obvious equation.
* Run the existing unconstrained scalar solver separately. This control can address the functional relation without using the component library. Report the scope difference.

Use a development set with ordinary composition, multiple arguments, restricted domains, weak and strong summaries for the same behavior, abstract failures at intermediate steps and distractions with the same types. Include solutions that require several calls and cases that neither 032 nor the scalar solver should accept. Fix the data and common resource budgets before the comparison. Check new candidates against independent answers on small complete domains, with external native execution. Mutate outputs and contracts. Keep refutations, unresolved obligations, exhausted searches and unknowns distinct.

Adopt the additional refinement only if it recovers correct compositions over the simple observational method without losing ordinary cases or yielding any wrong acceptance. Prefer a simpler static policy if it matches coverage at lower cost. Report per-task outcomes, candidate work and timing, including failures. Do not equate solving fully specified tasks with understanding an English request.

## Fixed development matrix

Use [these twelve computations](../bench/assembly_cases.py). Each sits between library components and an outer caller with the same contract. The starting goal and caller stay fixed under four library substitutions.

1. The plain catalog contains the intended building blocks.
2. The restricted catalog adds an earlier implementation of one component with the value 13 removed from its first parameter's domain. A different argument order can sometimes make it usable.
3. The partial catalog adds an earlier implementation of the same operation that promises only its return type.
4. The crowded catalog adds the partial alternative and eight other utilities with broad guarantees.

The target relations are all explicit equations. This favors the simple equation-first ordering. Test it directly. The initial comparison contains 48 module tasks and 12 distinct unrestricted scalar controls. Count the twelve underlying calculations as clusters. Report development counts and a paired resampling interval by calculation with 10,000 resamples at seed 320411. Results on engineered duplicates do not estimate the prevalence of such failures.

Allow five calls before common subexpression sharing, arity at most three, 24,576 examined applications, 65,536 concrete component evaluations, 24 probe inputs, 48 proof attempts and a cooperative six-second timeout per search. Limit component worst-case expansion to 2,048 routine visits. Include checks of the component library, uniqueness and the filled module. Shuffle the 252 jobs with seed 320403. Run the search on Windows and independently validate each distinct resulting module in a separate Linux process. Exclude native grading from solver times. Test identity bypass, underconstrained answers, impossible outputs, invalid domains, unsound callees, incorrect callers and timeouts separately. Use the same limits in all five component strategies. A scalar result has no library restriction or caller verification charge.
