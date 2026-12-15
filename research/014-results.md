# 014 · Qwen did better with an ordinary function

**15 December 2026 · Qwen3 4B Q4_K_M** · [Registered design](014-design.md) · [Frozen source](https://github.com/Bauda/Axiom/tree/7787df150bbffb8c25d32b40b21769fbd1529f8b) · [960 execution records](014-attempts.csv) · [Reference checks](014-admission.csv)

Offering a checked update to the original inputs yielded **46 passes in 120 attempts**. Ordinary Python with a callable copy of the old function yielded **67**. The primary paired difference was **−17.5 percentage points [−28.3, −6.7]**. Qwen had a higher success fraction with the Axiom interface on six tasks, with Python on 18 and an equal fraction on 16. The Axiom view used 1.525× the total tokens per pass [1.208, 1.995] and 1.584× measured stage time per pass [1.254, 2.071]. The proposed interface lost on all three measures.

The design tested the effect of *offering* the helper. In a subsequent count of [surface markers](014-markers.csv), **zero of the 240 retained answers offered the helper contained a direct `prior(` call**, allowing whitespace before the parenthesis. The ordinary Python and Rust arms had 24 and 42 answers containing an `original(` marker respectively. Even though the primary instructions asked for only a body, 116 of 120 replies included a function declaration. The prompt ended with a complete signature. The marker counts are a diagnostic, with no inference about the model's internal reasoning or how often a matched expression executed.

## All outcomes

Each row has 120 attempts across the same 40 public tasks. Heavy decoding allows 512 reasoning tokens within a 768-token generation cap. Light allows 256 tokens with reasoning disabled. The Python helper, light and fallback views run the exact same respective answers as the Axiom views. Each row charges the full context and every failed attempt. Shared answers are counted once in the study total.

| View | Pass | Seeds in order | Input changes /60 | Output changes /60 | Input + output tokens | Tokens per pass | Stage s per pass |
| --- | ---: | --- | ---: | ---: | --- | ---: | ---: |
| Python function | 67 | 23, 23, 21 | 33 | 34 | 21,852 + 72,033 | 1,401.3 | 11.727 |
| Axiom helper | 46 | 14, 16, 16 | 23 | 23 | 26,976 + 71,296 | 2,136.3 | 18.579 |
| Same answers in Python | 58 | 17, 20, 21 | 27 | 31 | shared | 1,694.3 | 13.475 |
| Axiom fallback only | 46 | 15, 15, 16 | 19 | 27 | 21,936 + 70,637 | 2,012.5 | 18.306 |
| Same answers in Python | 52 | 16, 18, 18 | 21 | 31 | shared | 1,780.3 | 14.757 |
| Axiom light | 10 | 4, 2, 4 | 4 | 6 | 27,456 + 8,568 | 3,602.4 | 16.700 |
| Same answers in Python | 15 | 5, 5, 5 | 6 | 9 | shared | 2,401.6 | 7.317 |
| Rust function | 54 | 14, 21, 19 | 23 | 31 | 23,922 + 74,591 | 1,824.3 | 19.702 |

| View | Access | Pricing | Events | Wire | Batches | Request + grade s | Median / p95 s | Median successful s | Mean with failures at 90 s |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| Python function | 11 | 17 | 10 | 20 | 9 | 779.254 + 6.435 | 6.445 / 7.865 | 6.450 | 43.380 |
| Axiom helper | 12 | 14 | 8 | 5 | 7 | 774.697 + 79.924 | 6.942 / 8.424 | 6.954 | 58.206 |
| Python helper | 13 | 14 | 9 | 14 | 8 | 774.697 + 6.840 | 6.452 / 6.926 | 6.434 | 49.607 |
| Axiom fallback only | 12 | 11 | 12 | 5 | 6 | 760.537 + 81.522 | 6.915 / 8.177 | 6.908 | 58.192 |
| Python fallback only | 12 | 11 | 12 | 11 | 6 | 760.537 + 6.819 | 6.376 / 6.715 | 6.358 | 53.765 |
| Axiom light | 3 | 0 | 0 | 7 | 0 | 102.846 + 64.153 | 1.310 / 2.156 | 1.918 | 82.656 |
| Python light | 3 | 0 | 0 | 12 | 0 | 102.846 + 6.915 | 0.873 / 1.386 | 0.918 | 78.867 |
| Rust function | 17 | 12 | 6 | 10 | 9 | 807.557 + 256.343 | 8.943 / 9.455 | 8.963 | 53.522 |

## What explains the gap?

Axiom and the same answers in Python differ by **−10.0 pp [−16.7, −4.2]** in the helper arm. All 46 Axiom passes also passed in Python. Of the 12 additional Python passes, Axiom rejected seven for syntax, timed out verifying three and rejected two on type checks. Nine involved wire formats. The implementation missed familiar operations such as parallel assignment and augmented bit updates. Other losses involved integer truth tests or verification of a remainder after bitwise operations. These are engineering targets for a new compiler replay. Python passes here mean tests passed on the admitted inputs. They cannot establish that a rejected program was safe on all inputs.

Of the 74 failed Axiom helper attempts, 52 produced incorrect executable answers. Ten failed syntax checks, five failed verification, four were truncated and three failed type checks. For ordinary Python, 45 were wrong, six were truncated, one crashed and one mixed channels. Rust had 37 wrong answers, twelve crashes, eight compilation failures, six truncations, two mixed channels and one timeout. Every outcome is retained.

Offering the helper versus fallback alone was 0.0 pp [−9.2, +9.2] overall. Input changes were +6.7 [−5.0, +20.0], output changes −6.7 [−16.7, +5.0]. The matched Python helper versus ordinary Python was −7.5 [−17.5, +1.7]. Axiom helper versus Rust was −6.7 [−17.5, +3.3]. Light decoding versus Axiom helper was −30.0 [−42.5, −16.7]. Some light-arm bootstrap samples have zero successes, so corresponding cost ratio endpoints are undefined. These exploratory contrasts do not justify making the helper the default.

## Accounting and reproduction

All 600 requests were sealed before grading, with three fresh repetitions per task and arm and no retries. The 95% intervals are percentile intervals over 10,000 resamples of the 40 paired task means within family, retaining all three runs per task. The [Linux judge](../eval/trial.py) checked executable behavior externally. The admitted case pool has 251,203 inputs. Across all passing views 1,948,382 input checks were credited, with overlap between runs.

The Windows Vulkan session took 3,239.91 seconds including 7.07 seconds of startup and a separate 21-token greeting. Timed generation requests took 3,224.89 seconds. The five generation arms used 122,142 input and 297,125 output tokens including reasoning. The server provided no reasoning token split. Median reported prediction rate was 94.79 tokens/s. It reported zero cached tokens but still retained host-side slot data. Peak server working set was 8.20 GiB. Maximum whole-board GPU memory was 4,735 MiB including the desktop. On 6,366 half-second samples over 3,240.39 seconds, trapezoidal integration gave 186.91 Wh for the entire graphics board including unrelated load. There were no sample gaps over two seconds. This is insufficient to price incremental wall energy. Other compiler development and ordinary desktop activity continued on the host.

The 960 grades took 508.95 summed stage seconds. The per-pass figures include all measured request and grading times within the corresponding view. Shared startup, reference preparation, time between phases, fixed project costs, labor and complete system energy are outside the measured stages. No hosted calls were made. Monetary cost, operator work per success and performance on independently curated or frontier tasks remain unmeasured.

```sh
python -m eval.trial --study reapply compare research/014-attempts.csv
python -m eval.session_report research/014-attempts.csv
python -m eval.adoption research/014-attempts.csv research/014-markers.csv
```

For generation and grading use the [frozen revision and protocol](014-design.md#reproduction). To compute private session telemetry add `--private TRIAL` to the second command. To reproduce the post-study marker diagnostic from a trial supply a fresh destination in place of the markers CSV and add `--private TRIAL` to the third. The frozen report and Windows recalculation agreed field for field. This study concerns small self-authored changes, a single local model and one-shot generation. The next experiment asks whether the compiler can remove the need to remember a helper by producing checked choices directly.
