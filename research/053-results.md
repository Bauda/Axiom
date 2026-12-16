# 053 · Can a first draft help even when the program is wrong?

**16 December 2026** · [Protocol](https://github.com/Bauda/Axiom/blob/4902308cd0416192a4146212d34321f2f515f5ad/research/053-design.md) · [Frozen replay](https://github.com/Bauda/Axiom/tree/0b046d192b0e79b7c5489df7a7d22d807676c4d7) · [All 1,520 selections](053-outcomes.csv) · [Original requests](035-public.json) · [Original replies scored in 035](035-results.md)

**The primary method missed its target.** Reading call relationships from Qwen's first Axiom draft solved 33/120, against 31/120 for interactive menu review. The paired difference was +1.67 percentage points [−11.67, +13.33]. It used 44.2% [22.8%, 80.1%] of review's tokens per success, with failures included. The registered aim was a gain of at least five points and a positive lower bound.

A secondary result changes the next test. **The same method using first Python drafts solved 45/120.** In 29 of those successes the original agent never passed the two public examples in Python. A familiar way of expressing the dependency structure may help the model, even when it cannot produce a complete working solution. Ten original Python successes were lost. The score is a replay on known public cases and the strongest method was selected after examining several. It merits a fresh test.

## What the compiler saw

Take only the first visible edit from each of three direct editor arms in 035. Retain the original token and timing charges, including reasoning tokens. Match the names of actual inputs and library calls. For example, `pack(scale(x), y)` and `scale(pack(x, y))` use the same names in different relationships. The links method compares names plus directed parent-child pairs. It ignores argument positions. It can read an incomplete expression. The scorer never runs the draft. It sees neither the original verdicts nor the private evaluation tables when selecting a program.

The compiler considers typed programs that match the same two public examples. Try up to 48 in descending score order, breaking ties in original generation order. Stop at the first composition that passes the full verifier and replays the examples. The ordinary verifier remains the authority for safety. The larger search matched between 2 and 1,275 expressions per task, median 46. It hit the 24,576-term limit on 37 of 40 requests, exhausting the available search on three. The original short menu held at most six verified options. No new model calls were made.

[Selection](../eval/hints/choose.py) sealed all decisions before the [grader](../eval/hints/grade.py) opened the behavior tables. All 1,520 selections proved within budget. The independent evaluator graded 376 distinct task and snapshot pairs over 458,824 input checks in each of the interpreter and isolated executable. Output digests agreed. Across all controls 458 decisions were right and 1,062 were wrong. These correlated decisions include repeated controls, so the aggregate is a completeness check. A successful proof and two examples leave extensive ambiguity.

## Every alternative

Each row with a model has 120 attempts on 40 requests in ten projects, three seeds per request. Unique counts requests with at least one pass. Outside counts successful attempts where no original menu option was correct. Gains and losses compare each attempt with the original first choice on that request. Each deterministic control ran once per task. The first choice would solve 27/120 if repeated three times.

| Draft | Rule | Passed | Unique | Outside | Gained | Lost | Tokens/pass | Seconds/pass |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| None | First | 9/40 | 9 | 0 | 0 | 0 | 0 | 6.00 |
| None | Request keywords | 6/40 | 6 | 0 | 2 | 5 | 0 | 10.95 |
| Axiom | Short menu links | 35 | 14 | 0 | 19 | 11 | 3,266 | 26.25 |
| Axiom | Names | 28 | 14 | 3 | 16 | 15 | 4,083 | 33.99 |
| Axiom | Order | 35 | 17 | 6 | 22 | 14 | 3,266 | 27.22 |
| Axiom | Links | 33 | 16 | 7 | 20 | 14 | 3,464 | 28.84 |
| Python | Short menu links | 45 | 19 | 0 | 24 | 6 | 2,592 | 20.61 |
| Python | Names | 34 | 14 | 3 | 17 | 10 | 3,430 | 28.27 |
| Python | Order | 34 | 17 | 6 | 19 | 12 | 3,430 | 28.32 |
| Python | Links | 45 | 20 | 7 | 26 | 8 | 2,592 | 21.36 |
| Rust | Short menu links | 42 | 17 | 0 | 22 | 7 | 2,789 | 21.85 |
| Rust | Names | 35 | 16 | 3 | 19 | 11 | 3,347 | 27.17 |
| Rust | Order | 33 | 18 | 8 | 23 | 17 | 3,550 | 28.84 |
| Rust | Links | 44 | 21 | 9 | 28 | 11 | 2,663 | 21.61 |

Names uses set overlap. Order uses the longest common subsequence of names in preorder. Short menu links uses precisely the same signal as links on the original smaller list. The request-keywords baseline lowercases the description and recognizes exact names. Three request texts, one Python draft and three Rust drafts contained no recognized names. Empty evidence keeps the original ordering.

## Paired differences

Resample ten applications with replacement 10,000 times, seed 530719. Retain all four related requests and all seeds for each selected application. Values are percentage points with paired 95% intervals. The comparisons with the model's own conventional editor and the detailed crossover counts are supplementary diagnostics. There is no adjustment for method selection.

| Contrast | Difference | Gains / losses by attempt |
| --- | ---: | ---: |
| Axiom links vs menu review | +1.67 [−11.67, +13.33] | 15 / 13 |
| Axiom links vs manual Axiom | +16.67 [+7.50, +25.83] | 22 / 2 |
| Axiom links vs ordinary Rust | +2.50 [−11.67, +15.00] | 17 / 14 |
| Axiom links vs automatic first | +5.00 [−10.00, +20.00] | 20 / 14 |
| Python links vs menu review | +11.67 [−7.50, +28.33] | 26 / 12 |
| Python links vs ordinary Python | +15.83 [−5.00, +37.50] | 29 / 10 |
| Python links vs Python short menu links | 0.00 [−9.17, +10.00] | 7 / 7 |
| Rust links vs menu review | +10.83 [−5.00, +26.67] | 25 / 12 |
| Rust links vs ordinary Rust | +11.67 [−6.67, +30.83] | 23 / 9 |

The original direct Axiom, Python and Rust arms solved 13, 26 and 30 attempts respectively. The original review solved 31. Python and Rust hints clear the **development follow-up** threshold of at least 37 successes, at least one success outside the original menu and no increase in total tokens per success. Neither shows a positive lower bound against review. Axiom hints did better with the simpler order rule than with links. For Python, the smaller pool tied the best observed total with less compiler work. Prefer the smaller intervention when comparable. Retain the larger search in a new ablation because it reached seven otherwise inaccessible successes. Avoid promoting any method to a default based on this study.

## Work charged to the decision

Count the original first turn, preparation, ranking and proof plus external grading. Charge every retry inside the search, every unsuccessful attempt and the full measured check of a reused snapshot. The full pools actually took 30.32 s to prepare across 40 tasks and the 376 independent checks took 283.90 s. The per-arm totals charge the work anew for each of the 120 attempts. Short menu preparation uses the original measured preparation time. The 90-second limit applied to each decision. No method required a second model call. No model session startup was added. This is a reconstructed cost from a mixed workload, with CPU validation jobs running on the replay host. It cannot establish a live latency or energy advantage.

| Full links | Input tokens | Generated | Visible in answer | Final proposals checked | Solver calls | Search s including preparation | Grade s | Charged s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Axiom | 47,430 | 66,896 | 4,986 | 124 | 13,335 | 104.53 | 93.66 | 951.68 |
| Python | 47,430 | 69,207 | 7,287 | 128 | 13,558 | 104.99 | 92.69 | 961.25 |
| Rust | 48,966 | 68,190 | 6,153 | 125 | 13,381 | 104.61 | 92.57 | 950.80 |

The original menu consumed 7,839 tokens and 49.56 stage seconds per success. Relative tokens and seconds per success for Python links were 0.331 [0.156, 0.687] and 0.431 [0.205, 0.889]. Rust links used 0.340 [0.164, 0.633] and 0.436 [0.211, 0.809]. The primary Axiom source used 0.442 [0.228, 0.801] and 0.582 [0.302, 1.049]. Monetary cost, incremental system energy and per-task human work are unknown.

## Reproduction and limits

The [public grader](../eval/hints/report.py) checks identities, charges, outcomes, shared grade and pool consistency, coverage and first-choice labels against the 035 observations. Recompute the registered statistics and the later [supplement](../eval/hints/followup.py) from a checkout containing these files.

```sh
python -m eval.hints.report research/053-outcomes.csv
python -m eval.hints.followup research/053-outcomes.csv
```

The public CSV excludes answers and source expressions. It supports recalculation of rates, contrasts and cost. It cannot authenticate the original private conversations. To repeat selection, collect a new run under [035](035-design.md) on its [frozen source](https://github.com/Bauda/Axiom/tree/8211014b64045f5dd2c7fb0e0042f56b455d9c3b). Set `REPLAY` to an absolute path to the [053 implementation](https://github.com/Bauda/Axiom/tree/0b046d192b0e79b7c5489df7a7d22d807676c4d7) and use fresh private paths outside both checkouts. Run the first command in the 035 tree. Keep the evaluator dependencies available in both. The new attempts require their own original baseline CSV when computing comparisons.

```sh
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 -P "$REPLAY/eval/hints/extract.py" "$RUN" "$GUIDES"
cd "$REPLAY"
python3 -m eval.hints.choose "$GUIDES" "$DECISIONS"
python3 -m eval.hints.grade "$DECISIONS" "$CSV"
```

The original 035 order and recorded receipt chain were checked before selection. The new study should give ordinary Python the same ranking assistance as a separate arm. If it gets the same results, the intervention may transfer across languages. No language or frontier advantage follows from this replay.

## Installed integration check

Development version 0.1.0.dev33 adds [optional hint advice](../spec/modules.md#read-a-rough-draft) over the existing menu. No default changes. The compiler returns the original option IDs, behavior tree, all best matches and a preference for the first positive match in a tie. A command with no recognized overlap returns no preference. The replay control uses its original first option fallback in that case.

The Windows wheel installed in an isolated CPython 3.13 environment reproduced **360/360** short-menu selections from the frozen first replies. There were 310 unique preferences, 46 ties and four no-overlap cases. The checker used the installed dispatcher in-process, keeping private drafts off the command line. In a separate Linux run, every one of the 218 original options was among its own highest matches. All 40 menus and behavior trees stayed identical. These checks establish implementation agreement. They add no new model observations.

Run `python -m eval.hints.recheck` for the public check. With the original private first replies, the optional `--guides FILE` mode also verifies every first-reply selection against the sealed short-menu results.
