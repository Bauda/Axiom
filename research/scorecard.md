# Evidence ledger

## 2026-12-15 · Public development cases

[First contact](001-first-contact.md) found zero accepted answers in either one-shot local arm. This is a failure of the initial interface on 12 development tasks. These results have no frontier control.

[Projection study](002-projections.md) measured 0/12 constrained prefix passes and 4/12 mathematical passes. A subsequent syntax fix raised the retrospective replay to 10/12. The two familiar arithmetic modes were compared on the same generations.

[Prospective pilot](003-results.md) found an improvement over machine-width arithmetic on 40 fresh scalar development tasks. The same answers in Python tied. A conventional wrapper issue invalidated the original cross-language comparison. The diagnostic replay favored Python.

[Bounded synthesis](005-synthesis.md) produced verified native programs for 24 of 24 hand-authored development contracts. Direct equation extraction solved 9. Six further controls were correctly refused. Specification work is outside this count.

[Familiar function replay](006-functions.md) improved from 14 to 17 of 40 on the existing Python answers, tying the corrected Python control. This diagnostic reuses the 003 generations.

Run `python -m unittest discover -s tests -p test_exhaustive.py -v`. Of 32,896 ordered u8 pairs with the lower endpoint first, direct addition overflows on 16,384. Halving first loses a unit on 8,256. Adding half the gap to the lower endpoint has zero failures. This is exhaustive interpreter evidence for one small domain. It says nothing about model quality.

| Target | Current evidence |
| --- | --- |
| Local vs frontier success and cost | Unmeasured |
| Same model vs conventional tools, ablations | [035](035-results.md) after judge correction, concrete questions versus Python −9.17 pp [−20.00, +2.50]. Menu versus Python +4.17 [−14.17, +21.67]. Menu versus restricted calls +15.00 [+5.00, +25.00]. [031](031-results.md) ranked review versus located Python −2.50 pp [−13.33, +7.50]. [020](020-results.md) suggestions versus Python +3.33 pp [−5.00, 11.67]. Same choices in Python tied. [014](014-results.md) checked edits versus Python functions −17.5 pp [−28.3, −6.7]. Same replies versus Python −10.0 [−16.7, −4.2]. Earlier [007](007-results.md) compact comparison +10 [−7.5, 27.5]. |
| Time, energy, tokens and labor per change | 035 questions 23,785 tokens and 150.98 seconds per pass. Menu 7,839 and 49.56. Python 16,444 and 98.35. 031 ranked review 9,702 tokens and 54.20 stage seconds per pass. Located Python 7,193 and 39.15. 020 suggestions 9,800 tokens and 56.58 stage seconds per pass. Located Python 6,283 and 35.09. 014 Axiom helper 2,136.3 tokens and 18.579 stage seconds per pass. Python 1,401.3 and 11.727. 011 guide 7,156 and 4.99 interaction seconds on different tasks. Full-machine energy, money and labor unmeasured. |
| Native runtime and memory vs optimized Rust | [036](036-results.md) at dev31 across 56 settings, two clean checkouts. Kernel 0.988× [0.982, 0.993] and 0.995× [0.990, 1.000], process 0.970× [0.967, 0.972] and 0.967× [0.965, 0.969], peak RSS 0.907× and 0.907× against matched Rust. Worst kernel 1.187×. Largest RSS ratio against idiomatic Rust 1.217×. All seven suite tables reproduced including the required extension. One virtualized host. |
| Safety | Both examples proved over their full domains, with witness replay on bad edits. Run `axc verify examples/midpoint.ax` and `axc verify examples/retry.ax`. |
| Cold agent discovery, repair and commit | [054](054-results.md) dev31 installed wheel. New repairs 1/12 live guide, 2/12 with repeated request, 0/12 full packet. No new upgrade passed. Repeats 4/8, 7/8 and 0/8. See [011](011-results.md) and [009](009-results.md). |
| Warm incremental p95 on 10,000 definitions | [010](010-leaf.md) Windows leaf check 1.813 ms, verification 7.648 ms. WSL2 0.966 and 6.087 ms. [High fan-out](010-fanout.md) Windows check 0.242 ms, proof 98.40 ms, total 248.80 ms. WSL2 0.205 / 66.41 / 178.80 ms. |
| Replicated advantage | Unmeasured |

Both `axc demo midpoint` and `axc demo retry` compared 4,145 native executions each to the evaluator and unbounded reference on Windows x86-64. Zero mismatches. Reversed inputs triggered 2,061 midpoint precondition rejections. The native u8 regression also checks all 65,536 pairs. These checks cover one backend and a limited corpus.

