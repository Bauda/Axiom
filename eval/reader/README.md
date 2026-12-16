# Review a patch with an offline conditional likelihood

[Study design](../../research/061-design.md) · [First-choice baseline](../../research/039-results.md) · [Research harness](../README.md)

This diagnostic scores an existing change request as the possible motivation for one edit. The worker never generates an answer. The grade is unavailable to the three processes that build, tokenize and score prompts. These development cases have published historical answers. There is no claim of task novelty or evidence for generalization here.

## Requirements

Use a clean checkout pinned to the same commit on both systems. Preserve LF endings. Follow [compiler setup](../../README.md) with the verification and native extras. Use the existing [policy isolation setup](../README.md) on Linux. On Windows x64 use MSVC, an NVIDIA Vulkan device, and a fresh output directory outside the checkout, visible from both systems.

Supply the original [Qwen3 4B Q4_K_M weights](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/bc640142c66e1fdd12af0bd68f40445458f3869b), the unmodified `llama-b13335-bin-win-vulkan-x64.zip` from [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases/tag/b13335), and a [b13335 source tree](https://github.com/ggml-org/llama.cpp/tree/b13335) with its original headers and license. Use byte-preserving checkout. [Worker setup](worker.py) lists the eight source files and verifies the hashes of those files and the archive. [Model setup](../local.py) pins the weights. Nothing here downloads, installs or redistributes the runtime. MSVC creates short-lived import libraries for the C functions in use. The worker starts with a restricted environment and private pipes.

## Procedure

On Linux, point `$study` to an absent sibling directory for private records. The builder reads the 020 and 031 public manifests. It checks ordered candidate identities against a fixed digest of the 039 generator artifact before any scoring.

```sh
python3 -m eval.reader.prepare "$study"
```

On Windows, set `$study` to the same directory and supply the three input paths above. The first command only tokenizes. The second runs checks on unrelated sentences. The third repeats those checks before measuring the requests. Use one process at a time with the GPU otherwise idle.

```powershell
python -m eval.reader.study tokens $study $weights $archive $source
python -m eval.reader.study warmup $study $weights $archive $source
python -m eval.reader.study score $study $weights $archive $source
```

Stop on any error. Preserve interrupted directories. Do not retry individual candidates, select favorable runs or reuse these local records as instructions for other models. The ledger detects mismatched receipts and accidental changes. Its hashes do not authenticate the machine or operator.

On Linux, after all rankings are sealed, set `$counts` to a new CSV path. The grader replays every compiled candidate and checks the full historical verdict vector. The last command requires only the public counts, prior grade table and the checkout.

```sh
python3 -m eval.reader.grade "$study" "$counts"
python3 -m eval.reader.report "$counts"
```

## Interpretation

* The guard display renders the original ordered rules and a single proposed replacement in familiar infix notation. The impact display also computes each actual change in output or state across the declared domain. Cases can satisfy the invariant without being reachable from initialization. The search for a short condition uses bit sets and exact membership tests within each original rule. Unrepresented groups carry only a partial example. These conditions summarize finite sets and do not replace Axiom's checked arithmetic.
* The assistant prefix uses the no-thinking variant of the template embedded in the model. The actual request is the whole suffix, with no trailing stop token. The C++ worker verifies that the split preserves tokenization, resets memory and computes full-vocabulary log probabilities in nats. The last suffix token is charged even though it needs no further decode. The controls compare the batched calculation with an incremental calculation and independent shorter requests. The maximum difference allowed is 0.20 nats per token across different batch shapes and 0.0001 nats on exact repetition. A simple semantic check requires a higher likelihood for “east” than “west” in a sunrise sentence.
* Setup, warmup and independent grade verification stay separate. Each method pays for the entire menu construction. Guard adds the original presentation and all guard cards. Impact also adds full consequences. For each of these views the measured wall time includes its own score calls and ledger writes plus the full shared decision computation. A rank prior reuses the same measured work. Never add the four view totals to estimate the physical run. `score_ns` is the worker round trip inside `wall_ns`. `prep_ns` is separate. Board samples describe the entire device over the joint scoring phase.
* A score win here could motivate a fresh trial. It could also benefit another language with a comparable search procedure. This analysis does not measure that contribution.
