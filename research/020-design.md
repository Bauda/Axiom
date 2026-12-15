# 020 · Can examples turn a stateful edit into a better decision?

**15 December 2026 · Prospective development experiment.** [Protocol](../eval/policies/study.py) · [Messages](../eval/policies/prompts.py) · [Public tasks](020-public.json) · [Admission](020-admission.csv) · [Frozen assistance](020-menus.json) · [External judge](../eval/policies/grading.py)

In [014](014-results.md) a model given a new programming operation never directly used it. In [019](019-policy.md), search often included a suitable repair when given just a failing history. A different division of labor is worth testing. Have the compiler propose and contrast a few edits, then have the model use the requirement to select one. A strong alternative is to ask the same model for a single condition in familiar syntax.

## Prediction and decision

The primary contrast is **axiom-contrast minus python**, measured in pass percentage points. Python is the stronger conventional model baseline from 014. Predict an improvement on these new tasks. Require a strictly positive lower endpoint of the two-sided paired 95% interval resampling whole applications. Report tokens and measured seconds per pass including failures. A common response executed as Python isolates the incremental effect of the checked compiler. If a gain also appears with the same choices in Python, credit the shared assistance. An additional Axiom-specific behavioral claim requires a positive lower bound against that matched view.

Secondary questions cover locating the condition, showing concrete alternatives, using a reasoning budget, using the editor without assistance and using Rust. After all answers are sealed and scored, measure automatic first choice in the compiler's own order, expected uniform random choice and the fraction with any correct option. The last is an upper bound for selection alone. An empty set counts as zero for each deterministic analysis. Compare these with the model's selections on tasks with choices. If first choice is at least as accurate there, investigate skipping selection or changing the search before increasing the model budget.

## Tasks and controls

Ten new small applications span metering, streams, workflow, inventory and priority decisions. Each change starts from the original application. There are four changes per application and two applications per family. Every task has one English request, one public event history with required replies and one existing predicate to replace. The model sees the complete step function including all writes, field ranges, the row invariant, the first-match convention and the shape of the result. It never sees the desired predicate, a hidden counterexample, an answer check or a ranking score.

| Generation | Model action | Execution views |
| --- | --- | --- |
| python | Supply a label and a Python expression | python, axiom-direct |
| contrast | Choose from up to six screened changes with up to three hypothetical histories | axiom-contrast, python-contrast |
| located | Same as python with a list of possible labels derived from the failure | python-located, axiom-located |
| menu | Same choices without the hypothetical histories | axiom-menu, python-menu |
| rust | Supply a label and a Rust expression for the Rust implementation | rust |
| light | Same prompt as contrast with greedy decoding and thinking disabled | axiom-light, python-light |

Choices are shuffled once per task by a digest of its public name. All arms use the same permutation. Group labels in hypothetical histories follow the shuffle. A hypothetical gives the predictions and old behavior without specifying a desired result. If no choice survives, all three choice arms receive the located edit prompt, retaining their own decoding settings and full assistance charge. A single option still requires one valid response.

[Admission](../eval/policies/admission.py) tests all inputs crossed with all states satisfying the invariant, including states of unknown reachability. An independent hand-written transition oracle agrees with the interpreter, native Axiom, Python and checked Rust for every base and target. The original implementation fails the public example and the complete table on each task. There are **82,016** transitions across revised tasks. Exactly 3,458 change and 78,558 must be preserved. The grader compares the complete resulting state and both outputs, even where an incorrect update would be invisible in the immediate reply. It counts changed transitions missed and previously correct transitions broken separately for complete outputs.

Accept one final digit or one label and expression as appropriate. Strip surrounding whitespace and at most one complete code fence. The conventional control compiles or interprets a fixed wrapper with one expression in a restricted vocabulary. The [Linux judge](../eval/README.md) runs each executable in isolation, withholding expected replies. Axiom must also prove the new policy and produce a native object. For a numbered Axiom answer the regular selection service regenerates the menu, verifies both policies, checks the sample and writes a new file before the build. Python executes the corresponding displayed condition. The per-app invariants are partial specifications. Behavioral equivalence to the target is judged externally.

These are self-authored, public development tasks with a known edit shape. They isolate one mechanism. They cannot establish an effect on unrestricted edits, on repository work with normal tool use or against another model.

## Protocol and accounting

Use [014 sampling](014-design.md) and [018 bounded memory](018-cache.md). Qwen3 4B Q4_K_M under llama.cpp b13335 Vulkan, 8,192 context tokens, one worker, no prompt reuse or paid calls. Seeds 201031, 201037 and 201041 shuffle independent rounds and rotate arm order. Greedy repeats probe stability. Each cell has one completion, no feedback or retries. Use up to 768 tokens including a 512-token reasoning allowance, or 256 for light. Keep aggregate usage and the final reply privately. Discard reasoning content. In an unrelated runtime check the constrained grammar suppressed reasoning, so leave it off for every arm.

Seal all **720** requests before grading **1,320** views. Apply the [007 deadlines](007-design.md) of 60 seconds per model call and 90 seconds per combined attempt. Include cold assistance in that cap. Length stops, timeouts, malformed answers, mixed channels, wrong behavior and failed proofs are failures. A lost claim, missing meter, infrastructure failure or missing grade disqualifies a complete comparison. No retrospective selection across attempts.

Generate materials from the public file alone on Windows. Charge every relevant attempt the measured standalone verification and localization or the full menu preparation time, including probes, even if hidden from the model. The latter makes the probe contrast measure information alone. Record solver calls and time separately. Solver time is already included in the stage times. Each view bears its full assistance, model and grading cost. Count shared generation once in study totals. Report startup and board readings separately. Stage sums exclude prompt assembly, logging, shared oracle preparation, host transfers and operator labor. Board samples cannot establish whole-system energy.

Average the three observations within each task and the four task means within each application. Draw 10,000 paired bootstrap samples of the ten applications with replacement, seed 31037. Use the 2.5th and 97.5th percentiles for quality differences and cost ratios. The primary field is `by_application.axiom-contrast/python.all_apps`. Report a fixed-family sensitivity resampling the two applications per family. The task-only intervals in `paired` are descriptive. Evidence from ten related clusters is fragile. Other contrasts are exploratory.

## Reproduction

Use the commit introducing this design. The schedule digest is `692744212aae2896abd65e53b65713c9ed0a82f1ad74ee33cace293fc9faa7af`. The source digest from `digest("study-sources", sources(study))` is `5c2b9a617f2cb9d03dc053be9e9864987b911a8c9bc84d59bca941a8b66b9a3d`. The assistance digest excluding clocks and solver telemetry is `6d922439367fdeca7ca7614833641c4e98cc2e6104524e2f8b5b0a90b4281d14` on both hosts. Keep the committed data for exact attempt identities and costs. Regenerate to separate paths when auditing them.

```sh
python3 -m eval.policies.admission ../public.json ../admit.csv
cmp ../admit.csv research/020-admission.csv
cmp ../public.json research/020-public.json
python -m eval.policies.materials ../menus.json
python -m eval.trial --study policy plan
python -m eval.trial --study policy run SERVER MODEL ../policy
# Only after interruption, on the same host
python -m eval.trial --study policy resume SERVER MODEL ../policy
python3 -m eval.trial --study policy score ../policy
python3 -m eval.trial --study policy report ../policy ../attempts.csv
python -m eval.trial --study policy compare ../attempts.csv
python -m eval.session_report ../attempts.csv --private ../policy
python3 -m eval.policies.capacity ../ranking.csv --collect
```
