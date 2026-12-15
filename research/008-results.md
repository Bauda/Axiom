# 008 · Incomplete decoding experiment

**15 December 2026 · Development diagnostics only.** [Registered design](008-design.md) · [Frozen source](https://github.com/Bauda/Axiom/tree/1d69879ff61718fe2db0b7f6654818ec75d74463) · [All scheduled views](008-incomplete.csv) · [Diagnostic reader](../eval/attrition.py)

## Missing answer

One of 320 requests was sealed with infrastructure failure `ValueError` on task `kiosk`, condition `reason-edit`. The two dependent views are missing. The worker timing log shows the request reached generation. The original adapter did not retain the reason for the exception, the answer or its token receipt. The cause remains unresolved. No request was reissued. The [eligibility rule](007-design.md) applies, so the registered trial report is invalid. The standard scorer refuses the exported diagnostic file.

Of 520 scheduled views, 518 have observed candidate outcomes. The incomplete Axiom reasoning view had 12 passes, 11 wrong results, 9 syntax errors, 5 failed intent proofs, one disallowed assignment and one failed projection round trip. Python on those same replies with a fallback had 17 passes, 12 wrong results and 10 crashes. Each view also had the same missing request. No imputation, per-pass cost or paired inference for those views.

## Intact views

All rows below cover the same 40 reused public development cases. Tokens and seconds are totals for that method including failures, divided by its pass count. Time includes request and grading, measured in separate stages. The fallback runs the corresponding edit as ordinary Python and appends a final return of the old value.

| Method | Passed | Tokens/pass | Seconds/pass | Median / p95 per attempt in seconds |
| --- | ---: | ---: | ---: | ---: |
| Python greedy | 11 | 705.7 | 2.399 | 0.645 / 0.868 |
| Python sampled | 11 | 703.8 | 2.404 | 0.649 / 0.851 |
| Python reasoning | 25 | 1134.3 | 9.784 | 6.087 / 6.422 |
| Axiom greedy | 5 | 1659.6 | 6.827 | 0.792 / 1.455 |
| Axiom greedy with grammar | 7 | 1199.3 | 5.766 | 0.986 / 1.311 |
| Axiom sampled | 5 | 1692.8 | 7.093 | 0.782 / 2.183 |
| Axiom sampled with grammar | 4 | 2109.5 | 10.339 | 0.998 / 1.412 |
| Python fallback greedy | 5 | 1659.6 | 3.984 | 0.419 / 0.742 |
| Python fallback greedy with grammar | 7 | 1199.3 | 3.400 | 0.545 / 0.944 |
| Python fallback sampled | 5 | 1692.8 | 4.425 | 0.437 / 0.878 |
| Python fallback sampled with grammar | 4 | 2109.5 | 6.259 | 0.553 / 0.957 |

For the planned greedy grammar contrast the observed difference was +5 percentage points, diagnostic 95% paired interval [−7.5, 17.5]. For sampling it was −2.5 [−15, 10]. In each profile the grammar reduced syntax rejections from ten to two. The four remaining syntax rejections used arithmetic inside bit expressions which the grammar permitted and the projection rejected. Greedy wrong results rose from 23 to 27 and sampled wrong results from 22 to 29. Both grammar variants tied their same-reply fallback task by task.

For complete Python functions the reasoning profile improved over greedy by 35 points [17.5, 52.5]. Measured seconds per pass rose by 4.08× [2.22, 6.23]. The profile changes sampling as well as reasoning. All intervals are exploratory task bootstraps within the five strata, 10,000 resamples. No replicated or unseen-task conclusion is available.

Across 319 receipts there were 50,965 input and 54,273 completion tokens with zero reported cached input. The separate reasoning field appeared on all 79 retained reasoning responses and none of the other 240. Reasoning text was discarded. The 80 grammars totaled 61,570 bytes and took 14.355 ms to generate on the host. Internal decoder overhead is in the request measurements. Worker session 619.675 s including startup and warmup 5.884 s. Summed request stages 609.832 s and grading 100.637 s across all views. The same-request fallback is an alternative interpretation, so its tokens are charged to its own method only. No paid calls. Energy, labor and all-in cost remain unknown.

## Full-function replay

The [replay](008-transfer.csv) sends all 120 complete Python answers to the Axiom change interface with the same original definition, using [this procedure](../eval/transfer.py) against compiler [02503f4](https://github.com/Bauda/Axiom/tree/02503f45aea9ac91bf37c6e3433d90e2075ae168). No new generation. The complete answers can refer to the supplied previous value. They are parsed as data, translated, verified, built and executed against the same external judge. Axiom retained 9 of 11 greedy passes, 10 of 11 sampled and 20 of 25 reasoning passes. No new passes. Lost cases involved local rebinding, type context on an embedded old expression, tuple membership, mixed bit expressions, a constant shift and floating-point division.

Use complete functions with bounded reasoning as a serious local control. Improve the verified projection where exact semantics are available. Test a new mechanism on fresh requirements before making a claim. Rejected worker responses in later studies must retain safe metering and an explicit rejection category.

## Compiler follow-up

A [second replay](008-transfer2.csv) changes the compiler only. It accepts computed operands at checked unsigned bit operations, small constant shifts in mathematical expressions, literal tuple membership and parameter names rebound as path-local values. It preserves the width when capturing an old expression whose unsigned type depended on its return annotation. The [regressions](../tests/test_capture.py) include a mask that would hide overflow, invalid shifts, a captured unsafe expression and a failed unused assignment. Each change must still satisfy both the temporary relation and the original contract.

Across the same 120 replies this recovered seven previously lost passes with no observed loss. The retained Python passes were 11 of 11 greedy, 11 of 11 sampled and 24 of 25 reasoning. The remaining case used floating-point division and conversion, which the integer projection rejects. Three disallowed assignments now run and produce wrong answers, counted as failures. No task failed Python and passed Axiom. This result narrows the compatibility gap on known inputs. It cannot establish an advantage.

## Reproduce diagnostics

```sh
python -m eval.attrition research/008-incomplete.csv
```

This reader refuses an entirely complete trial. It summarizes intact views only and sets `eligible` to false. To reproduce the original generation use the frozen revision and the [design commands](008-design.md) with a new directory. A stochastic model or different host may produce different results. The newly added rejection accounting does not change this dataset.
