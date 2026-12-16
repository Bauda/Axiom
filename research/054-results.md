# 054 · Cold repairs on the installed candidate

**16 December 2026** · [Frozen protocol](https://github.com/Bauda/Axiom/blob/fd4a56fa9d4ad309d8ad9b59c175da7f8520572c/research/054-design.md) · [60 attempts](054-attempts.csv) · [All 33 commits](054-commits.csv) · [Candidate](https://github.com/Bauda/Axiom/tree/d1eea9868fb241defff6c021389dc38c1e939666)

**A fresh local model can use the installed guide, but often commits the wrong behavior.** With the request repeated after each live command, Qwen completed only 2 of 12 new repairs. It completed 7 of the 8 repeated exercises. Using that older group alone would substantially overstate success on the new tasks.

## Fresh results

The same 12 tasks were attempted in each arm. The owner supplied a transaction with an invalid draft and a read-only neighbor. Six workspaces were created on the candidate and six on an older wheel before reopening. The model chose the edits and when to commit. There was no human assistance within a conversation. Each accepted result needed inspection, the seeded diagnosis, a fresh proof, a persistent commit and exact native output on every input.

| Interface | Inspected | Diagnosed | Verified change | Committed | Wrong commits | Passed | Passed on upgrade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Full installed packet | 0 | 1 | 0 | 1 | 1 | 0/12 | 0/6 |
| Live guide | 11 | 11 | 8 | 8 | 7 | 1/12 | 0/6 |
| Guide with repeated goal | 11 | 11 | 10 | 10 | 8 | 2/12 | 0/6 |

The primary comparison gained one task and lost none, **+8.33 points [0, +25]** for guide over packet. Repeating the goal gained one further task and lost none, **+8.33 [0, +25]** over guide. Intervals use 10,000 paired resamples of tasks within installation history. Neither lower bound is positive. Both guided interfaces missed the threshold of six. All three fresh successes came on a single patch. Both guided arms solved parcel selection. Repeating the goal also solved bundle pricing.

The packet reached the turn cap eleven times. Its one commit had no observed successful verification command for the changed draft. Commit itself rechecks safety. The guide hit the cap three times and aborted once. Repeating the goal hit the cap once and aborted once. The upgrade tasks differ from the clean tasks. History length and task difficulty are confounded. These data cannot isolate a migration penalty.

## What the proof missed

A post hoc [interpreter audit](../tools/candidate_behavior.py) replayed every committed solution. It agreed with all 33 native verdicts over 726,336 inputs. Among the 15 wrong guided commits on fresh tasks, every expression mentioned all input names. Nine regressed an input that already had the right output. A check for omitted variables would have missed all 15.

For example, the repeated-goal repair for the blinking indicator fixed all 306 required changes but damaged 202 preserved cases. Its attempted balance adjustment fixed 64,518 required changes and missed 509 without damaging a previously correct case. A workflow that only rewards preservation would give little help on the latter. The candidate satisfied the written checks. The user had specified additional behavior in ordinary language. The next test should expose both changed and preserved behavior before commitment, with any extra examples supplied on equal terms.

## Interaction cost

These counts include unsuccessful sessions. Model input includes repeated context. Reference counts combine bootstrap material with later documentation or menu screens including observations and repeated requirements. Tool tokens include interactive replies. These categories overlap with model input. They should not be added to it. Seconds cover the bootstrap and interactions, excluding installation, setup, reopening and external grading.

| Fresh arm | Calls | Patches | Reference | Tool | Model input | Generated | Seconds | Tokens/pass | Seconds/pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Packet | 135 | 31 | 40,428 | 5,535 | 493,789 | 2,876 | 203.44 | No successes | No successes |
| Guide | 79 | 34 | 18,388 | 11,567 | 124,329 | 1,363 | 61.75 | 125,692 | 61.75 |
| Goal | 68 | 22 | 17,094 | 10,273 | 84,951 | 732 | 41.41 | 42,842 | 20.70 |

On the new cases the opening reference text cost 2,538 tokens per clean packet and 3,558 on upgrade. The live guide needed 57–60 tokens for a clean opening and 1,079 on upgrade. This excludes the common instructions and task. Packet incurred 49 guesses about operations, topics, edit modes or bindings on fresh tasks. The guided arms combined incurred one. A usable interface solved much of the command-discovery problem. It still left a difficult synthesis problem.

## Earlier exercises reported separately

| Repeat arm | Passed | First patch passes | Upgrades | Wrong commits | Reference | Model input | Generated | Seconds | Tokens/pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Packet | 0/8 | 0 | 0/4 | 0 | 26,377 | 350,564 | 1,695 | 141.12 | No successes |
| Guide | 4/8 | 4 | 2/4 | 3 | 9,765 | 46,992 | 668 | 26.69 | 11,915 |
| Goal | 7/8 | 6 | 3/4 | 0 | 12,396 | 69,175 | 556 | 35.61 | 9,962 |

The corresponding [011](011-results.md) totals were 0, 4 and 5. The releases, change history, schedule and worker conditions differ. No paired release improvement is inferred.

## Whole run and limits

The model was Qwen3 4B Q4_K_M under llama.cpp b13335 Vulkan with thinking disabled and no prompt cache. Across all sessions the 469 calls consumed 1,169,800 input and 7,890 generated tokens with zero cache hits. One reply was truncated. The interaction total was 510.01 s, including 489.31 s of model requests and 8.34 s of tool execution. Workspace setup consumed 94.68 s and reopening 68.41 s. Capture took 681.76 s including 6.25 s of startup. Separate external grading took 15.89 s. The later audit is outside the trial.

The worker reached 2,921 MiB resident. GPU memory across the device peaked at 4,763 MiB from 1,114 at the first sample. Trapezoidal integration over 1,333 device-wide samples spanning 682.04 s gives 29.27 Wh gross board energy. This includes other device activity and excludes CPU and other system consumption. Independent CPU correctness and analysis jobs ran during this exercise. Use times descriptively. No paid calls were made. Incremental wall energy, monetary cost, setup labor and autonomous installation remain unmeasured.

This public development study tests small authored repairs. It provides no comparison with another model or conventional language. Keep the guided interface available. **Do not treat a successful commit as evidence of requirement completeness.**

## Reproduction

Run from the [pinned candidate checkout](https://github.com/Bauda/Axiom/tree/d1eea9868fb241defff6c021389dc38c1e939666) with the controller and two wheels in the [protocol](054-design.md). The external study scripts live in a second checkout. To recompute the comparisons from the public files in this checkout run

```sh
python -m tools.candidate_stats research/054-attempts.csv --commits research/054-commits.csv
```

With a fresh private capture, run the following in the candidate checkout after all grades are sealed. Supply the absolute directory containing the study scripts in `STUDY`. The two aggregate CSV files contain no raw conversations or solution text.

```sh
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
python3 -P "$STUDY/candidate_behavior.py" "$RUN" commits.csv
python3 -P "$STUDY/candidate_stats.py" attempts.csv --commits commits.csv
```
