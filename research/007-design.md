# 007 · Preregistered local change study

**15 December 2026 · Development tasks only.** [Cases](../eval/changes.py) · [Instructions](../eval/change_protocol.py) · [Admission](007-admission.csv) · [Judge](../eval/change_judge.py) · [Analysis](../eval/comparison.py)

The [initial pilot](003-results.md) mishandled conventional function declarations. This fresh comparison accepts complete matching functions, bodies, single expressions in Python and one complete code fence. Test extraction before generation. Preserve the earlier observations. A familiar editor and a bounded preservation policy are now available. Will asking for only the new cases help a small model implement changes?

## Primary comparison

Compare **axiom-short** against **python-short** by paired pass-rate difference on 40 task IDs. Both know the previous result for the current inputs and get the same plain-language request and augmented Python signature. Neither sees the old formula. All requirements specify how to compute the requested change with that information. Python writes a total function. Axiom writes a finite change with implicit fallback. Python was the stronger conventional control in the diagnostic replay. Predict a higher pass rate for the change interface. A lower 95% bound at or below zero leaves the improvement unestablished. Check cost per pass including failures. Do not select a different primary view after seeing results.

| Generation | Old formula shown | Execution views |
| --- | --- | --- |
| python | yes | Python with a complete return policy |
| rust | yes | Optimized safe Rust with checked arithmetic |
| delta | yes | Axiom with preservation and Python with automatic fallback |
| short | no | Axiom with preservation and Python with automatic fallback |
| python-short | no | Python with a complete return policy |

Python and Rust take a precomputed previous answer as their final parameter. Axiom embeds the verified previous body into its own executable. Supplying the conventional parameter is free to each conventional candidate. Runtime comparisons are outside this study. Each of the two Axiom prompt variants has a same-answer Python control that simply appends `return previous`. This distinguishes the prompt and fallback from the benefit or cost of checked native synthesis. Secondary comparisons include retrieving the prior formula, an ordinary full-context Python function, the matched fallback and Rust. No selection across answers.

## Inputs and eligibility

These are public scalar changes authored for development, eight each for access, fees, state, encoding and limits. They include situations related to previous development failures. No claim of independent or blind evaluation. There are no formal target contracts, example outputs, tests or oracles in model requests. The existing code must return a boolean or u32 and the new answer has the same type. Axiom's temporary relation comes from the model's own text. Requirements interpretation still belongs to the model.

Before generation the trusted parent compared the previous Axiom result with an isolated Python implementation and a separate Rust change implementation against the Python oracle. All 124,228 inputs agreed. Of those, 31,503 must change and 92,725 must preserve the previous result. The judge rejected an unchanged candidate on every task. Inputs combine edge grids, nearby pairs, seeded random words and targeted cases. No post-generation changes to admission or scoring.

Generate all answers first, then execute in a Linux namespace sandbox. One final candidate per generation with a 60-second request and 256-token output limit, three seconds for execution and 90 seconds of combined request and grading time. Count a refusal, stop by length, timeout, malformed answer, failure to compile or prove, crash or output mismatch as failure. The Python and Rust arms get no special acceptance for mere compilation. Missing infrastructure, lost responses and inconsistent checks invalidate a complete empirical summary. A claimed request is never reissued. A later correction requires a new study. Preserve every original attempt.

## Reproduction

Use the source revision introducing this design. Pin Qwen3 4B Q4_K_M and llama.cpp b13335 Vulkan as in [003](003-design.md). No paid calls, one greedy pass, thinking off, no prompt caching, 8,192-token context, seed 71037. Rotate generation arm order across a shuffled task list. The order digest including the prompts is `179afd6fecaaf68b1123b1eb2ee9a0118c2f71883f5eb49f05579f0dc77281e9`. The digest of the runner, compiler and admission inputs is `6c26e7b0a8bd61e451fd6bab7740be0258fc11a2ac0a0e8bf6a57e6a5dd11f52`. The [public fixture](../eval/fixture.py) is explicitly ineligible.

```sh
python -m eval.trial plan
python3 -m eval.change_judge ../admission.ndjson
python -m eval.trial run SERVER MODEL ../trial
python -m eval.trial resume SERVER MODEL ../trial
python3 -m eval.trial score ../trial
python3 -m eval.trial report ../trial ../summary.csv
python -m eval.trial compare ../summary.csv
```

Only `run` and optional `resume` need the GPU host, a trusted local server and the pinned model. Use the [Linux environment](../eval/README.md) for admission and scoring. Run on one host at a time, keeping trial data outside the repository. Reports exclude candidate content. Paired 95% percentile intervals use 10,000 task draws stratified by family with all views kept together. Intervals describe sensitivity to the sampled task mix. Other comparisons are descriptive. No provision for paid inference, monetary or energy claims, tool use or a frontier comparison.

Charge each view the full request plus grading, including failures. Report token and time ratios per pass, stage latency, successful latency, and the mean of time until acceptance capped at 90 seconds with failures charged the cap. Generation and scoring are separated in time. Startup, shared reference preparation, I/O between hosts, operator labor and board observations stay separate. A single run and short function changes cannot establish a replicated language advantage.
