# 031 · Can a small model improve a ranked repair?

**16 December 2026 · Prospective development protocol.** [Previous model study](020-results.md) · [Ranking already released](029-results.md) · [Marv gate](030-marv.md)

The original menu often lacked a correct edit. On those same tasks the path-based ranking put a correct edit first 26 times out of 40. On larger services it lost coverage. Does the ranking transfer to new applications? Is it worth paying for an agent to reconsider the first proposal?

## Decision

The primary result is **Axiom with ranked review minus located Python**, in success percentage points. Python with affected labels was the strongest local conventional condition in 020. Predict a positive difference and require the lower endpoint of the paired two-sided 95% interval to exceed zero. Report local time and token ratios per success, including failures. This is a one-decision test of assistance. It cannot establish a full workflow or language advantage.

Measure the compiler's automatic first choice and six-choice coverage independently on all tasks. Count empty menus as zero for both. Compare review with automatic first choice on tasks with choices and overall. Adopt model review as a default only if it improves on first choice by at least five observed percentage points with a strictly positive lower confidence bound. Otherwise prioritize the deterministic proposal and test what evidence could improve it. An incorrect suggestion still needs rejection, even if verified. No automatic application to a user's work follows from this experiment.

For attribution, replay the identical ranked choices in ordinary Python. A win retained there counts as shared tool assistance. Also compare with the same direct Python output via Axiom's checked familiar expression editor. Additional contrasts are exploratory.

## New tasks and fixed budgets

Use ten new applications, two in each of editing, scheduling, catalog management, data transformation and play. Four independent English change requests per application start from the original version. Include a short public history exposing a difference and a separate preservation example when available. Change one decision only. All candidates see the same inputs, valid ranges, row constraints, descriptions, outputs, assignments, decision order, request and examples. No target, hidden result or graded feedback goes into generation. Keep all forty tasks, including requests where no correct proposal is available. The authors know the targets. These are fresh **development** applications, outside any independent evaluation.

Before inference, check every valid state and event in the original and revised versions against direct functional oracles. Require exact agreement of the interpreter and four isolated execution paths, rejection of the unchanged implementation and at least one transition retained on every task. Correct defects in fixtures before freezing. Use the already shipped dev19 search and its default settings. Do not tune it on these tasks.

| Request | Action | Execution |
| --- | --- | --- |
| Python | One labeled Python guard with location hints | Ordinary Python and Axiom familiar expressions |
| Rust | Same task with Rust guard and location hints | Rust |
| Marv | Same task with Marv guard and location hints | Marv |
| Ranked | Review ordered choices, retain the first unless the request favors another | Axiom and ordinary Python |
| Shuffled | Same choices in a fixed random order, no ranking advice | Axiom |
| Quick | Same ranked review with a constrained digit and no thinking | Axiom |

Each menu has up to six proposed replacements, with the original code in a Python projection. Omit hypothetical predictions from all three to isolate order and review advice. When no choice exists, ask for a located Python expression and score in the specified environment. Every arm receives one generation and one final candidate. All hypotheses, oracles and prepared assistance are frozen before the first request. The direct editors do not receive prewritten repairs. The ordinary Python replay of ranked choices controls for that difference. No arm receives a retry.

Use Qwen3 4B Q4_K_M locally via the bounded b13335 Vulkan worker from [018](018-cache.md). Shuffle tasks and rotate requests within task in each of three passes with seeds 310319, 310331 and 310337. Use the 020 reasoning sampler with 512 thinking and 256 additional tokens for all except quick. Quick uses the no-thinking sample profile with a 256-token ceiling and a legal digit grammar whenever there is a choice. Limit each request to 60 seconds and combined stages to 90 seconds. Charge full public assistance preparation per attempt, even if precomputed. Include fresh verification on save. No hosted calls. A claimed request is never reissued. A missing receipt, infrastructure failure or missing meter disqualifies the complete comparison. Report any such losses separately.

Seal all 720 responses before evaluation. Score each against the entire transition table, including fields omitted from the visible reply. Record compile, format, timeout, behavior, missed changes and regressions. Use successful attempts divided by 120 per condition and show each family and seed. Average the three attempts within each task, then group all four tasks from each application. Use 10,000 paired bootstrap resamples of ten whole applications with seed 31037. Repeat within family as a sensitivity check. Include all failed attempts in token and stage time ratios. Report deadline-charged failures separately and leave unmetered monetary, labor and whole-system energy values unknown. Absolute uncertainty is substantial with only ten application clusters.

## Admission and reproduction

[Public applications](031-public.json) · [Tables](031-admission.csv) · [Assistance](031-menus.json) · [Messages](../eval/review/study.py) · [Judge](../eval/review/grading.py)

The ten original programs and 40 revisions passed exhaustive agreement. Each path saw 11,704 starting transitions and 46,816 revised ones, including 1,637 changed and 45,179 retained. All 40 public differences failed on the original. Each task also has a separately checked preservation history.

The frozen schedule digest is `efa2673b7a7233b4e963cca820828a888d024580a270dbb03ef8e2e9b4b07c7c`. The source digest via `digest("study-sources", sources(study))` is `8707f0ccce844cc9ba452651abd7d9167dc7d092421e3df1eba4da7a68a04f64`. Rebuilding assistance in Windows and Linux yielded the same semantic digest `710195a822733690a1e35248540afa65d746d2aec83838dfcea227f56b7a6845`. Cold assistance times in the committed files were measured on Windows. The 40 searches totaled 15.698 seconds. Location only took 1.989 seconds. These stages include solver work. Choice arms pay for the entire search including unused probes. The scoring stages include rechecking a saved choice, compilation and execution where applicable. Token and stage time ratios use `by_application.axiom-ranked/python-located.all_apps`. They exclude shared task authoring, prompt rendering, worker startup, logging, transport between hosts and oracle preparation.

Use the commit introducing this protocol. Keep committed menus for capture. Regenerate to separate paths for audits. Use the [Marv setup](../eval/marv/README.md) on the Linux judge host. The renderer and candidate-facing model worker need no access to the oracle. The trusted trial coordinator fingerprints the sources and provides only the public messages and generation settings to the worker. Store private replies outside Git.

```sh
python3 -m eval.review.admission ../public.json ../admit.csv
cmp ../admit.csv research/031-admission.csv
cmp ../public.json research/031-public.json
python -m eval.policies.materials ../menus.json --public research/031-public.json
python -m eval.trial --study review plan
python -m eval.trial --study review run SERVER MODEL ../review
# Only after interruption on the same host
python -m eval.trial --study review resume SERVER MODEL ../review
python3 -m eval.trial --study review score ../review
python3 -m eval.trial --study review report ../review ../attempts.csv
python -m eval.trial --study review compare ../attempts.csv
python -m eval.session_report ../attempts.csv --private ../review
python3 -m eval.review.capacity ../attempts.csv ../capacity.csv --collect
```

The plan covers 720 requests, 960 views, an estimated 625,582 input tokens, at most 491,520 generated tokens, a planning allowance of 7,008 seconds excluding grading, about 96 MiB of private records and a zero spending cap. The only post-capture analysis of all candidate ranks is a separate diagnostic. It cannot change a submitted answer.
