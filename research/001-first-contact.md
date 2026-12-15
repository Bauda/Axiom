# 001 · A reference card alone failed

**2026-12-15.** Public, exploratory, requirements-only smoke tasks. No blind evaluation or frontier comparison.

**Prediction.** Given a prefix expression hole, an exact arity table, runnable example and type ranges should be enough for a small local model to get started. Compare the installed bootstrap at [bed2b5f](https://github.com/Bauda/Axiom/tree/bed2b5f) with just the operator names. Both inputs are frozen in [references-v1.json](../eval/references-v1.json). Both arms get the requirement, typed signature, unchecked contract and one answer. No solver, grammar, repair or model helper.

| Input | Parsed and typed | Passed behavior | Input tokens | Output tokens | Request time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Operator names | 0/12 | 0/12 | 1,920 | 196 | 2.53 s |
| Bootstrap | 4/12 | 0/12 | 5,136 | 233 | 58.96 s |

[All attempts](001-attempts.csv) · [Task inputs](../eval/smoke.json) · [Independent integer oracles](../eval/tasks.py). Among the four typed answers, three overflowed and one returned the wrong value. Another bootstrap answer hit the token limit. Several outputs mixed prefix words, function calls, punctuation and conditional keywords. The result rejects the prediction on this setup. No cause can be isolated from one deterministic attempt per task.

The first bootstrap request included 55.29 seconds of prompt evaluation after a 95 second worker startup. Later requests were much faster. These times are confounded by initialization. No request reported cached tokens. Cost per accepted task has no finite value for either arm. No wall energy measurements.

## Repeat

Use the [official Qwen3 4B Q4_K_M weights](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/bc640142c66e1fdd12af0bd68f40445458f3869b) and [llama.cpp b13335](https://github.com/ggml-org/llama.cpp/releases/tag/b13335) with CUDA 12.4. The runner checks the weight digest. Test hardware class was a Turing GPU with 8 GiB. Greedy, seed 20261215, 8,192 context, one slot, thinking off, no prompt reuse, 96 output tokens. Trials alternate arm order, shuffle tasks and use fresh messages. Guard the output directory as private. It must not exist yet.

```sh
python -m eval.smoke /path/to/llama-server /path/to/Qwen3-4B-Q4_K_M.gguf ../trial-first
python -m eval.report ../trial-first ../first.csv
```

The evaluator accepts only a parsed expression. It checks a Cartesian boundary grid plus 256 seeded inputs per task and stops at the first discrepancy. Passing this finite test is weaker than verification. No emitted text is executed by a shell or Python. These tasks have now been inspected and must remain development data.

**Next test.** Separate grammar, familiar spelling and arithmetic. Use the same typed core and compare a raw expression with a compiler-proved widening of that expression. Do not select among outputs using the grader.
