# 058 · Review trial readiness

[Design fixed before the tasks](https://github.com/Bauda/Axiom/blob/1318e25ea8e78b8481bbf8ce660690dc5197c649/research/058-design.md) · [Task inventory](../eval/cold_review.py) · [Independent references](../tools/review_check.py) · [Checks per task](058-admission.csv)

A single workstation ran the Linux isolation checks under WSL2. Each reference was type checked, proved, interpreted and compiled separately. The executable received the complete ordered input table. A separate Python formula supplied all expected answers. For every exercise, a different, complete, proved program was also compiled and run against the same table. All 24 references passed. All 24 deliberate mistakes were caught. This validates grading and task admission. There is no model observation in this table.

| Group | Tasks | Inputs | Changed outputs required | Reference errors | Wrong outputs in mutants |
| --- | ---: | ---: | ---: | ---: | ---: |
| Decisions | 6 | 2,600 | 1,094 | 0 | 45 |
| Counts and fees | 6 | 2,560 | 1,975 | 0 | 295 |
| Paired bytes | 6 | 393,216 | 353,849 | 0 | 114,432 |
| Encoding | 6 | 1,544 | 1,103 | 0 | 646 |
| All | 24 | 399,920 | 358,021 | 0 | 115,418 |

Three tasks in every group start from each installation history. The seed contains nine postcondition failures, six overflows and three each with invalid shifts, zero divisors or holes. The trial scores tasks equally. Input totals give much more weight to byte pairs and cannot substitute for the task results.

## Reproduction

Build [dev35](https://github.com/Bauda/Axiom/tree/1318e25ea8e78b8481bbf8ce660690dc5197c649) using [the package procedure](../CHECKS.md). The measured wheel SHA-256 is `86bf28e894743eebbf4f4f03b8099175d741f00bdd1bd01ab7c4a2da196d2ab6`. The installed reference has 253 records and digest `0cd359468642dc4a69e6a1a28b3459aa3ef12f69016e265909e20ed5581e6602`. Build a second isolated environment from [dev1](https://github.com/Bauda/Axiom/tree/af55faa). The local preflight verified scripted repairs, sample displays, commits and reopens on both histories. These conversations are outside the study. The runtime uses each interpreter with `-I` and an empty working directory.

Run from the study checkout. Supply absolute paths to the worker, weights and two installed Python interpreters. Keep the new private run directory outside all source trees. Linux scoring needs the [isolated evaluator](../eval/README.md). If moving captures, transfer the full private directory and keep the checkout byte-identical.

```sh
python -m tools.review_check > admission.csv
python -m eval.cold_review admit
python -m eval.cold_review plan
python -m eval.cold_review run "$SERVER" "$MODEL" "$DEV35_PYTHON" "$DEV1_PYTHON" "$RUN"
python -m eval.cold_review score "$RUN"
python -m eval.cold_review report "$RUN" attempts.csv
python -m tools.review_audit "$RUN" review.csv
python -m tools.review_stats attempts.csv review.csv
```

The two planning runs on Windows and Linux agreed on 96 conversations, at most 1,152 calls and order digest `56e0ba31810d40239067bd476f6a22ab631f9de5a81dcc707a2c50f9bcb765b0`. After scoring, the [audit](../tools/review_audit.py) replays each successful write from the original definition. It checks all ready displays and compares verdicts on committed answers to the independent native grade. The `exposed` field counts errors in the same six-row preview even for controls which did not see it. Use [the paired analysis](../tools/review_stats.py) on the two count tables. Answers, request traces, private workspaces and individual outputs are excluded from the tables.
