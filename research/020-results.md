# 020 · A choice among six often excluded the right answer

**15 December 2026 · Qwen3 4B Q4_K_M** · [Design](020-design.md) · [Frozen source](https://github.com/Bauda/Axiom/tree/077628d61babc7224486f1c64bdefab142833326) · [Attempt data](020-attempts.csv) · [All-option checks](020-capacity.csv)

Qwen chose a correct repair **16 times in 120 attempts** with the compiler's suggestions and contrasting histories. Writing one Python condition without assistance gave **12**. The predeclared paired difference was **+3.33 percentage points [−5.00, +11.67]**. The interval includes a meaningful loss. The fixed-family sensitivity was +3.33 [−2.50, +9.17]. The identical choices executed in Python also passed 16 times. Neither the primary claim nor an Axiom-specific behavioral advantage passed its gate.

The biggest obstacle was upstream. After all answers were sealed and scored, we checked every one of the **198** suggested changes. All 40 tasks had suggestions. Only **15** had even one that could pass. Each of the other 25 was impossible to solve through selection alone. An automatic first choice succeeded on 5 tasks. Uniform random choice would yield 4.15 in expectation. The model's 16/120 amounts to 5.33 per 40, just 0.33 above the deterministic rule. The latter used 50.27 measured stage seconds for all 40 tasks including the checks of its first choices, or 10.05 seconds per pass. The model used 56.58 seconds per pass.

## Outcomes and costs

There were ten applications, four new changes to each base and three seeds. In the table, each row has 120 attempts. Input and output include failures. The output count includes reasoning where enabled. A single completion can be evaluated through two execution paths. Repeated counts across these rows reflect the cost of using that path on its own.

| Execution | Pass | Wrong behavior | Length | Other failures | Input | Output | Total tokens per pass | Stage s per pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Python | 12 | 61 | 35 | 12 | 65,784 | 71,860 | 11,470 | 67.06 |
| Axiom direct | 12 | 32 | 35 | 41 | 65,784 | 71,860 | 11,470 | 68.66 |
| Axiom contrast | 16 | 63 | 24 | 17 | 86,874 | 69,927 | 9,800 | 56.58 |
| Python contrast | 16 | 63 | 24 | 17 | 86,874 | 69,927 | 9,800 | 52.26 |
| Python located | 21 | 87 | 9 | 3 | 67,011 | 64,938 | 6,283 | 35.09 |
| Axiom located | 20 | 67 | 9 | 24 | 67,011 | 64,938 | 6,597 | 38.75 |
| Axiom menu | 8 | 31 | 69 | 12 | 72,042 | 80,764 | 19,101 | 122.47 |
| Python menu | 8 | 31 | 69 | 12 | 72,042 | 80,764 | 19,101 | 118.28 |
| Rust | 10 | 69 | 26 | 15 | 71,700 | 69,667 | 14,137 | 97.24 |
| Axiom light | 9 | 108 | 0 | 3 | 87,354 | 240 | 9,733 | 20.20 |
| Python light | 9 | 108 | 0 | 3 | 87,354 | 240 | 9,733 | 8.82 |

The other failures are 12 formatting errors per direct view, 14 per contrast view with three additional channel rejections, three per located view, 12 per menu view, three per light view and 12 in Rust. Rust also had three crashes. Axiom direct rejected one ill-typed and 28 unverified changes. Axiom located rejected one ill-typed and 20 unverified changes. Across both there were 33 invariant failures, eight vacuous rules and seven possible overflows. The one correct located Python edit rejected by Axiom used multiplication and addition on boolean comparisons to select a threshold. Axiom requires explicit conversions there.

The primary arm's measured charges were 42.02 seconds for cold assistance, 790.64 for requests and 72.55 for grading, including a total of 56.37 seconds of solver time across 24,398 queries. Median successful stage time was 7.20 seconds versus 5.97 for ordinary Python. Charging failed attempts the full 90 seconds gave means of 78.93 versus 81.54 seconds. Primary token and time ratios per pass were 0.854 and 0.844. Some whole-application bootstrap samples contained no successes for an arm. The corresponding ratios have no finite interval. Against Python executing the very same choices, Axiom's time ratio was 1.083 [1.075, 1.090].

## What helped

* **Locate the relevant guards.** Showing only the possible labels raised Python success from 12 to 21, +7.50 points [3.33, 11.67]. Truncations fell from 35 to nine. The extra assistance consumed 6.07 measured seconds across all attempts. Eight of the 21 passes were on tasks with no correct menu entry. The primary arm trailed located Python by 4.17 points [−12.50, 3.33].
* **Contrast the choices.** Keeping the choices but removing the hypothetical histories reduced passes from 16 to eight, a difference of +6.67 points [1.67, 11.67] for showing them. Removing reasoning and using greedy decoding instead yielded nine passes. Only 240 output tokens were needed for the greedy run. It chose the third position on 60 of 117 valid selections. Position frequencies alone cannot establish the cause.
* **Protect existing behavior.** Of the 79 well-formed choices in the primary arm, all 63 wrong answers regressed on at least one transition, totalling 13,649 regressions. Twenty-four also missed required changes. Invariant proofs and satisfaction of the supplied history left substantial room for error. Direct checking ruled out several unsafe edits, but its final success count equaled Python's.

The three rounds yielded 6, 5 and 5 primary passes versus 5, 2 and 5 for Python. The three seeds all use identical task-level choice order. These comparisons use 10,000 paired resamples of the ten applications. The secondary analyses are exploratory and unadjusted for multiplicity. A small public, self-authored one-guard task set cannot measure performance on independent codebases.

## Resources and reproduction

All 720 requests were captured before 1,320 grades. Unique inference used 450,765 input and 357,396 generated tokens, zero cached tokens and 4,033.47 request seconds. Three responses had mixed channels and retained their charges. The Windows Vulkan session lasted 4,051.70 seconds, including 6.38 seconds of startup with a separate 19-input, two-output greeting. Median reported generation speed was 92.05 tokens/s. Peak server working set was 3,058,143,232 bytes. The entire graphics board peaked at 4,750 MiB and averaged 208.54 W across 7,952 samples, integrating to 234.73 Wh. These totals include unrelated board use. Wall energy above idle, full hardware and labor cost remain unknown. No paid calls.

The isolated Linux judge compared complete tables, including all updated fields. Passing views accounted for 287,088 transition comparisons including shared-answer replays. All reported stage times exclude shared admission, transfers, startup, logging and human work. See the [design](020-design.md) for generation, hashes, tool settings, schedules and the scope of each arm. At the frozen revision supply the two published CSV files from this report. Recompute from the repository root with

```sh
python -m eval.trial --study policy compare research/020-attempts.csv
python -m eval.policies.capacity research/020-capacity.csv
python -m eval.session_report research/020-attempts.csv
```

**Decision.** Keep localization available. Treat suggestions as incomplete hints. Increasing selection effort cannot recover 25 missing answers. Test whether constructing narrow exceptions from the first changed decision, preserving behavior elsewhere and checking the new choices independently can improve both coverage and ranking. Retain the cheap first-choice and located-edit controls.
