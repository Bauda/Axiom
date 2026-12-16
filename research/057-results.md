# 057 · Six inputs exposed 14 of 15 wrong repairs

**16 December 2026** · [Design](057-design.md) · [Attempts](054-attempts.csv) · [All commits](054-commits.csv) · [Display counts](057-views.csv)

Contrast exposed 15 of 15 wrong edits versus 12 for Spread. Three gains and zero losses give **+20 percentage points [0, +50]**. The interval includes zero. These 15 commits came from ten distinct requests in [054](054-results.md). A visible error means a reviewer with the right interpretation of the request could identify a wrong output. No labels or expected results appeared in the preview.

**Take Corners into the next trial.** It exposed 14 of 15 with six inputs and cost a median of 0.23 ms. The [selection rule](057-design.md#decision) favors an input-only choice within one of the best. Corners has limitations. It exposed only 4 of 9 regressions and its first three rows caught just 9 of 15 errors. Keep the whole display. Never infer that a repair is safe from six observations.

## Which failures show up?

Each cell with two counts gives detection in the first three rows and in all six. Count a commit once per column. A regression spoils a previously correct result. A miss leaves a required change incomplete. The same program can do both.

| Policy | Errors /15 | Regressions /9 | Misses /14 | Clean /6 | Upgrade /9 | Guide /7 | Goal /8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Corners | 9 → 14 | 3 → 4 | 8 → 12 | 5 | 9 | 6 | 8 |
| Uniform | 12 → 13 | 3 → 3 | 10 → 11 | 6 | 7 | 6 | 7 |
| Spread | 10 → 12 | 5 → 7 | 7 → 11 | 5 | 7 | 5 | 7 |
| Changes | 15 → 15 | 9 → 9 | 9 → 11 | 6 | 9 | 7 | 8 |
| Contrast | 15 → 15 | 8 → 9 | 8 → 10 | 6 | 9 | 7 | 8 |
| Neighbors | 15 → 15 | 6 → 7 | 12 → 13 | 6 | 9 | 7 | 8 |

The four right columns use six observations. The two installation histories and the two interfaces partition the same 15 wrong commits in different ways. They do not measure an installation effect. The primary interval resamples requests 10,000 times, preserving all wrong edits from each sampled request.

On `settle`, both wrong edits missed just 509 of 65,536 inputs. Six uniformly sampled inputs have only a 4.57% chance of exposing each error. Corners exposed both. On `bundle`, 190 of 512 inputs were wrong. Corners missed every one. The expected number caught by six uniform observations across the 15 was 12.73. The fixed draw caught 13. Most of these errors are common.

## Cost and transfer to the complete set

Time covers selection, execution of both definitions and rendering on Windows. The source definitions were parsed and checked in advance. The model study on separate requests was running, so these are indicative costs. Size counts UTF-8 bytes before transport encoding.

| Policy | Median / p95 ms | Median / max bytes | All 33, visible /19 | All 33, median / p95 ms | All 33, max bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Corners | 0.23 / 0.35 | 182 / 279 | 12 → 18 | 0.22 / 0.41 | 291 |
| Uniform | 0.27 / 0.40 | 195 / 277 | 15 → 16 | 0.26 / 0.40 | 291 |
| Spread | 10.47 / 15.23 | 172 / 280 | 14 → 16 | 10.36 / 15.69 | 292 |
| Changes | 10.53 / 19.25 | 174 / 280 | 18 → 18 | 10.41 / 19.17 | 292 |
| Contrast | 11.72 / 17.79 | 172 / 280 | 19 → 19 | 11.36 / 17.87 | 292 |
| Neighbors | 10.73 / 17.83 | 176 / 280 | 18 → 19 | 10.48 / 17.88 | 292 |

All 14 correct commits remained consistent on every display. The complete set includes repeated exercises and the reference packet arm. Its exact uniform expectation is 16.48 of 19. No policy received any examples of the requested answer. Changes alone made every error visible on the primary cases, yet hid the unfinished work in two more commits than Neighbors did. Detection, explanation and successful correction are separate outcomes.

## Audit

[Extract](../tools/preview_source.py) the 33 pairs from the original frozen receipts. [Choose](../bench/preview_choose.py) the 198 displays with the [six policies](../bench/previews.py) in a separate process. Only then [grade](../bench/preview_grade.py) the displayed rows, replaying the full tables and checking all original counts. Source digest `b64ceeb84f6e88fb605934865646b3b650e4bea9b2b514f9e9db3b3e87852065`. Selection digest `45b548f406ddbc955e29672cb5b7db613f2086e6981b58ca3fe31c348695e8c0`. Both Linux and Windows produced byte-identical counts from those selections and identical analyses. The model responses and individual selections stay private.

At [7cead45](https://github.com/Bauda/Axiom/commit/7cead45c42006c23cfd72a732b325d8453c27897) with the public count files, reproduce the analysis from the repository root.

```sh
python -m bench.preview_report research/057-views.csv
```
