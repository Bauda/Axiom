# 038 · A plausible wrong draft can displace a correct repair

**16 December 2026 · Negative result on known answers.** [Protocol](https://github.com/Bauda/Axiom/blob/56b55f1/research/038-design.md) · [Code](../eval/drafts/) · [Selection evidence and grades](038-scores.csv)

Keep the compiler's first choice as the simple baseline. The proposed combination solved **108/240**. First choice solved 123/240, or 41 of 80 distinct tasks with no model. The change was **−6.25 percentage points [−15.83, +3.33]**. The simpler rule of using any verified draft that passed the public examples solved 122/240. We will not make the overlap rule a default or promote it to a new model trial.

## Why the experiment failed

We reused the located expression from each of three Qwen3 4B attempts per task in [020](020-results.md) and [031](031-results.md). The same checked editor as in [037](037-results.md) processed the original receipts. No new generations. All these tasks and their earlier scores were available to the researchers. The 020 cases were previously used to develop the ranking.

Of 240 drafts, 23 could not be read, 115 failed their public examples and 24 further drafts failed proof. **Only 39 of 78 proved drafts that fit the examples were correct.** On the same 78 cases the first suggestion passed 40 times. The trust decision behaved differently on each corpus.

| When the draft passed the gate | Draft correct | First correct | Gained by taking draft | Lost |
| --- | ---: | ---: | ---: | ---: |
| 020, one history | 20/46 | 33/46 | 4 | 17 |
| 031, two histories | 19/32 | 7/32 | 16 | 4 |

For the other 162 attempts, the first suggestion solved 83. Switching to a candidate whose changed behavior resembled the failed draft reduced this to 69. The selector overruled 46 first choices there, gaining six answers and losing twenty. At the other 20 switches both choices failed. Similarity to the model's mistake was often the wrong signal to follow.

## Decision quality

The 240 attempt pairs span 20 applications. Each has four changes and three repeated answers per change. The two sets have different histories and program distributions, so this is not a controlled comparison of example count. In 020 even the first suggestion already benefits from development on those tasks.

| Rule | 020 /120 | 031 /120 | Total /240 | Regressed | Missed | Δ vs first, pp [95%] |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct draft | 20 | 19 | 39 | 107 | 85 | — |
| First suggestion | 78 | 45 | 123 | 84 | 63 | Reference |
| Gate | 65 | 57 | 122 | 95 | 44 | −0.42 [−7.92, +7.08] |
| Overlap | 68 | 49 | 117 | 103 | 64 | −2.50 [−12.50, +7.08] |
| Cautious | 71 | 49 | 120 | 98 | 63 | −1.25 [−10.83, +8.33] |
| Combined | 59 | 49 | 108 | 117 | 55 | −6.25 [−15.83, +3.33] |

Regressed and missed are overlapping counts of attempts with at least one such transition. A missing edit is a failure. The empty menu accounts for three absent first choices. The direct responses included 133 incorrect executions, 45 proof failures, 14 length stops, eight formatting failures and one type failure. Combined produced 130 wrong executions and two abstentions.

The paired change from combined against first was −15.83 [−30.83, −2.50] on 020 and +3.33 [−9.17, +16.67] on 031. Combined against gate was −5.83 [−10.83, −1.25] pooled. The gate alone improved 031 by +10.00 [+0.81, +20.83] but lost 10.83 [−22.50, 0.00] on 020. The latter interval is for gate minus first. Take these secondary contrasts as descriptive. Each 95% interval resamples whole applications within each set over 10,000 paired draws with seed 380711. A deterministic first choice is repeated for pairing and is still one choice per task.

## What was measured

The selector read the original public programs, examples and draft expressions. It rejected a run if either corpus's grading, target or admission modules were loaded. It ran the current path search and generated 34,467 probe points including repeated use across seeds. At 31,220 points a draft supplied a defined state transition. Two candidate changes count as equal only if the emitted values and the full next row agree. Perturbed rows satisfy the invariant but may be unreachable. An uninformed draft or a tie cannot promote a later suggestion.

All 240 decisions were sealed before native grading. A second selection pass on Windows agreed with Linux on the 80 menus, every probe count, vote statistic and decision. The separate Linux grader rechecked receipts, source and admission identities and compiled the selected edits. Native tests covered 172 executable drafts and 133 distinct suggested programs per task and selection index, totaling 489,472 transitions after deduplication. Reused decisions pay their full execution charge. Every direct grade agreed with 037.

| Rule | Model tokens/pass | Stage seconds/pass | Median / p95 seconds | Mean with failures at 90 s |
| --- | ---: | ---: | ---: | ---: |
| Direct | 6,887.79 | 40.023 | 6.479 / 8.476 | 76.404 |
| First | 0 | 1.646 | 0.808 / 1.159 | 44.316 |
| Gate | 2,201.84 | 13.552 | 6.768 / 9.172 | 47.754 |
| Overlap | 2,295.93 | 14.344 | 6.883 / 9.180 | 49.530 |
| Cautious | 2,238.53 | 13.985 | 6.883 / 9.180 | 48.489 |
| Combined | 2,487.26 | 15.338 | 6.790 / 9.180 | 52.605 |

The original 138,144 input and 130,480 output tokens included all 240 requests. Each model condition charges the same generations. Combined charges 1,458.92 seconds of requests, 12.03 for location hints, 0.84 to read the programs and drafts, 4.10 to check eligibility, 54.50 for search, 3.21 to compute probe agreement and 122.89 to grade. It skips search and probes in its charge when the direct edit passes the gate. First pays for program input, search and isolated testing only. It never uses the model. Unlike a manual `flow pick`, this controlled experiment consumes the selected verified program in the judge, without saving a menu and regenerating it on disk.

Costs treat each rule as a standalone method. In the actual replay shared computation happened once. Timings are descriptive sums across current grading and historical assistance on a shared workstation. They omit trial orchestration, starting the server, operator work, oracle generation and experiment setup. Incremental energy, money and labor are unknown.

## Reproduce

From the checkout introducing this note, run

```sh
python -m unittest discover -s tests -p test_draft_evidence.py -v
python -m eval.drafts.report research/038-scores.csv
```

The report recalculates eligibility, selections, charges and paired estimates. In each row `terms` contains the exact shared-change count and union count per suggestion in original rank order. `selected` is −1 for the model, zero for abstention or the chosen one-based compiler index. Read the model meter only on rows whose method needs it.

For a new replay with compatible private archives, use the [037 setup](037-results.md#reproduction). Run the selector separately from grading. Keep its file private. The grade command validates the original judge, including the Marv tool in 031, even though no new Marv candidate is needed.

```sh
python3 -m eval.drafts.collect ../decisions.json ../trial020 ../trial031
python3 -m eval.drafts.grade ../decisions.json ../scores.csv ../trial020 ../trial031
python3 -m eval.drafts.report ../scores.csv
```

For new generations add `--references DIR` to grade and report, with the original per-attempt tables for those runs. A new menu, model, task or compiler constitutes a different experiment.

The next problem is candidate coverage. A model cannot pick a missing behavior. Investigate compound conditions and simple changes to relative numeric bounds, with the current ranking and larger service examples as controls.
