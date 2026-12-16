# 057 · What should a reviewer see after a successful proof?

**16 December 2026** · Retrospective development protocol · [Cold repairs](054-results.md) · [Earlier guidance](011-results.md)

On new exercises in 054, the guided interfaces produced 15 wrong commits. All mentioned all inputs. Nine regressed some previously correct behavior. A model can fix everything that needed changing and still damage something else, or preserve every correct result and leave a small but important part of the change unfinished.

Test whether a six-example display could have shown a concrete problem. This question is about **exposure**, not whether a model or a person would notice it. [DiffTGen](https://cs.brown.edu/people/qxin/papers/testgen_issta17.pdf) looks for tests distinguishing a patch from the original. [User interaction for programming by example](https://www.microsoft.com/en-us/research/publication/user-interaction-models-disambiguation-programming-example/) studies resolving ambiguous behavior. Here both the original and the revised program can be wrong, even on inputs where they agree. Selecting changes alone could systematically hide a missing fix.

## Information boundary

Use the original 33 committed definitions from 054, keeping 20 tasks, fresh and repeated exercises, and interfaces identifiable in the aggregates. These are known projects and aggregate outcomes. Do not retry or repair an answer. Verify the original receipt chain in the frozen checkout. Give the selector only the committed scalar definition and its initial checked predecessor. It receives no request text, expected output, diagnostics, private traces, reference solution or grading table. Fix and seal the chosen inputs, old outputs and new outputs for all selectors before comparing any of them to the task formulas. Preserve the private programs and selected rows outside the repository. Publish only per-attempt counts, timings and display sizes.

Use at most six distinct legal inputs per display, with a second score for its first three. If the valid domain is smaller, use all available rows. Construct a common unlabeled pool of up to 256 legal inputs using type extrema, small signed magnitudes, literals and their neighbors, coordinated arguments, single-axis variation and seeded samples. Replay both programs for the pool. Cap input, expression and search work. Do not equate an empty sample with a proof of equality.

## Policies

* **Corners** uses simple small and extreme combinations in a fixed order.
* **Uniform** uses six random distinct legal inputs from the whole finite product with a fixed seed. Also estimate expected detection under this policy by exact sampling without replacement from the full table of each recorded solution, as a diagnostic only.
* **Spread** greedily covers new argument categories and pairwise orderings, independent of the two answers.
* **Changes** takes differing outputs first, then fills from the rest. Use the same input coverage rule.
* **Contrast** is primary. Favor a changed and an unchanged example when both exist, then cover distinct result directions, output categories, input categories and pairwise orderings. Prefer simple inputs on ties.
* **Neighbors** starts with the endpoints of a nearby transition between agreement and disagreement or opposite directions of change, if available. Fill by the same contrast rule.

An error is **visible** if a displayed result differs from the intended result. Mark a visible regression when the original had the right result and the new version does not. Mark a visible miss when both are wrong. Report both flags independently. Count an incorrect solution once in total detection even if every displayed result is wrong. Keep all owners' accepted commits as a check for false alarms. Verify every observation against the original interpreter and all original complete-domain verdicts.

## Decision

The primary comparison is Contrast minus Spread on the **15 incorrect guided commits on the 12 new requests**. Use both guide interfaces and retain attempts together by task. Give a paired 95% percentile interval for the percentage-point difference from 10,000 resamples of represented tasks with seed 571013. Report the other policies, installation histories, the six- and three-example budgets, regression and miss exposure, the full 33-commit tally, median and p95 timings and serialized size.

Advance a display to a fresh trial only if it exposes a discrepancy on at least 12 of these 15 errors in the first six examples, covers both kinds of error across the sample, needs at most 512 bytes per display on these tasks, and p95 selection time is under 100 ms. Prefer a simple input-only selector if it is within one detected error of the best qualifying result, otherwise the best qualifying selector. Break ties in the order Corners, Uniform, Spread, Changes, Contrast, Neighbors. Use the deterministic Uniform draw for this decision. If no policy qualifies, retain the previous guide and investigate the missing evidence. The best diagnostic on these old commits is a candidate for another test. No new model result or statistical advantage follows from it.
