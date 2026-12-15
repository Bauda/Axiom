# 003 · Checked mathematical intent helped, Python remained competitive

**2026-12-15 · One-shot, local Qwen3 4B Q4_K_M.** [Frozen design and code](https://github.com/Bauda/Axiom/tree/3c9f599e44fa2f1ab7ac1979153f9b5b373f256e) · [Design](003-design.md) · [All 320 outcomes](003-attempts.csv) · [Diagnostic wrapper replay](003-wrapper-replay.csv)

**Result.** With identical generated answers, Axiom's mathematical translation passed 11/40 public development tasks and its direct machine arithmetic passed 4/40. The difference was **+17.5 percentage points** (95% stratified paired bootstrap +7.5 to +30). The optional `return` also helped (+17.5 points, +7.5 to +27.5). These effects overlap. Running those same mathematical answers as Python passed exactly the same 11 tasks. The experiment demonstrates a compiler improvement over a weaker Axiom configuration. It does not show a language advantage over Python.

## Failure analysis changed the comparison

Two preregistered controls had a serious interface limitation. Despite the body-only prompt, Qwen returned 31 complete Python functions and nine complete Rust functions. Wrapping them as function bodies made the Python outer function return nothing and the Rust outer function fail type checking. We preserve those failures below and reject any conclusion of superiority based on them.

For a **retrospective diagnostic**, we normalized matching full functions and bodies uniformly before execution. We did not change model text to correct logic, regenerate, choose between answers or consult tests during extraction. The replay recovered 15 Python and two Rust successes. It moved Python to **17/40**, ahead of Axiom, and Rust to **9/40**. Axiom minus Python was −15 points (−32.5 to +2.5), and minus Rust was +5 points (−12.5 to +22.5). These post hoc comparisons are inconclusive. Use a fresh registered comparison with robust adapters.

## Original outcomes

| Method | Passed | Input + output tokens | Model request s | Build and grade s | Total s per pass |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mathematical | 11 | 6,136 + 1,126 | 31.44 | 12.59 | 4.00 |
| Machine arithmetic | 4 | shared | shared | 5.32 | 9.19 |
| Strict mathematical syntax | 4 | shared | shared | 3.75 | 8.80 |
| Same-answer Python | 11 | shared | shared | 1.80 | 3.02 |
| Python body only, flawed interface | 2 | 4,736 + 1,641 | 18.75 | 1.78 | 10.26 |
| Rust body only, flawed interface | 7 | 5,030 + 2,305 | 25.35 | 70.44 | 13.68 |
| Prefix | 0 | 7,772 + 2,146 | 24.61 | 0.95 | No finite value |
| Constrained prefix | 0 | 7,772 + 1,012 | 17.65 | 12.32 | No finite value |

For each method, seconds per pass includes the model request and grade time for *every* attempt in that method. Shared rows are counterfactual views of one set of answers. These are sums of observed stages. Generation and evaluation ran sequentially in separate batches. They exclude transfer, startup and researcher labor. The first generation took 17.32 s and was charged to the mathematical arm. Later tasks were much faster. Mathematical median request-plus-grade time was 0.712 s, p95 1.157 s, successful median 0.765 s. It used 660.2 model tokens per pass, including failures. No paid calls. Wall energy, monetary cost per success and human labor per task are unknown.

The mathematical arm passed 2/8 numeric, 3/8 decision, 0/8 state, 3/8 change and 3/8 repair tasks. It produced 14 executable wrong answers, four unproved formulas, seven syntax errors, two unbound references and two type errors. The grammar produced 40/40 complete typed answers, including 14 unverified and 26 wrong. Further grammar tuning alone looks unlikely to fix these failures. Behavioral grading was essential even for verified implementations.

## Measurement details

All 200 local requests returned. They consumed 31,446 input and 8,230 output tokens, none reported cached. Weight validation, startup and a separate warmup greeting cost another 6.14 s and 21 tokens in this run after driver calibration. Median reported generation throughput was 101.9 tokens/s. The observed worker peak working set was 3.35 GiB and sampled total GPU occupancy reached 4,724 MiB, including unrelated desktop usage. GPU samples began after startup. The machine had an 8 GiB Turing GPU. A board-power sample is insufficient to price local computation.

Each accepted Axiom change built an x86-64 ELF object and passed external execution. The parent compared exact output lines in Linux namespaces. No model called the grader or selected a second candidate. Ten thousand task resamples within five strata estimate across-task variation. Identical matched outcomes give a degenerate observed interval, which does not establish equivalence. There was one run per cell, small tasks, a single local model, no tool turns and no independent holdout. This is diagnostic evidence only.

## Reproduce

Use the [frozen revision](https://github.com/Bauda/Axiom/commit/3c9f599e44fa2f1ab7ac1979153f9b5b373f256e) and the [study instructions](003-design.md) for generation and grading. From a current checkout run

```sh
python -m eval.analysis research/003-attempts.csv
python -m eval.analysis ../my-results.csv --from-trial ../pilot-003
python3 -m eval.wrapper_replay ../pilot-003 ../wrapper-diagnostic
```

**Next question.** Can we accept the full programming shape a small model naturally emits, prove it, then use behavioral discrepancies to elicit a smaller decision? Preserve conventional controls with the same extraction and feedback. Keep these tasks for development.
