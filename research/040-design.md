# 040 · Can a cheap witness resolve expensive rule checks?

**16 December 2026 · Development protocol.** [Observed timeout](039-results.md) · [Earlier concrete evidence for filters](023-design.md)

An alert rule tests a dynamic bit in a selection mask. The service comparison in 039 stopped once during an independent verification. Checking the original and eleven distinct proposals for that case three more times on Linux produced a second timeout. The expensive calls were satisfiability queries for rules 5 through 7 (zero-based). They have to find an event and invariant rows that take the rule. They involve conversions between unbounded integers and bit vectors.

## Mechanism

Use a small set of values for the operands crossing into a bit vector. Keep the arithmetic and word width. First try replacing those conversions with a lookup over the integers 0 through 3. Check any proposed model against the **entire original query**. A model that passes establishes an existential fact. A failed search, a timeout or an unsatisfied original formula gives no answer. Fall back to the full solver within the remaining original deadline. Do not accelerate any universal safety obligation with this mechanism.

The closest precedent is Brummayer and Biere's [effective bit-width approach](https://fmv.jku.at/papers/BrummayerBiere-EUROCAST09.pdf). Our opportunity is localized to the values used in mixed arithmetic. A large key, timestamp or counter elsewhere may remain unrestricted. We can also use this check on feasibility inside the partial search filter. Preserve the final independent safety proof and ordinary build policy.

A five-program pilot used each method twice with a 1,600 ms budget. The direct solver completed 9 of 10 with median 590 ms. Adding a simple range did 10 with 383 ms. Explicit lookup for 0–1, 0–3 and a seven-entry table with high bits all did 10 with 330, 320 and 350 ms respectively. An exploratory unconstrained one-bit guess with model replay also did 10 at 314 ms. Each lookup method produced 88 valid witnesses in 88 relevant queries. This is exploratory tuning and the order was fixed.

## Prospective test

Compare the existing direct solver, adding a small range, and explicit substitution with four values. Limit either preliminary search to 75 ms and at most one quarter of the remaining budget. Include all the overhead of specialization and exact replay. The full method stays available as the control.

- Use the original alert program and the 11 different `duplicate` edits from 039. Repeat all 12 six times per method, with 1,600 ms per complete proof. No public generation or proof can borrow a prior result.
- Add twelve sets of generated selectors with seeds 400710 through 400721. For each, include a valid ordinary selector, one requiring high values, a vacuous branch, an out-of-range shift and a false postcondition. Require known status, error class and a replay for non-vacuous failures. Include a large unrelated value in each. Check the intended successes or failures separately on concrete examples. Use 1,600 ms per complete proof here too.
- Shuffle cases with seed 400733 and rotate method order, using all six permutations. Run on Linux under WSL2 and on Windows separately. Local inference may be concurrent during these development checks. Keep every unknown and failure. Record budgets, exact fallbacks, successful witnesses, solver calls, statuses, code, median, p95 and total time. Inspect changed conclusions. Compare timings by pairing all repeats within each source then resampling sources 10,000 times at seed 400739. Use the ratio of summed times including deadlines charged for timeouts.
- Adopt the lookup if it has no incorrect decisions, resolves at least as many complete proofs as each control in each set and host, and reduces total time on the alert group by at least 20% against direct on both hosts with each upper 95% endpoint below 1. Require that it beats a simple bound on observed alert totals and stays within 1.25× direct time on generated tasks. Otherwise keep direct unless a corrected method passes a new protocol.

Check that menus still match the 20 service orders from 039 and that regional screening agrees with full proof search. Keep this change away from ordinary scalar proofs, eligibility decisions and native optimizations.
