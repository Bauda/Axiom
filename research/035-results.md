# 035 · Asking for concrete behavior cost more and solved fewer changes

**16 December 2026 · Recovered development comparison.** [Protocol and grading correction](035-design.md) · [Capture revision](https://github.com/Bauda/Axiom/tree/8211014b64045f5dd2c7fb0e0042f56b455d9c3b) · [720 attempts](035-attempts.csv) · [Public projects](035-public.json) · [Menus](035-menus.json)

Qwen3 4B made fewer successful changes when asked what the new program should do on a distinguishing input. **Questions passed 15/120, Python 26/120 and menu review 31/120.** The planned questions versus Python difference was −9.17 percentage points [−20.00, +2.50]. Questions also consumed about three times the tokens and seconds per accepted task of reviewing a menu. Keep the concrete probes available for inspection. Do not make this question sequence the default agent workflow.

The most useful clue is what happened **outside the menu**. Eighteen of the forty requests had no correct option among the displayed calls. Across the 54 attempts on those requests per condition, ordinary Python and Rust each solved 13. Menu review solved none even with permission to write an expression. Inspect which ingredients a model can name before asking it to choose an entire program.

## Status of the evidence

All six conditions completed all 40 requests across three seeds. Every model conversation was sealed before grading, without a lost or reissued request. The original judge stopped after 691 grades when a Python submission passed the public examples and violated the wrapper's output check on another input. The [post-capture correction](https://github.com/Bauda/Axiom/commit/e9051bd4efa6a43dabbd1cd3ab1c8704498b4d52) counts this as a runtime failure, preserving the original requirement. All 691 existing verdict files retained their exact SHA-256 digests. The remaining 29 were graded from their original submissions. The corrected judge and original reporter completed with the capture files and toolchain unchanged. All numbers below use this recovery. The original judge alone produced no complete comparison.

These are ten self-authored projects, four requests per project and three repetitions. All changes can be implemented with existing library calls. Each assistant saw the previous behavior, request, API descriptions and two updated examples. Conventional editors also allowed arithmetic and conditionals. Axiom used a restricted call expression with whole-module verification. Public feedback was available for at most four turns. The first public pass ended editing. A correct answer had to work on **all** inputs within 90 seconds, including final grading. Axiom passes used separate native executables. The [admission run](035-admission.csv) checked the original and revised implementations in four execution paths.

## Success and failures

| Condition | First edit | Final of 120 | Passed public | Wrong table | Distinct tasks solved at least once / all three | Pass outside menu coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Python | 13 | 26 | 37 | 10 | 12 / 4 | 13 |
| Rust | 17 | 30 | 43 | 13 | 16 / 5 | 13 |
| Calls | 6 | 13 | 19 | 6 | 7 / 1 | 3 |
| Menu | 20 | 31 | 88 | 57 | 14 / 6 | 0 |
| Questions | 12 | 15 | 48 | 33 | 8 / 3 | 1 |
| Quick | 8 | 11 | 48 | 37 | 5 / 3 | 1 |

The first edit may follow several questions. One Python public pass failed the result check. Of 283 public passes, only 126 produced the required behavior. The 282 completed tables included 391,380 input rows, 74,773 missed changes and 9,726 regressions. Per-input differences are unavailable for the stopped program.

| Final failure class | Python | Rust | Calls | Menu | Questions | Quick |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Format | 16 | 16 | 0 | 2 | 3 | 3 |
| Compile | 0 | 12 | 0 | 0 | 0 | 0 |
| Runtime | 25 | 2 | 0 | 0 | 0 | 0 |
| Axiom verification or checked edit | 0 | 0 | 82 | 25 | 54 | 56 |
| Public example | 43 | 47 | 19 | 5 | 15 | 13 |
| Incorrect full result | 10 | 13 | 6 | 57 | 33 | 37 |
| Of those, at least one regression | 6 | 10 | 5 | 42 | 24 | 28 |

No attempt exceeded the total deadline. The [records](035-attempts.csv) also count 1,953 submitted edits, 165 model length stops and 25 rejected replies, including those recovered by later attempts within the same conversation. These counts can overlap. A failed submitted expression still costs a turn.

### Paired results

Values in brackets are 95% intervals from 10,000 paired resamples of the ten projects, preserving all requests, seeds and conditions per project. The rightmost column resamples within each of five families, just two projects per family. The unit is percentage points of full acceptance. The first row is the registered primary contrast. Other contrasts are exploratory.

| Difference | Paired projects | Within families |
| --- | ---: | ---: |
| Questions − Python | −9.17 [−20.00, +2.50] | −9.17 [−16.67, −1.67] |
| Questions − menu | −13.33 [−30.00, +2.50] | −13.33 [−29.17, +2.50] |
| Quick − questions | −3.33 [−10.00, +3.33] | −3.33 [−9.17, +2.50] |
| Menu − Python | +4.17 [−14.17, +21.67] | +4.17 [−13.33, +21.67] |
| Calls − Python | −10.83 [−20.00, −2.50] | −10.83 [−19.17, −2.50] |
| Menu − calls | +15.00 [+5.00, +25.00] | +15.00 [+5.00, +25.00] |
| Questions − Rust | −12.50 [−23.33, −0.83] | −12.50 [−18.33, −7.50] |
| Quick − Python | −12.50 [−24.17, −0.83] | −12.50 [−21.67, −3.33] |

The review menu helped relative to the restricted call editor. Neither the primary hypothesis nor adoption of questions over menu review passed its test. The modest observed menu gain over Python has wide uncertainty. Rust finished one success behind the menu. **No demonstrated conventional-language or frontier advantage.**

### What the compiler and model contributed

* The automatic first suggestion passed **9/40**. A perfect selector could solve **22/40** from the 218 checked options. Thirty-three tasks filled the six-option menu. One singleton succeeded without a model call in questions and quick on every seed.
* Menu review gained 21 passes and lost 17 relative to repeating first choice three times. It selected a numbered option 65 times, with 16 passes and 49 incorrect programs. Of the 55 remaining attempts, 15 solved the request by submitting an expression, all on tasks with a correct menu choice. Expressions may be copies of options. On 32 attempts a selected option belonged to a menu with no correct choice.
* In questions, all 143 constrained choices were valid digits with a reported reasoning channel, costing 73,438 generated tokens. Quick made 144 such choices in 288 tokens with no reasoning channel. **Zero malformed digits** did not translate into accurate selections.
* Questions declined in 46 of 66 attempts on tasks with a correct option and 37 of 54 without. Declining did little to distinguish the two groups. Eight of 37 selected leaves were correct including the automatic cases. Of 83 attempts that left the tree, seven passed. Only one recovered an uncovered request. Quick selected seven correct leaves in 42 attempts and wrote four correct expressions after 78 declines. Only one solved an uncovered request.
* Python re-execution of all 203 publicly accepted Axiom programs gave identical output digests, including errors in requested behavior. Substituting Python's private grade time while retaining the entire Axiom interaction gives 211.20, 48.08, 149.32 and 126.23 seconds per success for calls, menu, questions and quick. This transfer confirms the decisions can be used in a conventional runtime.

## Cost

The table charges all failed work. Tokens are model input plus full generated output, including reasoning. Visible tokens are a separate count. Seconds include preparation per assisted attempt, live interactions and required final grades. Transfer checks and the post-study census of menu options are separate.

| Condition | Model calls | Input | Generated | Visible | Tokens per pass | Seconds per pass | Tokens on failures | Seconds on failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Python | 397 | 199,584 | 227,956 | 22,830 | 16,444 | 98.35 | 383,297 | 2,272.31 |
| Rust | 379 | 197,488 | 215,447 | 19,624 | 13,765 | 105.36 | 360,345 | 2,684.48 |
| Calls | 437 | 208,761 | 242,410 | 16,907 | 34,705 | 211.96 | 428,569 | 2,602.49 |
| Menu | 233 | 116,907 | 126,111 | 5,692 | 7,839 | 49.56 | 199,206 | 1,238.79 |
| Questions | 362 | 162,549 | 194,225 | 7,867 | 23,785 | 150.98 | 328,905 | 2,077.29 |
| Quick | 353 | 158,897 | 115,610 | 7,576 | 24,955 | 128.49 | 262,663 | 1,352.81 |

For questions versus Python the observed ratios per pass were 1.446 for tokens and 1.535 for elapsed time. Some project resamples have zero successes. The reporter leaves both intervals undefined. Within families, the sensitivity ratios are 1.446 [0.860, 3.264] and 1.535 [0.925, 3.430]. For menu versus Python the primary resampling scheme gives 0.477 [0.197, 1.280] and 0.504 [0.211, 1.344]. For menu versus calls it gives 0.226 [0.152, 0.368] and 0.234 [0.158, 0.381].

| Condition | Prep s | Model s | Public tools s | Private grade s | Recorded solver calls | Median / p95 attempt s | Median accepted s | Mean s with failures at 90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Python | 0 | 2,536.51 | 12.09 | 1.56 | 0 | 24.17 / 29.58 | 9.01 | 72.87 |
| Rust | 0 | 2,433.36 | 625.28 | 94.88 | 0 | 30.98 / 35.16 | 10.52 | 71.47 |
| Calls | 0 | 2,708.83 | 28.68 | 10.67 | 15,124 | 24.32 / 27.47 | 12.32 | 81.53 |
| Menu | 58.72 | 1,406.72 | 16.96 | 49.78 | 21,711 | 7.46 / 26.51 | 7.40 | 69.23 |
| Questions | 58.72 | 2,155.26 | 17.89 | 26.91 | 21,989 | 23.72 / 26.78 | 12.73 | 80.31 |
| Quick | 58.72 | 1,304.65 | 17.40 | 26.97 | 21,560 | 13.79 / 20.63 | 1.65 | 82.26 |

Live interactions also include controller work. Recorded solver calls cover suggestions and public checks. Each assisted arm pays the 19.572 seconds of Windows preparation three times, even though menus are reusable. No cache discount was applied.

One local Vulkan session made 2,161 model requests with 1,044,186 input and 1,121,759 generated tokens, zero cached. It took 13,314.60 seconds with 6.08 seconds of startup, plus a separate count of 19 input and two output tokens for the greeting. Request time totaled 12,545.33 seconds. Peak worker working set was 2.86 GiB. The GPU meter recorded 26,094 samples over 13,315.51 seconds, gross board consumption 736.33 Wh, peak 4,821 MiB and 221.56 W. Other local development and display work was active. This excludes CPU energy and does not subtract idle load. Hosted calls were zero. Incremental wall energy, money, total research overhead and human time are unmeasured.

## Budget and variation

Cumulative accepted tasks out of 120, using recorded calls and seconds through the final grade. No hidden feedback selected a candidate.

| Arm | 0 / 1 / 2 / 3 / 4 model calls | 2 / 5 / 10 / 20 / 45 / 90 seconds | Seeds 350519 / 350527 / 350537 |
| --- | --- | --- | --- |
| Python | 0 / 13 / 21 / 26 / 26 | 0 / 0 / 13 / 23 / 26 / 26 | 11 / 5 / 10 |
| Rust | 0 / 17 / 24 / 28 / 30 | 0 / 0 / 0 / 24 / 30 / 30 | 9 / 11 / 10 |
| Calls | 0 / 6 / 11 / 12 / 13 | 0 / 0 / 6 / 10 / 13 / 13 | 4 / 6 / 3 |
| Menu | 0 / 20 / 30 / 31 / 31 | 0 / 0 / 20 / 30 / 31 / 31 | 10 / 11 / 10 |
| Questions | 3 / 4 / 10 / 14 / 15 | 3 / 3 / 4 / 13 / 15 / 15 | 6 / 5 / 4 |
| Quick | 3 / 4 / 8 / 11 / 11 | 7 / 7 / 8 / 11 / 11 / 11 | 4 / 4 / 3 |

Each family has 24 attempts per arm. Each application has twelve.

| Unit | Python | Rust | Calls | Menu | Questions | Quick |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Data** | 1 | 2 | 1 | 5 | 3 | 3 |
| atlas | 0 | 1 | 0 | 1 | 3 | 3 |
| telemetry | 1 | 1 | 1 | 4 | 0 | 0 |
| **Presentation** | 7 | 7 | 4 | 9 | 3 | 3 |
| selection | 5 | 4 | 2 | 2 | 3 | 3 |
| viewport | 2 | 3 | 2 | 7 | 0 | 0 |
| **Pricing** | 7 | 11 | 4 | 7 | 2 | 1 |
| press | 2 | 6 | 3 | 7 | 2 | 1 |
| rail | 5 | 5 | 1 | 0 | 0 | 0 |
| **Scheduling** | 9 | 9 | 4 | 8 | 5 | 4 |
| radio | 3 | 3 | 2 | 6 | 1 | 3 |
| reading | 6 | 6 | 2 | 2 | 4 | 1 |
| **State** | 2 | 1 | 0 | 2 | 2 | 0 |
| dispatch | 2 | 1 | 0 | 0 | 0 | 0 |
| lockers | 0 | 0 | 0 | 2 | 2 | 0 |

## Reproduce

Run `python -m eval.rewire.report research/035-attempts.csv` to validate the public schedule and recompute the primary statistics. The CSV SHA-256 is `d27f86ade794d1f2ea0ed10eb1c7587a737275220b488656a2e2a1eb4b68745c`. It includes no generated expressions, private interactions or machine paths. Session telemetry came from the private receipts and cannot be recovered from that CSV. For a new capture, follow the [frozen protocol](035-design.md#replication) and its [judge correction](035-design.md#post-capture-grading-interruption). These publicly documented projects are unsuitable as an unseen evaluation.
