# 002 · Successful parsing hid the main failure

**2026-12-15 · Public development study.** The [first run](001-first-contact.md) had many syntax failures. We predicted that typed, constrained decoding would recover useful solutions. We also tested a familiar input surface and a fixed-output compiler ablation.

| Interface | Typed | Passed | Model tokens, input + output | Request time | Grading time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prefix with short example | 1/12 | 0/12 | 2,268 + 217 | 2.94 s | 0.013 s |
| Identical prompt + typed grammar | 12/12 | 0/12 | 2,268 + 203 | 5.23 s | 0.194 s |
| Familiar, checked arithmetic | 4/12 | 1/12 | 1,585 + 161 | 2.42 s | 0.057 s |
| Same answers, proved mathematical translation | 4/12 | 4/12 | shared | shared | 0.444 s |

The grammar removed parser failures on all 12 completions. Seven results were wrong, three overflowed and two divided by zero. The first prediction failed. We retain the grammar as an optional structural tool. The observed end-to-end benefit came from avoiding unsafe intermediates that were absent in the mathematical expression. Each successful mathematical translation proved both correspondence to the supplied expression and the original contract. The proof does not establish that the agent understood the request.

[Outcomes and token counts](002-attempts.csv) contain **36 generations** and **48 evaluations**. The second familiar row reuses the first row's generations. Do not double charge. A separate greeting, model loading and weight validation cost 201.63 s and 21 tokens in this run. No cached input tokens were reported. No wall energy, cost per accepted change or frontier comparison was measured.

## A retrospective syntax repair

Seven of the twelve familiar answers began with a single `return` keyword. We added an optional leading `return` and replayed all twelve unchanged outputs through both paths. This raises checked success to **4/12** and mathematical success to **10/12**. The failures were an unbound name and a mean instead of a median. [All paired replays](002-replay.csv) are exploratory, with no additional generation. This change was chosen after seeing those answers. A fresh test is required.

## Reproduce

Use the [same Qwen and CUDA build](001-first-contact.md#repeat) as study 001. Greedy one-shot generation, 96 output tokens, no tools, seed 20261215, shuffled tasks with seed 3017 and rotated arm order. `eval.projections` freezes rejection of a leading `return` in the original protocol. Grade with the same boundary grid and seeded cases as study 001, additionally requiring proved safety for accepted candidates. Raw responses remain local.

```sh
python -m eval.projections /path/to/llama-server /path/to/Qwen3-4B-Q4_K_M.gguf ../trial-projections
python -m eval.report ../trial-projections ../projections.csv
python -m eval.replay ../trial-projections/attempts.jsonl
```

The [typed grammar](https://github.com/ggml-org/llama.cpp/blob/b13335/grammars/README.md) constrains prefix decoding. The familiar arm changes both prompt and surface. Only the two mathematical lowering comparisons hold generated text fixed. The sample is small, previously inspected and from one deterministic model. No claim about general language quality follows.
