# 009 · Tool discovery failed on every scored task

**15 December 2026 · Development result.** [Design](009-design.md) · [Frozen runner](https://github.com/Bauda/Axiom/tree/045ec7bededc23147bd4b2f1822363f3737ab523) · [All 24 conversations, aggregate fields](009-attempts.csv)

A fresh Qwen3 4B Q4_K_M conversation could not complete any of the eight assigned repairs in any arm. The packet helped the model read definitions. Only one session published a change, and the standalone native program failed its independent behavioral check. A verified program can still implement the wrong requirement.

| Observation | Minimal help | Lookup | Full protocol packet |
| --- | ---: | ---: | ---: |
| Inspected the original draft | 0 | 4 | 6 |
| Verified the seeded failure | 0 | 3 | 3 |
| Requested patches | 0 | 33 | 47 |
| Verified final change | 0 | 0 | 1 |
| Committed | 0 | 0 | 1 |
| Correct committed result | 0 | 0 | 0 |
| First-patch / final workflow passes | 0 / 0 | 0 / 0 | 0 / 0 |
| Passes on four upgraded workspaces | 0 | 0 | 0 |
| Tool turns / error replies | 96 / 96 | 96 / 69 | 93 / 41 |
| Wrong symbol or operation guesses / stale handles | 0 / 0 | 0 / 0 | 15 / 2 |
| Extra lookups / truncations | 0 / 0 | 0 / 0 | 0 / 0 |
| Initial documentation tokens across eight tasks | 656 | 6,600 | 18,892 |
| Input / completion tokens across all turns | 47,796 / 1,565 | 144,862 / 4,146 | 275,667 / 2,325 |
| Interaction median / maximum seconds | 4.86 / 6.84 | 11.33 / 17.97 | 16.25 / 23.53 |
| Total interaction seconds | 39.89 | 95.69 | 129.81 |

The worker ran for 333.28 seconds including a 6.33-second warmup. Workspace setup including migrations took 35.46 seconds in total, fresh process checks took 25.23 and separate grading took 1.13. The model consumed 468,325 input tokens including repeated context and 8,036 generated tokens. All 285 calls reported zero reused prompt tokens. No finite cost per successful change. Whole-system power, money and operator time remain unmeasured. No paid calls.

## Diagnosis

In minimal help all 96 calls used the wrong field `operation` in place of `op`. Every one of the 33 lookup-arm patch attempts omitted `mode`. Providing optional retrieval did not lead to a single lookup. All 47 packet-arm patches selected the core prefix form. These are counts from private request records. The public file contains per-conversation counts without model text or handles. The unaided calibration on a teaching example did not predict these results.

The one commit was on the upgraded `tone` task. The model dropped the original transaction and returned to an earlier definition. The safety checks still applied. The new implementation met its weak postcondition but failed the exhaustive 256-input native oracle. All other conversations hit the turn ceiling. No failure was retried or discarded.

## Next test

Replace the generic command list with a compact set of legal actions for the current transaction. Let the model express edits as complete familiar function bodies. Test with and without constrained actions and keep the original workflow requirements. Report any work moved into the compiler. These are eight short tasks and only one conversation per condition. There is no general quality estimate.

Recompute the aggregate table from the repository root with `python -m eval.cold compare research/009-attempts.csv`. The [design](009-design.md) gives the isolated installations, model, order and commands for a fresh run.
