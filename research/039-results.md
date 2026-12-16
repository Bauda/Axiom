# 039 · Relative quantities improve coverage but leave the first choice uncertain

**16 December 2026 · Development diagnostic.** [Protocol](039-design.md) · [Raw grades](039-grades.csv) · [Service checks](039-services.csv) · [Search](../axiom/guard_relation.py) · [Scoring](../bench/relative.py)

The primary prediction failed. First choices improved from 41 to 47 of 80, **+7.50 percentage points** with a paired 95% interval of **[−1.25, +17.50]**. The interval crosses zero. The correct answer appeared somewhere on the list much more often, **+16.25 points [6.25, 26.25]**. List coverage assumes a perfect chooser. [031](031-results.md) shows why one cannot read that number as a model success rate.

## Results on earlier changes

Each cell gives the number correct on the first attempt followed by the number with a correct suggestion anywhere in the list. An absent menu counts as a failure. The limits were six suggestions and 24 symbolic checks per task. The intervals resample paired applications within the two sets, 10,000 draws using seed 390607. These cases informed the design.

| Search | 020 / 40 | 031 / 40 | Combined / 80 | First change in points vs ground | Coverage change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ground, default | 26 / 38 | 15 / 25 | 41 / 63 | — | — |
| Words and four factors | 28 / 39 | 17 / 27 | 45 / 66 | +5.00 [−2.50, 12.50] | +3.75 [−3.75, 11.25] |
| Relations | 24 / 40 | 23 / 36 | 47 / 76 | +7.50 [−1.25, 17.50] | +16.25 [6.25, 26.25] |

Adding relative quantities to words alone changed first choice by +2.50 points [−3.75, 8.75] and coverage by +12.50 [6.25, 20]. Relative to ground, first choices fell on 020 by 5 points [−15, 7.5] and increased on 031 by 20 [5, 37.5]. Coverage changed by +5 [0, 12.5] and +27.5 [7.5, 47.5] respectively.

The new ordering recovers the three-point lead in `rally_1`. Its winning condition checks the distance between two scores. All four first-choice losses on 020 involve temporal language. Words like “after” and “before” can express sequence or a changed boundary. They can promote a comparison of unrelated fields. For example, the quarantine request in `burst_1` introduces a dependence on usage even though only the number of denials matters.

- Relations gained 13 first choices and lost `burst_1`, `review_4`, `practice_1`, `auction_3`, `studio_3`, `recording_3`, `rally_4` relative to ground. It gained coverage on 15 and lost `roster_4` and `recording_3`.
- Words gained seven first choices and lost `studio_3`, `recording_3`, `rally_4` relative to ground. It gained coverage on six and lost `auction_1`, `roster_4` and `recording_3`.
- Relations gained seven first choices over words and lost `burst_1`, `review_4`, `practice_1`, `auction_3`, `rally_3`. It gained coverage on ten and lost none.

## Work and validity

There were 1,408 choices across three methods. Reconstructing and deduplicating only within task left 786 native builds. All were valid, and all 1,294,560 transitions were executed in isolation. Every ground menu reproduced the recorded count and winning position. On the first proposals, the number of regressed previously correct transitions was 1,822, 1,170 and 750 in table order. Missed changes were 648, 580 and 732 respectively. These last sums are unweighted across transitions and omit the single empty menu for ground and words.

| Search | Choices | Time, s | Median / p95, ms | Solver, s | Queries | Enumerated | Truncated | Check limit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ground | 470 | 26.015 | 290 / 594 | 17.039 | 6,805 | 56,677 | 1 | 2 |
| Words | 469 | 26.630 | 298 / 545 | 16.428 | 6,564 | 97,544 | 4 | 2 |
| Relations | 469 | 28.885 | 315 / 636 | 17.730 | 6,978 | 106,496 | 4 | 5 |

All three searches truncated enumeration or retention on `carton_3`. Words also truncated on `review_1`, `review_4`, `palette_4`. Relations also truncated on `review_1`, `review_2`, `review_4`. Overall search time was 1.11× ground for relations. Times include the search and solver, exclude compilation and judging, and were collected on Linux under WSL2 alongside unrelated local inference. No model was used in this experiment.

## Service calibration

The [ten larger services](019-policy.md) gave a second reason to keep the default. Relations scored 4 first, 5 covered, versus ground at 5 and 6. It lost `create` and moved `nonzero_retry` from second to third. The earlier substitution mode remains available with `--local`. All ten ground positions and ordered identifiers matched 029. Both methods returned 60 choices. Replacing the regional filter with a full proof reproduced every choice and its order in all 20 searches.

| Method | Candidates checked | Screened search | Full search | Screened / full queries |
| --- | ---: | ---: | ---: | ---: |
| Ground | 105 | 22.719 s | 78.500 s | 1,230 / 6,559 |
| Relations | 86 | 29.180 s | 57.849 s | 1,105 / 5,362 |

The first service run stopped on the ninth case, `duplicate`. An independent proof of a candidate reached the 10-second comparison limit during rule feasibility. We restarted the complete service calibration with **60 seconds per operand and comparison** for the separate grader. The two search limits stayed 30 and 120 seconds. No item was removed and no timeout was credited as a proof. Service timings above come from the complete second run. The ordinary save path still requires its own fresh proof within the normal budget.

## Reproduction

Use the revision introducing this report and the [Linux judge](../eval/README.md) with the pinned Rust compiler and native extras. The original measurements used the implementation on top of [the protocol commit](https://github.com/Bauda/Axiom/commit/2e4cb88ae550a730c9444f5dae7a688d11c10aa2) with the dev22 version string before exposing the option through dev23. The initial menu seal is `d914dd2c9d342cfaa10782fca062bbef84d6130f17edd85b5b4039025539aa87`. Times and version contribute to the seal. A fresh Windows dev23 generation of all 240 lists agreed on the ordering and identities of every candidate. Query counts differed in 34 lists. Both reports on the published grades agreed. The cross-run identity over task, method and ordered choices is `179955a7b1c17ead213323b921e57cf61665ddfe64514eaf6b4a3d0c4510c128`.

```sh
python3 -m bench.relative report research/039-grades.csv
python3 -m bench.relative check-services research/039-services.csv
python3 -m bench.relative propose ../choices.json
python3 -m bench.relative replay research/039-grades.csv --menus ../choices.json
python3 -m bench.relative grade ../choices.json --out ../checks.csv
python3 -m bench.relative report ../checks.csv
python3 -m bench.relative services ../service.csv
python3 -m bench.relative check-services ../service.csv
```

Try [the checked example](../examples/flows/README.md#distinguish-a-gap-from-a-cutoff) with `--relative` for changes to a gap or order. The default stays unchanged. Test transfer on new requests before adopting any new ranking.
