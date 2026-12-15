# 011 · The command menu recovered four of eight new repairs

**15 December 2026 · Development result.** [Protocol](011-design.md) · [Frozen source](https://github.com/Bauda/Axiom/tree/856e54af50541ec3747a1550945af58332a90c5d) · [All 64 sessions](011-attempts.csv)

A fresh local Qwen3 4B Q4_K_M conversation completed four of eight new tasks with the installed command menu. The full JSON documentation packet completed zero. The guide saved 90.4% of metered tokens on this batch. The menu exposes the next legal actions, renders current scope and supplies a familiar function editor. The client tracks live references and the model must still issue each command. This tests that combined interface. It does not isolate a syntax effect.

## Eight new tasks

| Count or cost across eight sessions | Packet | Guide | Guide with grammar | Guide with repeated request |
| --- | ---: | ---: | ---: | ---: |
| Inspected / diagnosed seed | 0 / 0 | 8 / 8 | 8 / 8 | 8 / 8 |
| Verified final draft / committed | 0 / 0 | 7 / 7 | 7 / 7 | 6 / 6 |
| First-patch / final workflow passes | 0 / 0 | 4 / 4 | 3 / 3 | 4 / 5 |
| Passes on four upgraded workspaces | 0 | 2 | 1 | 2 |
| Incorrect commits / exhausted / aborted | 0 / 8 / 0 | 3 / 0 / 1 | 4 / 0 / 1 | 1 / 2 / 0 |
| Native input comparisons | 0 | 132,368 | 132,368 | 131,856 |
| Turns / attempted edits / error replies | 96 / 22 / 84 | 43 / 12 / 5 | 43 / 12 / 5 | 55 / 22 / 16 |
| Symbol or operation guesses / stale handles | 37 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Extra lookups / documentation tokens | 18 / 21,174 | 0 / 6,315 | 0 / 6,318 | 0 / 10,557 |
| Input / completion tokens | 296,366 / 1,524 | 28,248 / 377 | 28,255 / 377 | 59,149 / 791 |
| Metered tokens per pass, all failures charged | No passes | 7,156 | 9,544 | 11,988 |
| Median / maximum interaction seconds | 14.38 / 18.68 | 2.02 / 5.09 | 1.98 / 4.92 | 2.29 / 23.43 |
| Total interaction seconds | 120.21 | 19.95 | 19.06 | 50.97 |
| Interaction seconds per pass | No passes | 4.99 | 6.35 | 10.19 |
| Seconds per pass charging each failure 90 s | No passes | 91.95 | 151.84 | 56.05 |
| Total setup, interaction, reopen and grading seconds | 141.26 | 45.64 | 43.91 | 74.53 |

These are eight pairs, one run per cell, self-authored and public. The primary comparison gained four passes and lost none. The two secondary interventions each changed one pass relative to guide. Grammar lost the inclusive threshold in escalation. Repeating the request recovered the transport priority case. The results are descriptive. No conventional, frontier or independent holdout comparison was made.

Examples of failures matter here. A verified distance function returned 31 for inputs 0 and 1. A bit selector mapped 16 in the upper bank to 0. The expected outputs are 1 for both. The postconditions constrain the ranges but leave these choices open. The repeated-request arm also incurred five solver timeouts in a single bit-edit session. That session reached the turn limit.

## Eight reused tasks from 009

| Count or cost | Packet | Guide | Grammar | Repeated request |
| --- | ---: | ---: | ---: | ---: |
| Inspected / diagnosed seed | 0 / 0 | 8 / 8 | 8 / 8 | 8 / 8 |
| Verified and committed / wrong | 0 / 0 | 6 / 1 | 6 / 1 | 6 / 1 |
| First-patch / final passes | 0 / 0 | 5 / 5 | 5 / 5 | 4 / 5 |
| Upgraded passes | 0 | 2 | 2 | 2 |
| Turns / edits / errors | 96 / 24 / 85 | 54 / 15 / 9 | 54 / 22 / 16 | 55 / 25 / 19 |
| Guesses / stale handles | 25 / 1 | 0 / 0 | 0 / 0 | 8 / 0 |
| Lookups / documentation tokens | 9 / 20,899 | 0 / 8,655 | 0 / 8,647 | 0 / 9,319 |
| Input / completion tokens | 292,719 / 1,580 | 49,889 / 526 | 50,478 / 739 | 52,173 / 585 |
| Total / median interaction seconds | 119.62 / 13.88 | 27.14 / 2.03 | 29.13 / 1.97 | 27.82 / 2.05 |

Across both sets the packet made 75 redundant attempts to begin an active transaction. All 48 guided conversations inspected the target and observed the seeded diagnostic. Grammar consumed 9,361 bytes of decoder rules. It constrained the command, leaving the code payload open. Five payloads under grammar failed syntax checks. Twenty of the 22 syntax diagnostics across all arms involved membership in a set literal, outside this compiler version's projection. No calls were truncated.

## Accounting and action

All 496 calls reported zero reused prompt tokens. Total input 857,277 tokens and completion 6,499. Initial packet materials alone took 40,944 tokens across 16 sessions. Each guided arm started with 2,051 across its 16 sessions. Documentation counts in the tables also charge all subsequent guide screens including observations and, where applicable, the repeated request. They overlap with tool output and metered model input. The owner separately prepared one broken transaction with one editable target and one read-only dependency. The model was asked to use the installed tool. Independent installation and authority setup by the model were outside scope.

Worker elapsed 589.25 s including 6.22 s startup, setup 97.39 s, interaction 413.91 s and reopen 69.51 s. Separate grading took 18.98 s and ran 401,224 comparisons across 38 commits. The worker's peak resident memory was about 6,996 MiB. Sampled device-wide GPU memory peaked at 4,743 MiB from 1,098 MiB at first sample. No paid calls. Whole-system energy, monetary cost and operator labor remain unmeasured.

Prefer the live guide for a single authorized repair. Keep the lower-level protocol for custom clients. Repeating the request helped one additional fresh task at higher cost. Test that choice on more tasks before making it the default. Improve finite-domain verification and literal membership. Investigate how to expose differences between requested and implemented behavior without giving the model grader data.

Recompute both tables' core counts and token costs with `python -m eval.guided compare research/011-attempts.csv`. The [design](011-design.md) records installation, budget and reproduction commands. Diagnostic breakdowns and hardware measurements derive from the private run. Raw exchanges and handles are excluded.
