# 031 · When review undoes a repair

**16 December 2026 · Development result.** [Frozen protocol](031-design.md) · [Study implementation](https://github.com/Bauda/Axiom/tree/93466ba4fa579dadc753b27d5f507ecdac1a7bf2) · [Attempts](031-attempts.csv) · [All candidates](031-capacity.csv)

On 40 new changes to ten state machines, Qwen3 4B passed 16 of 120 attempts reviewing the compiler's ranked suggestions. With Python and the affected labels it passed 19. The primary difference was **−2.50 percentage points [−13.33, +7.50]**. The first suggestion alone solved 15 of 40 tasks. Asking the model to review it **lost 43 correct decisions and gained 14** across three seeds.

Keep the first suggestion visible for inspection. Reject model review as the default decision. Automatically applying the first choice would also be unsafe. On 24 tasks it passed the public examples and proof while failing the required behavior. One task had no suggestion.

## Comparison

All 720 requests finished with meters intact. Grades include 240 replays, one of each Python expression through Axiom and one of each ranked choice through ordinary Python. Each view has 120 attempts. Cases start from the original application. The sealed judge checks every valid state and event including unreported fields. No attempt used a second try. These are author-designed development tasks.

| View | Pass | By seed | Editing | Schedule | Catalog | Data | Play | Regressed | Missed |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Axiom ranked | 16 | 6 / 5 / 5 | 4 | 3 | 0 | 9 | 0 | 68 | 75 |
| Python ranked replay | 16 | 6 / 5 / 5 | 4 | 3 | 0 | 9 | 0 | 68 | 75 |
| Python located | 19 | 4 / 9 / 6 | 7 | 0 | 0 | 7 | 5 | 76 | 59 |
| Axiom direct replay | 17 | 3 / 9 / 5 | 7 | 0 | 0 | 7 | 3 | 53 | 45 |
| Rust located | 19 | 7 / 5 / 7 | 8 | 1 | 0 | 6 | 4 | 72 | 65 |
| Marv located | 11 | 4 / 3 / 4 | 5 | 0 | 0 | 5 | 1 | 57 | 50 |
| Axiom shuffled | 37 | 11 / 12 / 14 | 7 | 14 | 3 | 4 | 9 | 61 | 60 |
| Axiom quick | 6 | 1 / 1 / 4 | 0 | 1 | 0 | 5 | 0 | 74 | 89 |

Seeds are 310319, 310331 and 310337. Each family has 24 attempts. The last two columns count attempts with at least one regression or missed change in a completed behavior table. They can overlap. A failed build never enters those columns. Ranked review regressed 3,481 previously correct transitions and missed 2,253 changes. Located Python regressed 9,546 and missed 2,387. The ranking and Python replay matched on every selection, regression count, missed count and outcome. This result gives no evidence that the Axiom execution language improved success.

Use 10,000 paired bootstrap draws of ten applications with all three attempts and all four changes kept together. Intervals are two-sided 95% percentile intervals. Axiom ranked had a higher average than located Python on two applications and lower on three. Resampling within the five families gave −2.50 [−9.17, +4.17]. Exploratory differences for ranked review were −2.50 [−12.50, +7.50] against Rust, +4.17 [−1.67, +10.83] against Marv, −17.50 [−33.35, −1.67] against shuffled review and +8.33 [+2.50, +14.17] against quick. There are only two applications per family and no adjustment for multiple secondary comparisons.

The 960 views yielded 141 passes, 710 wrong results, 43 formatting failures, 35 length stops, 27 failed verification attempts, two Rust crashes, one Rust compile error and one mixed-channel reply. Of the 27 verification failures in the direct replay, 13 violated invariants, eight made a rule vacuous and six risked overflow. Both losses of otherwise passing Python edits involved taking an absolute value after unsigned subtraction in the scorekeeper. The intermediate can be negative even though the final distance is positive. Do not remove the subtraction check.

## What the choices contained

All 232 suggestions were separately built and tested after capture. Exactly 25 tasks had a correct option. The previous [26 first and 38 covered](029-results.md) on the older development set dropped to **15 first and 25 covered** here. This change in task set prevents a direct comparison. The expected number solved by choosing uniformly was 4.25 per 40, counting no choice as a loss. The actual first-only score of 15 needed 49.90 stage seconds including preparation and testing. This is 3.33 seconds per pass and zero model tokens. An exploratory paired comparison to located Python gives +21.67 pp [0.00, +43.33]. Repetition of the same first choices adds no independent samples.

Against that first-only rule the prespecified ranked model comparison came to **−24.17 pp [−46.67, −1.67]**. Restricting to the 39 nonempty menus gave −24.79 [−46.67, −1.80]. Shuffled review lost 20 decisions and gained 12, for −6.67 [−29.17, +15.83] overall. Quick lost all 45 and gained six, for −32.50 [−50.83, −13.33]. None met the adoption criterion.

### Where the model looked

This is a post hoc diagnostic. Convert every selected compiler index back to the position the model saw. Count the correct positions once per task, the selections once per seed. The 39 menus include one with four items. The remaining task used the fallback editor.

| Display order or selection | 1 | 2 | 3 | 4 | 5 | 6 | None |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Correct in ranked, 39 tasks | 15 | 6 | 3 | 0 | 0 | 1 | 14 |
| Ranked picks, 117 reviews | 6 | 6 | 53 | 20 | 23 | 5 | 4 |
| Quick picks, 117 reviews | 0 | 9 | 52 | 31 | 19 | 6 | 0 |
| Correct in shuffled, 39 tasks | 1 | 4 | 9 | 4 | 3 | 4 | 14 |
| Shuffled picks, 117 reviews | 0 | 1 | 63 | 21 | 27 | 1 | 4 |

For the two rows about correct positions, the last column means no correct candidate existed. The same displayed slot often attracted a vote even when the candidate changed. The single frozen shuffle happened to put nine answers in the third position. The ranked presentation put three there.

As a check, on the 38 six-option tasks take a random displayed response from another application, keeping arm and seed fixed. Average over all eligible donors including abstentions. This control breaks task matching while preserving preferences for displayed numbers. Out of 114 attempts each, its expected scores are 6.92 ranked, 16.50 shuffled and 5.22 quick. Actual scores were 16, 34 and 6. Uniform choice expects 12. Position preference alone leaves some of the difference unexplained. Order and recommendation text changed together. Neither a causal estimate of token bias nor a general preference for a particular digit follows from these counts.

[Zheng et al.](https://arxiv.org/abs/2309.03882) study option identifiers and permuted contents. [Zhao et al.](https://proceedings.mlr.press/v139/zhao21c.html) use uninformative inputs to estimate response preferences. A next test should hold the recommendation fixed, vary labels separately from order and compare with leaving the first edit alone. More importantly, selecting all ten overlooked correct edits would still leave substantial errors. Improving the set of available edits and asking which behaviors should change may be more useful than debating labels.

## Cost and time

| View | Input | Generated | Tokens/pass | Seconds/pass | Median / p95 | Passing median | Mean with failures at 90 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Axiom ranked | 92,136 | 63,089 | 9,702 | 54.20 | 7.13 / 8.19 | 7.17 | 78.94 |
| Python ranked replay | 92,136 | 63,089 | 9,702 | 48.01 | 6.29 / 6.99 | 6.27 | 78.83 |
| Python located | 71,133 | 65,542 | 7,193 | 39.15 | 6.07 / 6.43 | 6.12 | 76.72 |
| Axiom direct replay | 71,133 | 65,542 | 8,040 | 45.86 | 6.45 / 6.84 | 6.54 | 78.18 |
| Rust located | 76,305 | 64,924 | 7,433 | 51.78 | 8.24 / 8.57 | 8.21 | 77.05 |
| Marv located | 87,633 | 67,060 | 14,063 | 72.15 | 6.44 / 8.65 | 6.43 | 82.34 |
| Axiom shuffled | 86,520 | 62,590 | 4,030 | 23.21 | 7.09 / 8.05 | 7.06 | 64.44 |
| Axiom quick | 92,616 | 258 | 15,479 | 31.44 | 1.53 / 2.33 | 1.60 | 85.58 |

Times are per attempt unless marked per pass. Charge every failure. Each attempt includes fresh assistance, model time including reasoning where enabled and isolated grading. Axiom ranked took 47.10 preparation, 716.00 model and 104.18 grading seconds in total, including 68.12 solver seconds. Python located took 5.97, 733.05 and 4.75 respectively, including 4.84 seconds for the shared location proof. As in the protocol, replay rows charge the same model calls. Never sum them again for total resource use. This developmental run used a shared workstation. Treat the grade times as descriptive.

Ranked review cost **1.35× the tokens and 1.38× the time per pass** of located Python. At least one application resample has no successes in an arm. The registered estimator therefore leaves both interval endpoints undefined. Stratifying within family gives [0.74, 2.11] and [0.75, 2.18]. Missing costs include authoring, rendering, worker startup, logging, cross-host transport, independent oracle preparation and labor.

Across the 720 distinct requests the bounded Vulkan worker recorded 506,343 input and 323,463 generated tokens, zero cached. It spent 3,677.19 seconds on requests in one 3,694.16 second session with 5.87 seconds of startup. A separate greeting used 19 input and two output tokens. Peak server working set was 2.85 GiB. The GPU board meter covered 3,694.44 seconds with 7,255 samples and recorded 212.57 Wh. It includes other graphics load, excludes CPU work and has no idle subtraction. Incremental wall energy, money and human time are unknown. No hosted calls were used.

## Reproduce

From the repository root with the evaluation dependencies installed, run

```sh
python -m eval.trial --study review compare research/031-attempts.csv
python -m eval.review.capacity research/031-attempts.csv research/031-capacity.csv
python -m eval.session_report research/031-attempts.csv
python -m bench.positions
```

These reconstruct the comparisons, counts and distinct token totals. Device and worker readings above derive from the private session log. Use the [frozen protocol](031-design.md#admission-and-reproduction) for new generations and native regrading. There is no frontier arm, locked test set or independent curator in this study.
