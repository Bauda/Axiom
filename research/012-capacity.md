# 012 · Limited headroom for merging existing answers

**15 December 2026 · Retrospective upper bounds.** [Calculation](../eval/capacity.py) · [Per-task counts](012-capacity.csv) · [Original experiment and limitations](008-results.md)

Can two incomplete changes supply complementary correct behavior? Before asking a model to make a new decision, bound the benefit if every decision were made perfectly. Use the 120 intact full Python answers from the incomplete 008 study, translated with the Axiom function editor from [90ed836](https://github.com/Bauda/Axiom/tree/90ed8362ce9597c35fd0f910485ecef27e840c19). Reject unverified candidates. For each task replay the verified bodies on the same public development inputs. Compare success capacity on these finite examples. This deliberately uses reference outputs for a retrospective impossibility check. No candidate is emitted or selected. Every row is ineligible for empirical scoring.

## Proposed experiment and rejection test

A selection algorithm can ask a question where two implementations disagree, as in [S*](https://arxiv.org/abs/2502.14382). Another option is to combine correct subprograms with guards, as in [divide-and-conquer enumerative synthesis](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/07/tacas2017.pdf). Inspired by [semantic conflict checks for three-way merges](https://doi.org/10.1145/3276535), consider grouping inputs by the relation between the baseline and proposals. Require a consistent choice of program in each group. This aims to let one question resolve an entire class of inputs.

Start with a single bounded-reasoning answer. Then add the greedy answer, then the sampled non-reasoning answer. Each column counts tasks where a perfect selector could satisfy all 124,228 development inputs across the suite, considered task by task.

| Proposals | One whole program | Equality classes | Equality and direction | Per-input choices |
| --- | ---: | ---: | ---: | ---: |
| Reasoning | 24 | 24 | 24 | 24 |
| Reasoning + greedy | 26 | 26 | 27 | 31 |
| All three | 27 | 27 | 27 | 31 |

For every input, form the vector of the previous result and all admitted answers. Partition by equalities among vector entries. For example, when the first proposal retains the old result and the second changes it, group those inputs together. The stricter partition also distinguishes whether each change raises or lowers the result. For each group, intersect the indices of correct answers on all its inputs. Any empty intersection rules out the strategy. Where proposals agree their shared behavior is fixed. Elsewhere allow the old answer too. The last column still preserves shared behavior but lifts the one-choice-per-group restriction. It gives an optimistic ceiling without a realizable selector or a bound on code size.

Only the two-proposal direction split adds a task over whole-program selection, on `retention`. On all three proposals neither partition adds anything. Even arbitrarily detailed splits leave nine tasks uncovered under the shared-output rule. That is poor leverage for a new compiler mechanism. Defer this strategy. Work instead on expanding the set of behaviors the model can express, especially changes to an existing calculation before it is evaluated. A new task set is required to assess any subsequent improvement.

Recompute the counts with `python -m eval.capacity research/012-capacity.csv`. The optional `--replay TRIAL` recreates a new CSV using a private 008-style run with all three full-function arms. Raw model replies are excluded. This calculation has no paid calls, new model requests, time comparison or inference about unseen tasks.
