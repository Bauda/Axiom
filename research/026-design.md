# 026 · Which parts of the old behavior can be kept?

**15 December 2026 · Development diagnostic.** [Original selection study](020-results.md) · [Task material](020-public.json) · [Existing search](../axiom/guard_search.py)

All 63 incorrect, well-formed selections in the primary arm of 020 broke old behavior. Only 15 of 40 requests had any acceptable choice. Recovering a better first answer matters more than training a selector to identify a missing one.

## Hypothesis

Near a demonstrated failure, the old policy often has the right action in the wrong region of its input space. Ask which already reachable decision could have changed the first wrong result, including an earlier silent state update. Add a narrow exception to its guard. Consider tests on event tags, flags, old boundary expressions and comparisons between values, including conjunctions. Prefer edits that explain a change at the failure itself, preserve unrelated commands, use relevant pieces of the request and do not make arbitrary extra distinctions at the example's exact values.

The existing approach ranks mostly by local program edits. Smaller textual changes may have a wide impact. Conversely, minimizing only the changed volume can turn a single example into an equality test. Test the combination and separate the contributions of search vocabulary and ranking.

[Qlose](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/07/cav16.pdf) considers syntactic and semantic repair distances. [Angelix](https://www.comp.nus.edu.sg/~abhik/pdf/ICSE16-angelix.pdf) infers expression values along test paths. [Precise Condition Synthesis](https://arxiv.org/abs/1608.07754) uses contextual information in selecting predicates. Here we can exploit the limited shape of a state transition, explicit command fields, immutable snapshots and independent full-state checks. A small affected region supplies a preference only. The language still requires the ordinary proofs.

## Decision rule

Calibrate on the known 020 tasks. Expose only the old flow, prose request and public histories to the proposed search. Freeze the resulting choices before grading in a separate process. Check all changed state and outputs with the existing independent transition oracle. Hold menu length at six and require the publication verifier when evaluating the chosen code. Include compiler search cost, failures and empty menus. Compare the number of tasks with a correct first choice and with any correct choice. Inspect losses relative to the old ranking.

Require at least double the original five first choices, coverage of at least 24 of 40 tasks and no increase in invalid menus before advancing to new tasks. Preserve a diagnostic comparison with an unspecialized edit search and the old heuristic. Report runtime and the incremental cost of each ablation. If the combination fails, distinguish expressiveness from ranking using a larger offline search. No outcome here can establish generalization. A subsequent comparison must use different applications and include ordinary edits with location feedback.