[Prospective study 007](007-results.md) found 12/40 compact Axiom, 8/40 compact Python and 13/40 Python using Axiom's generated edits with a simple fallback. No demonstrated language advantage.

## Next tests

1. Check safety, non-vacuity and functional correctness over complete machine domains. Replay counterexamples.
2. Execute native artifacts and compare with independent oracles.
3. Investigate contract-directed synthesis and ambiguity. Compare fresh local agents on public tasks before locking any study.

[008 decoding diagnostics](008-results.md) record one lost response out of 320. The registered comparison is ineligible. In intact views, complete Python functions with bounded reasoning passed 25 of 40. Greedy Axiom with a grammar passed 7 of 40, identical to the Python fallback on those same answers. A [compiler replay](008-results.md#compiler-follow-up) improved retention of full reasoning answers from 20 to 24 of those 25 passes.

[012 capacity diagnostic](012-capacity.md) found that combining three existing proposals by output agreement patterns cannot cover more tasks than perfect whole-program selection on the 008 development inputs. Both optimistic upper bounds were 27/40. Neither is a measured agent success rate.

[013 replay](013-replay.md) verified 54 of 108 recorded guided writes, up from 38. All 16 newly accepted writes passed exhaustive behavior checks, with three distinct first attempts. No new model results.

[015 stream boundary](015-frames.md) checked 4,799,492 native decoder results across Windows and Linux with zero differences. The GCC-instrumented C drivers matched 300,636 replies. The generated object code was tested separately from C instrumentation.

[016 stateful histories](016-histories.md) compared 60,076 application records per execution on Windows and Linux. Both native optimization levels and the independent machine matched application-specific oracles. All three deliberately wrong variants passed their partial contracts and failed external behavior checks.

[017 protocol upgrades](017-upgrades.md) proved preservation at explicit defaults for all three applications, rejected all three inverted defaults and found zero differences on 1,435 translated legacy events and eight feature examples per host. Two actual journal migrations retained all 1,076 admitted records.

[018 local memory](018-cache.md) cut mean peak server working set by 53.3% in an ABBA test with fixed one-digit replies. The new worker disables host-side prompt storage. Previous trials retain their measured resource costs.

[019 guard search](019-policy.md) increased target coverage from 6/10 to 10/10 and first-choice accuracy from 5/10 to 7/10 on known calibration cases. Screening and full checks gave identical menus. The model's ability to select a correct option on new applications is a separate question.

[020 stateful decisions](020-results.md) measured 16/120 with suggestions and contrasting histories, 12/120 writing a condition in Python and 21/120 with the location hint alone in Python. Checking all 198 offered choices showed only 15 of 40 requests could be solved by selection. An automatic first choice passed five.

[021 compatibility replay](021-replay.md) recovered 23 previously correct Python replies at the checked boundary, from 102/360 to 125/360 with zero losses. The primary replay reached 58/120 versus the separate Python baseline at 67/120. Original trial outcomes remain unchanged.

[022 services](022-results.md) found better transition times relative to Rust after removing proved assertions, with little effect on end-to-end ratios. The UTF-8 frame test was up to 4.042× slower in the proof-guided build. Both 40-round runs and their hardware counter data are available.

[023 binary sequence proofs](023-results.md) resolved 375/375 checks versus 281 with the solver-only strategy, +25.1 pp [20.8, 29.6] on 125 generated program families. The 500 ms comparison includes valid and mutated checks. Independent native cross-checks found zero differences in 2,040 Linux invocations and 510 Windows invocations.

[024 binary comparison](024-results.md) retained 4,800 valid samples. The large stable grouping case used up to 1.397× idiomatic Rust peak RSS. Sorting repeated values took up to 2.856× idiomatic kernel time.

[025 hosted comparison planning](025-planning.md) uses the 014 local pilot as a dispersion proxy. At the observed variance, 80% power to exclude a loss over three percentage points at a true tie would require about 1,540 independent tasks, before additional clustering. The hosted transports have offline tests only. No paid calls.

[026 exception search](026-results.md) improved first-choice accuracy from 5/40 to 18/40 and six-option coverage from 15/40 to 34/40. The size-only ranking placed just one correct answer first. The same 40 development requests were used for design and scoring.

[027 state and text](027-results.md) reduced the previous worst frame ratio of 4.042× to 0.979× against the original Rust loop and 1.008× against a new scalar decoder. The worst latency ratio across 44 workloads and both sessions was 1.175×. Each session retained 5,280 latency samples.

## 2026-12-16 · Public development cases

[028 binary performance](028-results.md) reduced large repeated sort time from 2.708× to 0.409× and 0.375× idiomatic Rust. Large wide grouping RSS fell from 1.397× to 0.795×. Both 40-round runs met aggregate targets on this host. One workload remained noisy.

[029 path-based guard repair](029-results.md) put correct edits first on 26 of the same 40 requests, up from 18. Six choices covered 38. The paired first-choice change was +20.0 percentage points [7.5, 35.0]. On the larger service examples coverage fell from 10/10 to 6/10, so `--local` remains available. These are compiler results without model selection.

[030 Marv](030-marv.md) matched all 102,520 independently specified transitions in the 020 corpus, including the original versions. This covers the control adapter only.

[031 ranked review](031-results.md) passed 16/120 versus 19/120 with located Python. On 40 new changes, taking the first suggestion alone solved 15. Qwen's review lost 43 correct decisions and gained 14 across three seeds, −24.17 pp [−46.67, −1.67]. The identical choices in Python tied. Shuffling gave 37/120. The model chose the recommended first edit in only 6 of 117 available reviews.

[032 module assembly](032-results.md) solved 48/48 engineered compositions with targeted proof feedback, 24/48 with output-only merging and 47/48 with a simple equation preference. Two other controls also got all 48. All 17,340 native cases matched. This measures a compiler using supplied contracts.

[033 hypothetical tests](033-results.md) kept 80/80 verified module compositions with 86.1% fewer candidate applications than full structural refinement. Equation preference alone solved 63/80. All 19,048 inputs matched external execution. The shipped command is `axc module compose`.

[034 example-guided calls](034-results.md) kept first-choice correctness at 65/120. Mixed probes raised coverage in six choices from 69 to 112, +35.83 pp [20.83, 51.67]. All 87,572 native results agreed with the interpreter. Seven tasks still selected wrong code even with perfect answers to the generated questions.

[037 checked distance](037-results.md) recovered two scorekeeper edits without losing any of the 49 original passes across 360 historical edits. All 65,536 byte pairs agreed on both hosts in the interpreter and three native builds. Prior model scores stand.

[038 imperfect drafts](038-results.md) lost 6.25 pp [−15.83, +3.33] against using the compiler's first proposal alone. It recovered 26 and lost 41 of the 240 historical attempts. Of 78 drafts that passed verification and the public tests, only 39 passed the independent tables.

[039](039-results.md) evaluated the compiler alone on 80 known changes. Relative comparisons raised six-choice coverage from 63 to 76 (+16.25 points [6.25, 26.25]). First choices rose from 41 to 47 (+7.50 [−1.25, 17.50]). The service test lost a success. The new strategy is opt-in. No model or frontier advantage follows from menu coverage.

[041](041-results.md) resolved 137/137 complete flow proof jobs on Windows and on Linux under WSL2. Direct queries resolved 124 and 130 respectively. Alert verification times were 0.382× [0.348, 0.415] and 0.468× [0.427, 0.514] direct. The 24 rare failures across hosts still required unrestricted queries. The earlier [040](040-results.md) variant failed a diagnostic criterion.

[042](042-results.md) compared 108 verified module refactorings, hidden helper differences and visible changes. Caller reasoning resolved 108 on both hosts, versus 68 on Linux and 67 on Windows with bounded symbolic expansion. The interpreter and isolated native entry points agreed with all 2,592 external table entries.

[043](043-results.md) used the previous implementation to replace two APIs together across 20 projects with two layouts each. Adaptive search solved 40/40 on each system. Enumerating all trees solved 35 on Windows and 36 on Linux. Both paired intervals against this stronger control include zero. All 3,543,056 results per execution path matched the independent formulas. This comparison involved no model.

[044](044-design.md) migrated both dependencies in all 20 new projects. The conventional exhaustive control chose the same adapters as Axiom and was faster on these byte inputs. The agent comparison includes both methods.

[045](045-hosted.md) adds a budgeted hosted development comparison on the same public migration tasks. Offline checks cover paired allocation, metering, interruption and replay. No hosted request was made. Both the frontier score and the all-in cost ratio remain unmeasured.

[047](047-results.md) found naming compound factors more reliable than an interval proof alone. [048](048-results.md) settled 48/48 new and 48/48 previous multiplication programs on both hosts using certified bounds, attainable endpoint checks and named fallback. On the new set time was 0.240× [0.104, 0.491] and 0.172× [0.083, 0.344] naming alone. These are verifier times.

[049](049-results.md) proved or replayed 48/48 nested arithmetic cases on both hosts. Ratios of verifier time to the previous policy were 0.103 [0.084, 0.143] on Windows and 0.094 [0.077, 0.133] on Linux. Both earlier unknowns cleared. All 768 generated definitions passed with zero mismatches across 1,333,608 native comparisons.

[050](050-results.md) restored native checks for mathematical preconditions within conservative 256-bit bounds. Zero differences in 500,940 native comparisons per host on 65 entry checks. The original migration build failed after 111 entries. All 294 passed in the full rerun.

[046](046-results.md) inferred extra API arguments on 46/48 projects and layouts on each system. Full proposals fell from 226 / 221 to 97 / 97 compared with plain fitting. Quality difference +8.33 points [0, 20.83]. The quantified control handled 46 on Windows and all 48 on Linux. All 294 native programs passed after [050](050-results.md).

[051](051-results.md) completed 48/48 sparse and multivariate migrations on each system using a quantified retry, +16.67 points [4.17, 33.33] versus bisection. Time increased 7.6% / 5.8%. Direct neighbor search missed its primary quality threshold. The retry also completed all 48 prior migrations on each system. All 4,024,680 inputs per execution path matched.

[035](035-results.md) recovered all 720 attempts after an explicit Python result check stopped the original judge. Questions passed 15/120, Python 26, Rust 30, menu review 31. The 218 checked options covered only 22/40 tasks. Across the other 18 requests neither choosing an option nor entering an expression in the menu arm earned a pass. Every final Axiom decision tested on the full domain transferred to ordinary Python.

[052](052-results.md) tested sparse migrations on known projects. Advisory SMT probes used 64 versus 281 proposals on Windows and 63 versus 257 on Linux. All 48 attempts completed on each system. Fallback timed out once on Linux. The full-sample times depend heavily on one difficult project.

[053](053-results.md) reuses the known 035 tasks. Primary Axiom call hints solved 33/120 versus 31 with review, +1.67 points [−11.67, +13.33]. Secondary Python hints solved 45 for 2,592 tokens and 21.36 reconstructed seconds per pass. The difference from review was +11.67 [−7.50, +28.33]. The smaller search tied the total and the larger pool reached seven otherwise inaccessible passes. Fresh replication pending.

[055](055-results.md) tested 30 new migrations in two layouts. Advisory neighboring-input probes with direct SMT proved all 60 on both systems versus 57 and 58. Proposal ratios were 0.350 [0.168, 0.604] and 0.345 [0.173, 0.593]. All 96 earlier layouts passed on each system. Across these checks the interpreter and native code each matched 5,005,614 results.

[057](057-results.md) replayed 33 completed edits. Six simple inputs exposed 14/15 incorrect guided edits on the newer exercises. Contrast exposed all 15 versus 12 for Spread, +20 points [0, +50]. The reader must still recognize the mistake and fix it.

[059](059-results.md) used the first 120 Python drafts from 035. Combining bottom-up and bounded top-down search solved 54 versus 45 for the original larger pool, +7.50 points [0, +15]. The gain over historical interactive Python was +23.33 [+8.33, +39.17]. No new inference or equal-assistance control. The primary lower bound missed the adoption rule.

[061](061-design.md) reconstructs all 469 ordered choices from 039. The offline tokenizer checked 938 prompts with 376,233 prefix tokens and 21,012 scored tokens. Prediction quality and cost are pending.

[062](062-design.md) admitted 250 original and intended program variants across Python, Rust, Marv and two Axiom presentations. All 512,600 transition comparisons passed. These repeat cases across presentations. The public-example checks also accepted all 200 translations of the compiler's first proposals. Model quality and the full independent checks of those proposals remain pending.

[063](063-results.md) proved 24/24 valid stream rewrites versus 12 for storage relations alone and replayed 24/24 faults. Guarded and optimized programs matched all 678 checks per host. Windows p95 of 2.604 seconds missed the adoption bound. Linux p95 was 1.834 seconds.

[065 stage ordering](065-results.md) found 650 feasible requests in a finite population of 1,200. Even a perfect adjacent-swap verifier can reach only 236. The 414 additional cases include 21 in stateful families. This is a reachability bound for the generated programs. A practical search and local-model comparison remain open.
