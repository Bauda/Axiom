# 026 · Preserving the old decision except where evidence suggests a change

**15 December 2026 · Development diagnostic** · [Design](026-design.md) · [40 public requests](020-public.json) · [Graded records](026-search.csv) · [Algorithm](../axiom/guard_patch.py) · [Harness](../bench/repair_study.py)

The new compiler search ranked a correct guard first for **18 of 40 requests**, up from five. **34 of 40** had a correct choice in the first six, up from 15. The experiment reuses the known [020 study](020-results.md) and involves no model inference. It measures the search space and the ordering, without assuming that a model can identify the right choice.

## Search

Consider a locked account. An old rule blocks every transaction while locked. One public history calls for allowing a trusted payment. Removing the lock test or allowing every trusted transaction would change other behavior. The new search keeps the old guard and tries excluding the conjunction of the payment tag and the trusted flag. It can also add exceptions to a decision that should fire more often.

The [location pass](../spec/policy.md) finds decisions that could explain each history, including an earlier silent change. At each possible divergence we take positive facts about tags, flags, comparisons, previous cut points and named constants. We try joining one to three facts and exclude some facts already implied by the decision and earlier fall-through. We rank these exceptions and ordinary local changes. A cost favors the first wrong reply, mentioned fields, recognized command tags, equality at a previous boundary and numbers or relations suggested by the request. The compiler checks the resulting candidate against all the examples and state constraints. It merges equivalent transitions. A screened option is advisory and still needs an independent proof for publication.

## Results

| Search | First correct | Any correct | Nonempty | Options | First-option regressions | First-option missed changes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Local edits | 3 | 9 | 40 | 189 | 8,552 | 768 |
| 020 command and field specialization | 5 | 15 | 40 | 198 | 10,041 | 494 |
| Exceptions, size ranking | 1 | 13 | 39 | 228 | 10,954 | 1,059 |
| Exceptions, contextual ranking | 18 | 34 | 39 | 233 | 1,204 | 437 |

Relative to the 020 search, the last row gained 14 correct first choices and lost one, **+32.5 percentage points [17.5, 47.5]**. Coverage gained 19 and lost zero, **+47.5 [32.5, 62.5]**. The paired 95% intervals resample all four tasks from each of ten applications together, 10,000 draws at seed 31037. These intervals describe variation among the development applications. They cannot correct for using these same tasks to design the algorithm.

The original 198 options match the archived 020 identities in order. All 848 options passed example replay and the normal verifier. We compiled and executed 553 distinct task and option pairs against the independent transition oracle. Identical option IDs on the same task shared a grade. Regressions count changed full transitions that should have remained unchanged. Missed changes count incorrect transitions among those required to change. These counts apply to submitted first choices only. An empty list counts as a failed request and contributes no submitted transitions. All first-option failures are charged in the denominator of 40.

The two exception searches considered the same vocabulary and shared the same bounded initial term filter. Ranking by expression size gave poor choices. A lexical and structural preference was important even with a complete solver check of each selected program. A correct guard can be longer than a mistaken one.

| Search | Candidate terms | Solver queries | Query seconds | Total seconds | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Local edits | 7,318 | 3,267 | 8.316 | 12.102 | 321.0 | 436.7 |
| 020 | 8,618 | 3,677 | 9.699 | 13.990 | 347.0 | 514.2 |
| Size | 38,608 | 3,187 | 8.299 | 12.960 | 293.8 | 510.9 |
| Context | 38,608 | 3,314 | 8.858 | 13.625 | 300.2 | 538.8 |

These are single-process Windows timings including reproof of the source, example checking, region screening and concrete contrasts. Query time is inside total time. The separate Linux grading cost and initial source parsing are excluded. The order of the four searches rotates by task. No menu timed out. The new ranking reached six options on 38 tasks and the limit of 24 candidate checks on two, including the empty menu. The larger pool was truncated on one task. The [six-option and correctness gates](026-design.md) were met. The small total time difference warrants no speed claim.

## Limitations and reproduction

The first choice regressed on `rotation_1`, where the ranked proposal reached a different action that gave the right public reply. In `sequence_3` the proposed expansion overlooked a separate protection on the lower bound. No offered guard survived. Even the installed cart example acquired unnecessary extra conditions. This suggests using facts from the other rules before and after the edit location to separate incidental tests from conditions that preserve an existing action. The 020 search remains the control. A fresh study needs different applications, ordinary location-assisted editing and independent evaluation of the selected result.

Run the proposal step from the repository root in an isolated environment with the verify extra. Transfer the resulting immutable JSON to a clean Linux judging environment with matching compiler version, the native extra and the [isolated judge prerequisites](../eval/README.md). Use fresh paths.

```sh
python -m bench.repair_study propose ../menus.json --methods plain current shape narrow
python3 -m bench.repair_study grade ../menus.json ../grades.csv
python3 -m bench.repair_study report ../grades.csv
python3 -m bench.repair_study report research/026-search.csv
```

The measured prototype ran against dev16 with the experimental search patch. The diagnostic is distributed with dev17 and later. A fresh Linux generation with dev17 reproduced all 160 ordered menus, all 848 option records, all stop causes, candidate counts and truncation counts from the Windows run. The recorded seal `af960b6d666f35ec072e76dfd6950590670d8a1867e9c643bb81338fa869bba6` covers the proposal document, including its timings. New runs will have a different seal. Generation imports public material only. The grader validates the seal, version, case digest, completeness, replay and typed identities before accepting scores. It is an integrity check for these records, with no claim of external authentication.
