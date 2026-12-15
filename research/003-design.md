# 003 · Prospective development pilot

**Registered 2026-12-15 before model generation.** The 40 [public tasks](../eval/pilot.json) are new for this model experiment and authored with their oracles by the project. They are small, related development problems. They are neither blind nor a substitute for software maintenance in larger codebases. Sixteen repairs or feature changes and four state transitions ship a previous expression as shared pseudocode.

## Questions and controls

1. Does a mathematical input mode recover safe implementations lost to machine-width arithmetic? Primary contrast is math minus checked with *identical generated text*. Predict a positive paired difference. If the interval overlaps zero, treat the gain as inconclusive.
2. Does accepting an optional `return` help fresh answers? Compare math to strict math on the same text.
3. How does local Qwen perform with one-shot Python or Rust? Compare both, including same-answer Python as a control for Python familiarity. No tools, retries or repository navigation in this diagnostic. These are not the full conventional agent baselines.
4. Does constraining prefix decoding improve functional correctness? Compare identical prefix prompts with and without GBNF. Measure malformed, truncated and semantically failing answers separately.

## Frozen protocol

Use the [Qwen3 4B Q4_K_M release](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/bc640142c66e1fdd12af0bd68f40445458f3869b) and [llama.cpp b13335](https://github.com/ggml-org/llama.cpp/releases/tag/b13335), Windows x64 Vulkan. One slot, 8,192 context, all possible GPU layers, four CPU threads, no thinking, fresh messages, no prompt cache. One greedy generation per task and arm, 192 tokens and 60 s per request. Seed 20261215. Shuffle tasks and rotate arm order. No hidden assistance, tool feedback or paid requests. A common greeting warms the model once. Record this cost separately. The five generation arms produce 200 independent requests. Three additional views of the math responses share their requests.

Inputs are the same requirements and previous logic when present. Prefix and grammar use the compact declaration and an example. Math receives a Python-style expression interface. Python and Rust receive idiomatic function signatures and may write multi-statement bodies. All arms may omit a surrounding code fence. The Python control requires a function body including return. The same-answer Python view adds one if absent. Rust uses 1.90.0, optimized with overflow checks enabled. Axiom requires proof of machine safety and mathematical correspondence where requested. The language editor cannot change the signature or the task. This is a requirements track with no supplied functional postcondition. A safety proof cannot establish the requirement.

The [external grader](../eval/pilot_tasks.py) checks 62,246 input tuples across tasks, including extreme and targeted inputs. It compares all result lines outside candidate namespaces. One final candidate only. Count wrong, missing, truncated, timed out, rejected, noncompiling and crashed answers as failures. Count infrastructure failures in the denominator, flag them separately and stop if a sandbox is unavailable. Use the same three-second execution ceiling. Preserve all records. Do not repair or select generated answers using the grader.

Report observed pass rates and paired percentage-point differences with percentile 95% intervals from 10,000 resamples of tasks within the five strata, seed 3017. This estimates variation across these development tasks, not stochastic model variation. Treat secondary contrasts as descriptive. Keep cold warmup, request time, grading time and tokens distinct. No frontier, cost, replicated advantage or application-level claims.

## Repeat from this revision

Use an empty private output directory outside version control. Run from the repo root. Use the [Linux environment](../eval/README.md) with a standalone rustc 1.90.0, GNU ld and cc. For split Windows and Linux hosts use byte-identical checkout and trial files. The generator and grader check source digests. A started request cannot be retried under the same ID.

```sh
python -m eval.pilot plan
python -m eval.pilot run /path/to/llama-server /path/to/Qwen3-4B-Q4_K_M.gguf ../pilot-003
python3 -m eval.pilot grade ../pilot-003
```

Use `resume` in place of `run` after an interruption. Plan digest `821fa9bda8830746e664c07875ca1ab80e21280dbdab2b9ae30a9d025af26b27`. Archive the complete private trial. Publish only reviewed, sanitized rows.
