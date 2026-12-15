# 008 · Edit grammar and decoding policy

**15 December 2026 · Follow-up on the public [007 cases](007-design.md).** [Policies](../eval/decoding.py) · [Runtime settings](../eval/sampling.py) · [Judge](../eval/change_judge.py)

A prompt example in 007 appeared verbatim in five outputs. Axiom also lost passes on type errors. This follow-up removes the example, requests one to three guarded returns and tests a matching grammar. The comparison reuses all 40 development tasks with full prior context. It cannot confirm unseen performance. The oracles, admission checks, judge, deadline, paired bootstrap procedure and separate same-answer Python fallback are as in 007.

## Questions before generation

1. Does a familiar grammar increase successful changes with identical instructions? The primary contrast is constrained minus free guarded changes under greedy decoding. Reject a benefit claim if the 95% paired lower bound is not positive. Report invalid expressions, wrong answers, cutoffs and grammar cost. A grammar that improves syntax while reducing success fails.
2. Does more inference improve the same task set? Compare sampling and bounded reasoning with greedy decoding for both guarded changes and ordinary Python. Report the cost including failures. Do not select different profiles per task.
3. Is the compiler contributing to behavioral wins? Compare execution of each change in Axiom and ordinary Python with the same automatic fallback. Also report complete Python functions. Secondary contrasts are exploratory.

## Fixed inputs

One generation per task and condition. Each receives the full old formula and the previous value. The ordinary Python prompt is unchanged from 007. The two edit arms share their prompt. Responses are sealed before grading, no retries. There are 320 calls and 520 graded views. The 007 answers are excluded.

| Profile | Full Python | Guarded edit | Same prompt plus grammar | Completion cap |
| --- | --- | --- | --- | ---: |
| Greedy, no reasoning | yes | yes | yes | 256 |
| Sampled, no reasoning | yes | yes | yes | 256 |
| Sampled, bounded reasoning | yes | yes | excluded | 768 |

Follow the [Qwen model card](https://huggingface.co/Qwen/Qwen3-4B-GGUF#best-practices) for sampled settings. Use top-k 20, min-p 0 and presence penalty 1.5. Non-reasoning temperature is 0.7 and top-p 0.8. Reasoning temperature is 0.6 and top-p 0.95. Give the [server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) a 512-token reasoning allowance. The completion cap covers the entire generation. Charge all reported completion tokens and discard reasoning content. Record whether the server actually supplied a separate reasoning field.

A calibration on a separate ticket-limit example used 550 completion tokens with reasoning enabled and a separate reasoning field. Applying a strict output grammar with the same request consumed 26 tokens with no separate field. Omit that incompatible combination. No raw reasoning text is part of this dataset. Startup tests and calibration are outside the scored cells.

Pin the 007 model artifact, Vulkan b13335, seed 81037, a single local worker, no prompt cache and zero paid calls. Order digest including the grammar fingerprints is `2d69248ae2f758cf9d9c92454269f2919f26ebc15cca194a35da2744f1344718`. Source digest is `ec3f566b6756fcf4f25ede80257d0777589f2d273bb520425a721bfdb84c82d6`. The grammar is a local decoder input. Count grammar bytes and generation time separately from the tokenized model prompt. Grammar setup inside the server is included in request time.

## Run

Use the revision introducing this design and [007 setup](007-design.md). Use the GPU host for generation, Linux for scoring and either host for tabulation. Use a new directory outside the repository. The optional resume command only issues unclaimed cells.

```sh
python -m eval.trial --study decoding plan
python -m eval.trial --study decoding run SERVER MODEL ../decoding
python -m eval.trial --study decoding resume SERVER MODEL ../decoding
python3 -m eval.trial --study decoding score ../decoding
python3 -m eval.trial --study decoding report ../decoding ../decoding.csv
python -m eval.trial --study decoding compare ../decoding.csv
```
