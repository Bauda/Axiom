# 007 · Small edits still lose to an equivalent Python fallback

**15 December 2026 · Qwen3 4B Q4_K_M, development tasks.** [Frozen source](https://github.com/Bauda/Axiom/tree/ce66bd3a684bcf5b92f51c1e6daea5bf70568cb2) · [Preregistration](007-design.md) · [All 280 grades](007-attempts.csv) · [Reference checks](007-admission.csv)

The primary compact Axiom interface passed **12 of 40** change requests. Ordinary Python with the same compact context passed **8 of 40**. Nine cases passed only in Axiom and five only in Python. The paired difference was **+10 percentage points [−7.5, +27.5]**. The interval includes zero. Axiom used 0.686× as many tokens per pass [0.291, 1.389] and 0.796× the combined stage time per pass [0.317, 1.743]. Neither efficiency advantage is established.

Executing the same compact model answers in Python with an automatic return of the previous result passed **13 of 40**. All twelve Axiom passes were among them. This simple control also used less time per pass. The evidence favors making partial changes easy in either language. It does not show that the compiler helps the model solve more requirements.

## Every condition

| View | Pass | Model input + output | Request s | Grade s | Tokens per pass | Stage s per pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Python, full context | 11 | 5,731 + 2,032 | 22.618 | 1.784 | 705.7 | 2.218 |
| Rust, full context | 5 | 5,911 + 3,519 | 37.508 | 81.538 | 1,886.0 | 23.809 |
| Axiom, full context | 10 | 6,891 + 1,379 | 17.023 | 15.488 | 827.0 | 3.251 |
| Same answers, Python fallback | 11 | shared | 17.023 | 1.756 | 751.8 | 1.707 |
| Axiom, compact | 12 | 6,319 + 1,182 | 14.561 | 15.801 | 625.1 | 2.530 |
| Same compact answers, Python fallback | 13 | shared | 14.561 | 1.714 | 577.0 | 1.252 |
| Python, compact | 8 | 5,159 + 2,129 | 23.633 | 1.797 | 911.0 | 3.179 |

| View | Access | Fees | State | Encoding | Limits | Median / p95 s | Median accepted s | Mean with failures at 90 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Python, full | 1 | 2 | 3 | 2 | 3 | 0.596 / 0.815 | 0.642 | 65.420 |
| Rust, full | 0 | 0 | 1 | 3 | 1 | 3.041 / 3.391 | 3.048 | 79.129 |
| Axiom, full | 0 | 4 | 1 | 3 | 2 | 0.847 / 1.191 | 0.867 | 67.726 |
| Python fallback, full | 0 | 4 | 1 | 4 | 2 | 0.443 / 0.711 | 0.399 | 65.367 |
| Axiom, compact | 2 | 4 | 0 | 4 | 2 | 0.753 / 1.179 | 0.792 | 63.239 |
| Python fallback, compact | 2 | 4 | 0 | 5 | 2 | 0.364 / 0.649 | 0.333 | 60.862 |
| Python, compact | 0 | 2 | 2 | 3 | 1 | 0.598 / 0.880 | 0.568 | 72.117 |

Each family has eight tasks. Every eligible failure contributes its observed costs. Paired stratified 95% bootstrap intervals use 10,000 task resamples. Compact Axiom minus full Python was +2.5 points [−15, +20]. Full Axiom minus full Python was −2.5 [−20, +15] and minus Rust was +12.5 [−2.5, +30]. Full and compact Axiom both lost 2.5 points [−7.5, 0] to the corresponding Python fallback. The latter comparison uses the identical 40 replies in each pair. The compact Axiom / fallback stage-time ratio was 2.021 [1.579, 2.937]. Secondary contrasts are descriptive. A ratio interval is unavailable if any bootstrap sample has zero successes on either side.

## What failed

Compact Axiom had 13 wrong executable answers, five type errors, four unbound names, four syntax errors and two unproved intents. Full Axiom had 20 wrong, three type errors, two unbound names, four syntax errors and one unproved intent. In compact Python 28 were wrong and four crashed. Full Python had 28 wrong and one crash. Rust had 26 wrong, five compile errors and four crashes. No responses were truncated. The diagnostic review found five generations across the two change prompts that copied the illustrative guard verbatim. Concrete names and an integer return in the example may have encouraged copying. That is a hypothesis to test.

A bit-setting change timed out on a verification query. A bit-clearing change used a complement expression outside the editor subset. Each accounted for one lost pass against a same-answer control. Keep the failures here even if later compiler versions fix them. More consequentially, multiple plausible-looking solutions dropped restrictions or applied a change outside its intended scope. A safety proof about an agent-written rule does not establish that the rule captured the request.

## Measurement boundary

One generation per task and arm, all 200 sealed before grading, no retries, 30,011 prompt tokens and 10,241 output tokens. The server reported zero cached tokens. A separate greeting used 21 tokens. Startup through greeting was 6.15 s. The generation session lasted 123.91 s through the final recorded answer. Median reported generation throughput was 103.15 tokens/s. Peak server working set was 3.04 GiB. Maximum total GPU memory used was 4,724 MiB across 244 board samples, including the desktop. Hardware class and inference configuration match [003](003-results.md). The GPU worker exited before grading. No helper model wrote or selected answers.

The table sums measured request and grading times. It excludes shared setup, writing or admitting the reference solutions, precomputing the previous answer for conventional tools, and time between batches. Python has a smaller build cost. Rust includes isolated compilation per candidate. There were no paid calls. Incremental wall energy, monetary cost per success and operator labor are unmeasured.

Recompute with `python -m eval.trial compare research/007-attempts.csv` using this revision or the frozen runner. The [design](007-design.md) gives full replication commands. These are one-shot public scalar tasks with no interactive test feedback, independent holdout or frontier arm. Next test improved requirement elicitation and a stronger local reasoning baseline. Preserve conventional controls with the same tool information.

## Later diagnostic replay

The [mask replay](007-mask-replay.csv) reran all 80 captured Axiom proposals under a newer editor and verifier. We accepted `word & ~mask` for two u32 operands and kept bounded comparisons in bit-vector form through synthesis. The bit-set timeout and bit-clear syntax failure became passes. All 78 other outcomes were unchanged. This yielded 13 compact and 11 full-context passes, equaling the two matched fallbacks. This diagnostic used known failures. It does not replace the results above. Reproduce on a local frozen trial with `python3 -m eval.change_replay TRIAL NEW.csv` using the revision containing the replay script.
