# 021 · Recovering valid changes lost at the compiler boundary

**15 December 2026 · Post-hoc diagnostic.** [Original trial](014-results.md) · [Compiler revision](https://github.com/Bauda/Axiom/commit/af62c9802079a731a96c6148af88df1397f23518) · [Replay](../eval/reapply_replay.py) · [360 records](021-replay.csv)

A model can make a correct change and still fail if a verified editor cannot express it. Of 58 replies that solved the primary change tasks in a matched Python wrapper, 12 failed when submitted to Axiom. They included a bit update, a swap, a test of a numeric local and several expressions the solver could not handle within the existing time limit. We used those failures to guide development.

## Outcome

We replayed every checked edit reply from study 014 with compiler 0.1.0.dev13. The model was never called again for this experiment. Each arm has 40 tasks and three trials per task. The original judge, behavioral oracles, sealed replies and 90-second total stage cap are fixed. Every accepted answer had to produce a native executable and pass the external checks.

| View | Original | Replay | Same reply in Python | Change in points, descriptive 95% interval |
| --- | ---: | ---: | ---: | ---: |
| With prior operation | 46/120 | 58/120 | 58/120 | +10.0 [4.2, 16.7] |
| Without prior operation | 46/120 | 52/120 | 52/120 | +5.0 [1.7, 9.2] |
| Greedy | 10/120 | 15/120 | 15/120 | +4.2 [0.8, 9.2] |
| All checked edits | 102/360 | 125/360 | 125/360 | +6.4 [2.5, 10.6] |

The same 125 replies pass in both languages. We recovered **23 answers on eight tasks**, with zero losses of previous passes. Accepted runs accounted for 704,089 checked inputs, including repeated tasks. Fourteen recoveries had been syntax rejections, two type errors and seven solver timeouts. Four timeouts remain on replies that also failed the Python behavioral test. Three of these were previously rejected at parsing.

The separate conventional Python arm had 67/120 passes, still nine more than the revised primary arm. This result narrows the compatibility gap on known examples. It provides no evidence of a new advantage on fresh tasks. The registered comparison remains 46 versus 67. The percentile intervals describe sensitivity to the task mix after tuning. Average trials within task before resampling the 40 paired tasks within family 10,000 times with seed 31037. In the pooled row retain all nine observations for each task together.

## What changed

* [Function edits](../spec/edits.md) accept word updates, flat simultaneous bindings, numeric tests and eager boolean operations. Every right side is checked under its original bindings even if its value is dead. An eager boolean operation checks both operands even when the first determines the result.
* [Synthesis](../spec/synthesis.md) uses small concrete counterexamples to discard unchanged proposals. A checksum repair previously used nearly its entire three-second budget on an unsuccessful reuse check. A zero or boundary input can reject that proposal without a solver. A surviving sample confers no proof.
* For exact equations the solver can first try to exclude two different legal results on **any** input in the domain. If it succeeds, every legal old result must equal the new verified result. An additional preservation query is unnecessary. The syntactic classifier only chooses which question to ask. Tests deliberately misclassify loose contracts to check the fallback.
* The [verifier](../axiom/verify.py) retains unsigned widths when both arms of a conditional have known suitable bounds. A single unbounded branch is sufficient to disable that conversion. [Regression tests](../tests/test_binding.py) cover values above 32 bits, negative numbers, mixed widths and guarded casts.

## Audit

```sh
python -m eval.reapply_replay research/021-replay.csv
python -m unittest discover -s tests -p test_binding.py -v
```

For a new replay, reproduce [014](014-design.md) at its original revision first. At the revision publishing this note run `python3 -m eval.reapply_replay ../new.csv --collect ORIGINAL_TRIAL` in the same Linux judge environment. The collector checks source and order digests, the original task and answer receipts, the grade for every view, the exact judge environment and the reference digests before replay. The public records omit model outputs. Timing is diagnostic only. This replay overlapped an unrelated inference session, and incidental changes in host load can affect timeout counts.
