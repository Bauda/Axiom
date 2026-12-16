# 029 · Conditions in neighboring rules improved first choices

**16 December 2026 · Development diagnostic** · [Design](029-design.md) · [Earlier search](026-results.md) · [Grades](029-search.csv) · [Mechanism](../axiom/guard_path.py)

On the same 40 public changes, the compiler placed a correct answer first on **26**, up from 18. It offered a correct answer somewhere in the first six on **38**, up from 34. No model selected answers in this experiment. Each first choice was evaluated even if another option would have passed.

## What we added

If a decision tests `P and Q` and the example needs the action to apply where only P holds, prefer retaining P in the exception. When disabling `P or Q`, preserve the other reason for taking the action. Consider flags that select the neighboring action. Check whether an event tag is already forced on the relevant path with the decision in its original state. A solver proof can remove a redundant condition from search. This query has no authority to publish changes.

For instance, a rewind must preserve a saved lower limit. Originally the protection fired on a value below the saved checkpoint or above the current sequence. A single flag test would have made both changes legal. Retaining the other branch keeps the lower limit in force. In the example of a discarded message, the next rule checks whether the message was open. Reusing the flag correctly preserves the behavior of active messages.

A final variant also rewards cut points on existing and named fields, ordinal positions and distances from existing increments. When both sides of a comparison are named and equal in the example, try changing its inclusive boundary. This produces the short guard in the [expiry exercise](../examples/flows/README.md#repair-an-expiry-rule).

## Comparison

| Search | First | Any | Options | Solver queries | Query seconds | Total seconds | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Local edits | 3 | 9 | 189 | 3,264 | 8.185 | 11.846 | 307 | 428 |
| 020 | 5 | 15 | 198 | 3,686 | 9.172 | 13.243 | 320 | 497 |
| Exceptions by size | 1 | 13 | 228 | 3,190 | 8.033 | 12.517 | 294 | 481 |
| 026 contextual ranking | 18 | 34 | 233 | 3,313 | 8.589 | 13.244 | 297 | 538 |
| Add path facts | 25 | 35 | 239 | 3,422 | 8.946 | 13.703 | 297 | 646 |
| Add numeric boundaries | 26 | 38 | 238 | 3,428 | 9.140 | 13.981 | 304 | 643 |

The first four controls reproduced all 848 ordered option records from 026. Across all six conditions 1,325 options were checked. The Linux grader compiled 671 unique task and candidate pairs, including the original proposals. Every option passed independent full verification and example replay. This checks safety and the supplied examples. Full transition behavior was scored separately. All 40 final menus were nonempty. One reached the 24-check bound and 39 reached six choices.

Adding path facts alone improved first-choice accuracy over 026 by 17.5 percentage points [5.0, 32.5]. The combined ordering gained eight first choices and lost none, **+20.0 [7.5, 35.0]**. Coverage gained five tasks and lost one, **+10.0 [−2.5, 22.5]**. The paired 95% intervals resample all four changes from each of ten applications together. They cannot establish generalization after repeated development on the same applications.

For the combined ordering, first-choice regressions on previously correct transitions fell from 1,204 to 534, and missed changes fell from 437 to 322. The 026 numbers exclude the transitions of one empty menu. That request still counts as a failure. The total measured search time increased 5.6% over 026. Query time is included. Timings are one interleaved Windows pass, with production verification and native grading measured separately from proposal generation. See the [earlier diagnostic](026-results.md) for counting rules.

**Losses.** On `carton_3` the example says the cap applies even if the current weight is zero. Several candidates added that incidental weight condition. The correct answer previously ranked fourth and fell outside the six choices. In `seats_4` the intended guard needed four facts including a nonempty party and a command tag. The search tries at most three conjuncts. Compared with the path-only ordering, numeric boundaries gained first choices on `practice_1` and `seats_2` and lost one on `credits_3`. Changing the named comparison directly missed both a trusted exception and the zero case.

The combined ordering passed the adoption rule. Regenerate existing menus. Check the first proposal, inspect contrast cases and consider additional tests for conditions the examples leave open. The next comparison needs new applications and equally informed ordinary coding controls.

## Transfer to the larger service examples

We also reran both searches on the ten [019 calibration requests](019-policy.md). **This comparison reversed direction.** On the key-value and alert services the earlier search ranked 7 of 10 correct repairs first and covered all 10. The new one ranked 5 first and covered 6. It lost the wildcard, retry of an expired value, attempt limit and acknowledgment cases. The new menus contained 60 options and lacked a distinguishing concrete history for 75 of 150 pairs. The old search had 46 options and 37 unresolved pairs of 99. [Per-request results](029-services.csv) give the one-based correct position or zero if absent. The order hash is SHA-256 of concatenated lowercase option identities.

On these services the region filter produced exactly the same ordered options as full verification with the new ranking. It used 1,228 solver queries compared with 6,558. The measured search times were 21.62 and 59.78 seconds. These secondary timings were taken during other development checks. Use the paired public study for comparative estimates.

The compiler exposes the previous search through `axc flow suggest FILE EXAMPLES --local -o MENU`. Try it when a large rule needs a small substitution. The menu records which algorithm to regenerate before saving. For replication on Linux, run `python3 -m bench.policy_lab --paths --full --ablate` and `python3 -m bench.policy_lab --full`. A further study should test whether reserving places for simple edits can increase coverage without adding unnecessary options.

## Reproduce

Use the [026 two-process procedure](026-results.md#limitations-and-reproduction) and specify `--methods plain current shape narrow paths ground`. The prototype used dev17 with the path patch. The complete proposal digest was `7b5c16deb34d02bbe78a3f140fe2a3b856ca21bc2aa30942da7aef281ddcbeea`, including timings. To audit the comparison against the 026 ranking, run

```sh
python -m bench.repair_study report research/029-search.csv --reference narrow
```
