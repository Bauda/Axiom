# 035 · Do concrete behavior questions help an agent change an existing application?

**16 December 2026 · Development protocol.** [Compiler precursor](034-results.md) · [Task authorship](../eval/rewire/corpus.py)

We are moving from known calculations with an oracle selector to written change requests and a real local agent. The top-level Axiom postcondition remains true. Neither the compiler nor the agent receives the target formula.

## Comparison

The primary result is **interactive questions minus conventional Python**, accepted changes in percentage points. Predict higher acceptance on these tasks and require an observed gain of at least five points and a positive lower bound of a paired two-sided 95% interval before calling this a development win. To adopt questions over a simpler menu, require the same acceptance criterion against menu review or tied or better observed acceptance with a reduction of at least 30% in total tokens per accepted change. Report all costs incl. failures. These applications and their test oracles were authored here. This is a joint test of the tooling and model on a small development set.

Use 10 new applications in pricing, scheduling, state transitions, data conversion and presentation. Each of four changes per application starts from the same existing policy. A public adapter calls the policy and each policy can call the library. Every target can be implemented with existing calls. Give all agents the same written brief, parameter types and legal ranges, full API inventory with behavior, previous expression, and two test cases. Draw the first uniformly from changed inputs and the second from all other inputs. Seed a separate Python Random with 350513 plus the zero-based task position in corpus order. Do not select or replace examples or tasks using any search result. Three changes have no preserved inputs. Include them in all rates and separate preservation counts.

Check all existing and revised reference implementations across the full finite input tables using the Axiom interpreter, native Axiom, Python and Rust. Require an initial difference on every task, distinct target tables, no disagreements across execution paths and rejection of the old program for the new request. Establish behavior with independent functional oracles. Repair any fixture issues before generating assistance. Use the same shipped dev21 compiler throughout.

## Conditions and actions

1. **Python** edits an expression in an ordinary Python function. Use the public test result and any syntax or runtime error for repairs.
2. **Rust** edits an expression in a Rust function. Give compiler diagnostics and the same public tests.
3. **Calls** writes the nested API expression for Axiom. Give proof and public example feedback. Use the familiar parameter and call syntax.
4. **Menu** reviews the generated call expressions. It can select an option or write a different expression.
5. **Questions** answers one concrete distinguishing call at a time with an index for the intended result. The answers determine a leaf. It can decline and enter the direct editor.
6. **Quick** uses the same interaction with reasoning off for choosing results. Retain reasoning for direct edits.

Run a compiler-only first-choice baseline and the upper bound of a perfect selector. Replay the final selected calls through ordinary Python as a transfer check. Keep identical choices and charge for all prior Axiom assistance on that replay. A shared gain measures tool assistance, not an isolated language effect. Give conventional editors access to pure integer expressions beyond library calls. Keep a single expression slot, immutable surrounding definitions and a side-effect-free subset in every arm. This tests single-policy editing, not unrestricted repository work.

Use at most four model turns per attempt. A menu answer or a question answer costs a turn. In the question arms, follow a singleton immediately. When a question remains at the last turn, permit a direct edit. On an empty menu use the direct editor. Publicly accepted edits are final even if wrong. On a failed edit allow a replacement up to the same limit. No private feedback, selecting the best hidden result, or resetting the deadline. Charge each assisted attempt for its full menu search. Store the generated assistance before running the model.

Use three complete passes per condition with seeds 350519, 350527 and 350537. Shuffle tasks within each pass and rotate conditions within task. Use the pinned Qwen3 4B Q4_K_M with the b13335 Vulkan worker, context 8,192, cache reuse off and the 512 thinking plus 256 visible token reasoning profile from 031. Use grammar-constrained result numbers for the question arms. Quick uses the 256-token no-thinking profile on those decisions. Bound each model call at 60 seconds. Use a common 90-second combined budget including preparation, model, tools and final evaluation. Track end-to-end attempt times and tool and model time separately. No hosted calls. A claimed request is never issued again. A missing meter, infrastructure loss or incomplete receipt disqualifies the complete comparison.

## Grading and analysis

Seal all attempts before evaluating private outcomes. Grade the single final candidate over all admitted inputs in isolated processes, requiring the right output type and exact result. Include the same initial and target transition labels when counting missed changes and regressions. Publish first attempt and final success, budget curves, failures, retries, model calls, wall seconds and tokens per success. Report unmeasured labor, electricity and money as such. Show per-application, family and seed counts. Average seeds and changes within application. Use 10,000 paired bootstrap resamples of the ten applications with seed 350543 and show a stratified sensitivity check with both applications per family resampled. Treat other contrasts as exploratory.

