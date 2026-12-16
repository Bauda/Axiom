# 059 · Following a draft recovered eleven answers and lost two

**16 December 2026** · [Design](059-design.md) · [Decision counts](059-outcomes.csv) · [Dependency counts](059-overlap.csv) · [Previous rankings](053-results.md)

The combined search solved **54 of 120** archived attempts versus **45** with the existing large search. The 11 gains and two losses give **+7.50 percentage points [0.00, +15.00]**. Six projects improved, two declined and two tied. The interval includes zero, so the primary comparison missed the adoption rule. Leave the installed search unchanged.

The same 120 first Python replies supplied the hints throughout. Their original interactive Python runs solved 26 tasks counting repeats. Union gained 36 attempts and lost eight against that editor, a difference of +23.33 points [+8.33, +39.17]. The requests, baselines and many earlier outcomes were already known to the designers. This historical comparison cannot isolate an Axiom contribution from the value of an additional custom search tool. It is not a live replication or a comparison with an equally assisted Python tool.

## What changed

The draft reader recognizes names and directed calls such as a fare adjustment applied to a distance calculation. The score is twice the number of shared labels divided by the combined size of the two sets. Repeating an operation or a connection earns no additional credit.

Full generates a large set of candidates first. Order puts recognized functions first within that search. Bound works in the opposite direction. It starts with a required return type and considers replacing an open slot with any compatible input or component. It keeps a queue of unfinished expressions ordered by the best score they might still achieve. Union combines both pools, keeping Full first on ties. The selection step checks the complete module, including the original callers and public examples.

Suppose a partial tree already has `s` distinct labels, `m` of which match a draft with `h` labels. If it can gain at most `r` new matches, its score is at most `2(m+r)/(h+s+r)`. This assumes every new label is a match. To bound `r`, give each open slot the full remaining call budget when finding reachable labels. Intersect their union with the unseen draft labels. Cap the counts again by the number of possible new function names, leaves and incoming edges. Each call consumes a slot and adds at most three. A larger bound wastes work. An underestimate could hide a better choice. [Tests](../tests/test_directed.py) compare every prefix of small exhaustive grammars with the scores of complete trees, including calls with no arguments, repeated names and mixed types.

## Which search helped?

Each row reuses the same 40 requirements, three runs and ten projects. Outside counts successful attempts on requests for which the original six-option menu lacked any correct answer. The reported search times include preparation and rechecking the selected module. First-call time and external grading are separate.

| Method | Pass | Unique requests solved | Outside | Wrong | No answer | Median / p95 search ms | Tokens/pass | Seconds/pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical small menu | 45 | 19 | 0 | 75 | 0 | 451 / 1,306 | 2,592 | 20.61 |
| Full | 45 | 20 | 7 | 75 | 0 | 790 / 924 | 2,592 | 21.04 |
| Order | 43 | 19 | 5 | 77 | 0 | 788 / 971 | 2,712 | 22.03 |
| Bound | 42 | 22 | 11 | 66 | 12 | 263 / 502 | 2,777 | 20.97 |
| Union | 54 | 26 | 14 | 66 | 0 | 965 / 1,264 | 2,160 | 18.02 |

Every Full selection reproduced the earlier snapshot and verdict. Bound made 1,273,839 typed prefixes and tested 112,478 completed trees. Full examined 2,933,394 component combinations. They are different units of work. Union paid for both. It shared 71 complete output tables with Full. No decision exceeded the time budget.

Bound could certify that the highest-scoring example match could not be beaten on 87 attempts. Of those, 34 were correct, 51 wrong and two left no verified selection. The bound concerns a match to a draft before proof. It makes no claim that the best verified expression has been found. The prefix limit stopped 32 more attempts, eight correct, 15 wrong and nine without an answer. One draft had no recognized labels.

| Paired comparison | Gains / losses | Difference in points [95%] | Time/pass ratio [95%] |
| --- | ---: | ---: | ---: |
| Union / Full | 11 / 2 | +7.50 [0.00, +15.00] | 0.856 [0.631, 1.029] |
| Union / small menu | 17 / 8 | +7.50 [−4.17, +19.17] | 0.874 [0.593, 1.131] |
| Union / Bound | 12 / 0 | +10.00 [+3.33, +17.50] | 0.859 [0.702, 1.007] |
| Bound / Full | 11 / 14 | −2.50 [−15.83, +10.00] | 0.997 [0.654, 1.388] |
| Order / Full | 4 / 6 | −1.67 [−9.17, +5.83] | 1.047 [0.813, 1.336] |
| Union / historical Python | 36 / 8 | +23.33 [+8.33, +39.17] | 0.183 [0.087, 0.320] |

The paired 95% intervals resample all 12 observations of each project together, 10,000 draws. Only Union versus Full was primary. The others have no multiplicity correction.

## Diagnose the two losses

Both failures displaced a correct shorter computation with a stronger match to the draft. On the tile transformation (`atlas_4`) the score rose from 0.727 to 0.917. On the print quote (`press_1`) it rose from 0.640 to 0.741. The new expressions used five calls in both cases. Simply preferring a shorter answer also risks losing good changes. On the rail request (`rail_3`), a larger fare must be selected before boarding and the member discount applied afterward. The combined search found the correct five-call behavior all three times. Four of the eleven gains were on rail fares.

A post hoc ceiling is useful here. At least one of the four selected answers was correct on only 58 of 120 attempts. Even an oracle choosing between the alternatives would have gained just four over Union. Investigate how to extract missing relationships or recover distinct behaviors, including cases with very similar draft scores. Do not select among archived alternatives using the private grades.

## Accounting and replay

All four methods were charged the full 47,430 input and 69,207 generated tokens, including reasoning, with 7,287 visible tokens and 763.57 seconds in the recorded first turns. No new model calls were made. Union added 119.33 seconds of search and 90.11 seconds of rechecking and grading, for 973.00 reconstructed seconds including failures. Full added 94.17 and 88.97 seconds. Extra computation increased total time while more successes lowered the cost per pass. The local inference worker for a different study ran concurrently. These are exploratory timings on one host. Human authoring time, wall energy and full monetary cost are unmeasured.

[Selection](../eval/directed/choose.py) ran separately from [grading](../eval/directed/grade.py) at [b06681d](https://github.com/Bauda/Axiom/tree/b06681da43b999880e46aa82c5e5f8cfe251d979). All 480 decisions were sealed with digest `9f6db0d692729dcd106a3922f2c2be0b70717a596e6c917eb6b44ab3ad2ece1e`. For 176 distinct snapshots, the interpreter and isolated executable agreed on 239,332 inputs per path. All 66 wrong Union answers passed both public examples and verification. Of them 55 left a needed change incomplete and 46 caused a regression, with overlap. Windows and Linux reproduced the same analysis from the count tables.

```sh
python -m eval.directed.report research/059-outcomes.csv
python -m unittest discover -s tests -p test_directed.py -v
```

With the original private 053 archive, the corresponding modules are `eval.directed.choose ARCHIVE SEAL`, `eval.directed.grade SEAL CSV` and `eval.directed.overlap SEAL ARCHIVE COUNTS`. The archive digest is pinned. Independent researchers can test [the search](../eval/directed/search.py) with their own drafts on the [public inputs](035-public.json). Replaying the exact choices requires the original private drafts.