The specific risk from 034 is that choices can cover every displayed result and still omit the intended program. Measure coverage only after sealing. Disclose how often a successful change required leaving the choices and how often selected proposals matched examples but failed other inputs. Compare correctness with the simplest automatic choice before interpreting the contribution of the model.

## Preflight correction before capture

The [initial implementation](https://github.com/Bauda/Axiom/tree/eed8c74fe5d7a0d1b450ac4e2eab3ea6d3993c51) applied a digit grammar directly to the thinking profile. A preflight request showed that this could suppress the reasoning channel. **No 035 study attempt was issued with those sources.** We changed only the question grammar for the reasoning profile and added meter checks, logging and a standalone probe. The public projects, menus, examples, randomized order of tasks and arms, seeds, test budgets, primary comparison and stopping rules are unchanged. Job hashes change because each includes the initial action and its grammar. Use the updated digests below.

The [probe](../eval/rewire/probe.py) uses three unrelated prompts with four sampling configurations each. For all three, applying the digit grammar directly under either sampler produced two generated tokens without a reported reasoning channel. Under the unrestricted reasoning profile, the server reported the channel every time but returned a single valid digit only once. The corrected grammar produced valid digits with the channel present all three times. Output lengths were 255, 216 and 150. These are format and accounting checks. No target tasks, model traces or answers appear in the [12 public records](035-probe.csv).

The pinned Qwen template opens the reasoning block. Use [whole-token GBNF](https://github.com/ggml-org/llama.cpp/blob/b13335/grammars/README.md#tokens) to allow any tokens up to its dedicated closing token. Then permit whitespace and one of the eligible digits including zero. Continue applying the digit rule directly in quick mode. The controller discards intermediate reasoning and charges every token the server reports. Check the observed channel counts again in the actual study. Reproduce with `python -m eval.rewire.probe SERVER MODEL ../probe.csv`.

## Frozen implementation

[Public projects](035-public.json) · [Admission](035-admission.csv) · [Proposals](035-menus.json) · [Dialogue](../eval/rewire/dialogue.py) · [Execution](../eval/rewire/tools.py) · [Analysis](../eval/rewire/report.py)

The 10 original functions and 40 updates agreed at all 15,940 original and 63,760 revised inputs across the four execution paths. The revisions change 56,253 and retain 7,507 outcomes. Generation uses no target implementation or future answer. The compiler sees only the original module and two example pairs. The model sees API descriptions with types and any assigned assistance. The controller handles bookkeeping. The menus take 19.572 seconds to prepare on Windows and 15.252 in Linux, under concurrent load. Use the former in all charges. Both generated the same proposals and questions. Digests below come from `python -m eval.rewire.run plan` in the revision adding these measurements.

| Artifact | SHA-256 or tagged digest |
| --- | --- |
| Schedule | `1f30a412f50e4b5e4a272c6bdbf507f24df0457e03e658505fa26c189daf2d6b` |
| Assistance without time or query counts | `1fb37663fe82111ef3c06c557665054a809fe5dcf5f5ef2445a2ccf8674b18a5` |
| Public task file | `fb7252eb1a7876021eaf277a5425bab71054705323c248bb42948e9c9f77bc4c` |
| Menus with Windows times | `579605d56ad889e79416df9fb0eeb5cb902f3bde02afee8d6ab9c62a1f13c0b5` |
| Admission file | `cddb04d9a45612963e61d8223dc00a99b240324768d7866c30d7fb5bd2d0ed35` |
| Public feedback and trial sources | `93891e04e776c3e76bcd5680a23e58d5cc2d4631fdf5a26cc124fef0777f352d` |

The maximum is 2,880 requests and 2,211,840 output tokens. Expect roughly 9,216 s before final grading at 1.6 calls per attempt and eight seconds per call. Allow 512 MiB for private logs and receipts. The only approved billing cap for this study is zero.

### Counting rules

Use the identical template and rendered APIs across arms apart from language spelling, available actions and public feedback. For subsequent calls increment the initial sampling seed by the turn index. The questions profile uses constrained digits with the reasoning profile requested, and quick requests the same digits without thinking. Inspect actual token counts and reasoning behavior before inferring an effect from that setting. If a final turn still requires multiple questions, fall back to writing an expression. A digit can decline a one-question choice on the final turn, leaving no further budget. If a singleton is submitted automatically, count zero model calls. The menu arm always asks for review when choices exist.

Scope allows ASCII expressions up to 2,048 characters and optional return, fence and final semicolon. Conventional submissions support arithmetic beyond API calls in the [checked editing subset](../eval/rewire/tools.py). Rust uses its real compiler, including checked arithmetic and diagnostics. Python uses the standard interpreter. Axiom checks the whole module and runs public tests in the interpreter. Linux executes conventional edits in isolated processes, with separate Rust compilation. Stop on the first public pass. A failure at the last public check is already a disqualifying failure and receives no private test. The complete comparison includes all attempts in the denominator. Grade every public pass in a new process. Verify Axiom transfers via Python separately, outside the primary cost. For a transfer charge the same preparation, dialogue and public Axiom feedback, substituting the recorded Python grade time.

The first-edit count includes earlier behavioral questions. A separate curve uses model calls including questions. Use time for menu preparation when applicable, the active attempt from rendering through final feedback including intermediate receipt writes, and the final mandatory grade. Charge failed runs at their observed cost, also showing the mean with each failure assigned the full deadline. Worker startup, hardware samples and session elapsed time are reported separately. Shared task authoring, validation, judge initialization, the initial claim and final archive writes and the diagnostic census of all menu options are outside the attempt time. The owner-side consuming client can reconstruct each dialogue exactly before the judge reads any grading oracle.

### Replication

Use the [judge prerequisites](../eval/README.md), pinned 1.90.0 Rust and the [local sampler](018-cache.md). Run from the revision containing the digests. The feedback process and final judge must use the same Linux toolchain. On Linux the checker runs in a local subprocess. A Windows model host can use `--feedback FILE` with an owner-supplied JSON command vector launching `python3 -u -m eval.rewire.feedback` via WSL in the same source revision, with the Linux environment configured. Only JSON requests cross stdin. No model output enters the command line. Supply this option on capture and resumption. Keep the trial directory private and outside the checkout.

```sh
python3 -m eval.rewire.admission ../public.json ../admit.csv
cmp ../admit.csv research/035-admission.csv
cmp ../public.json research/035-public.json
python -m eval.rewire.materials ../menus.json
python -m eval.rewire.run plan
python -m eval.rewire.run run SERVER MODEL ../rewire
# Resume only if interrupted between fully sealed attempts
python -m eval.rewire.run resume SERVER MODEL ../rewire
python3 -m eval.rewire.grade ../rewire
python3 -m eval.rewire.report ../attempts.csv --trial ../rewire
python -m eval.rewire.report ../attempts.csv
```

All planned jobs must have intact claims and receipts, matched manifests and the exact schedule. Claim an entire conversation once. Never rerun an interrupted claimed conversation. Any infrastructure failure leaves the complete study ineligible. A fresh capture uses a new directory. No retrospective replacement of attempts is permitted.

## Post-capture grading interruption

The [frozen revision](https://github.com/Bauda/Axiom/tree/8211014b64045f5dd2c7fb0e0042f56b455d9c3b) sealed all 720 attempts. Its Linux judge recorded 691 verdicts, then aborted on the conventional Python submission at position 692, `viewport_2`, seed 350537. That program passed both public tests and triggered the Python wrapper's explicit result type or byte range check during the complete input run. The same submitted expression triggered that check twice in separate diagnostic reruns. The two public tests still passed. No model request was repeated.

The registered criterion requires the exact result type and behavior on every input. The original implementation incorrectly assumed that every program accepted on public inputs would finish on the complete domain. **The original judge did not complete the comparison.** This post-capture correction classifies the explicit Python result check as a failed runtime outcome with zero complete tables and unknown per-input differences. It applies only to actual Python submissions. An unavailable runner, unexplained process error, malformed input, missing receipt or failed control replay still stops grading. The task text, input tables, answers, public feedback, budgets, models and passing criterion are unchanged.

The corrected judge is run as a separate script. Its imported modules, files, manifest, job schedule and public feedback remain those of the original checkout. It opens only missing verdicts for writing, using the original no-overwrite policy. Preserve the earlier verdicts and validate their digests after resumption. Charge the recorded complete check for each final grade. The failed judge invocation and separate diagnostics are research overhead with incomplete timing. Treat recovered numbers as development evidence. Use fresh projects for any further prospective claim.

To reproduce the corrected analysis, use the commands above in the frozen checkout and replace the grade invocation with the following. Set `JUDGE` to an absolute path to the [revised grade.py](../eval/rewire/grade.py), kept outside the frozen checkout. Expected SHA-256 for that file is `9fdf76f232389a7e1e1884b3d708324fd5d734e229745a89888d115ba2553e86`.

```sh
sha256sum "$JUDGE"
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 -P "$JUDGE" ../rewire
```

Use Python 3.11 or later. The `-P` flag keeps the separate judge directory off the import path. A first launch without that flag stopped at import before grading because a local project named `calendar` shadowed the standard library.

A regression test covers explicit range rejection, a deadline, unexpected process failure and transfer errors. In a separate Linux check, a small synthetic byte subtraction passed both positive examples and failed on a third input producing a negative value. The corrected judge recorded a runtime failure.
