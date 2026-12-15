# 014 · Can a model revise the inputs of an existing function more reliably than it can rewrite the function?

**15 December 2026 · Prospective development study.** [Cases](../eval/recalculation.py) · [Instructions](../eval/reapply.py) · [Admission](014-admission.csv) · [Controls](../eval/reapply_wrappers.py) · [Analysis](../eval/comparison.py)

The [007 experiment](007-results.md) gave the agent the old output, which only helps on the original arguments. Changing a rate, a flag or an ordering convention can force it to reproduce most of the old formula. The new `prior` operation substitutes named inputs simultaneously and asks the compiler to check the resulting program. The notation draws on [record update](https://haskell.foundation/haskell-2010-revised-report/expressions.html). Here the compiler reuses a complete checked function, checks its input conditions at the changed arguments and retains the original public contract.

## Decision rule

The primary comparison is **axiom-prior minus python** in pass percentage points. Predict higher accuracy using checked edits with partial input substitution. Withhold an improvement claim unless the lower endpoint of the two-sided paired 95% interval exceeds zero. Report time and tokens per pass with failures included. The matched Python view tests whether ordinary code with an equivalent helper gets the same benefit. If only the helper beats plain code, attribute the result to the interface. An Axiom-specific behavioral advantage also needs a positive lower bound against the matched view. Only a separate, independently curated evaluation could confirm a general advantage.

The 40 new public requests cover access, pricing, events, wire formats and batches. Each family has four requests changing how inputs feed the old calculation and four changing the result. Predict the larger effect of the helper on the first group. Compare with the same edit instructions without the helper. Report the two subgroups, lighter decoding, Rust, seed stability and matched controls as exploratory contrasts. A nonpositive point estimate against the no-helper arm on input changes argues against making the helper the default.

| Generation | Model task | Execution views |
| --- | --- | --- |
| python | Implement a Python function with a callable copy of the old function | Python |
| prior | Write a change in familiar syntax with an optional named input update | Axiom and Python with the same helper |
| light | Same prompt as prior, greedy decoding without reasoning | Axiom and Python with the same helper |
| reuse | Same edit policy, helper instruction removed and helper disabled | Axiom and Python |
| rust | Implement a safe Rust function with a callable copy of the old function | Checked optimized Rust |

Every prompt includes the original computation, a natural-language request and a typed signature including the precomputed old output. Python and Rust receive that output for free. Edit views fall through to the old output. Ordinary Python edits use a closure whose immutable defaults capture inputs before the candidate's assignments. They must produce an in-range result on the test inputs. Axiom must prove its safety and its synthesized relation on the full declared domain and pass the same external behavioral tests as the controls. Verification does not validate the agent's interpretation of the request. The independent oracles, admission cases, categories and tests stay outside the prompt.

## Protocol

Use the [007 setup](007-design.md) and [008 sampling settings](008-design.md) with local Qwen3 4B Q4_K_M, llama.cpp b13335 Vulkan, 8,192 context tokens, one worker and prompt caching disabled. Use seeds 141031, 141037 and 141041 for separate repetitions of the whole randomized task order with rotated arms. Greedy repetitions are a stability check. Each request gets one completion, with no tool use, best-of selection, repairs or retries. Generation uses up to 768 tokens including a 512-token reasoning allowance, or 256 tokens for light. Count reasoning tokens and discard reasoning content. Pay for zero hosted calls.

The two reference implementations agree on all **251,203** inputs, including 87,273 that require a change and 163,930 that require preservation. The judge rejects unchanged behavior for every task. Inputs include small exhaustive boolean cases, fixed boundary grids, nearby pairs, seeded random words and specific probes. Test execution uses a separate Linux judge with no ambient file or network access for candidate programs. All 600 responses must be sealed before 960 views are graded. Use the same deadlines, invalidation policy and outcome rules as 007. Count length stops, mixed channels, timeouts, crashes, proof failures and wrong results as failures. A lost response or invalid receipt disqualifies a complete comparison.

Average observations over all three repetitions per task first. Resample paired tasks within family 10,000 times with seed 31037. Report percentile intervals for differences and cost ratios. The `a_only` and `b_only` fields count tasks with strictly higher fractions of passes for that method. All shared-answer views are charged the full cost of their generation when compared individually. Count shared requests once in the study total. This small, author-designed suite cannot estimate population performance or establish cost parity with a frontier system.

## Reproduction

Use the revision introducing this design. The order digest is `f6049d37bb2e1d1e922ccbc2b651f39682327e1266084dd455327ef9aa6ee030`. The source and admission digest is `afb86adc502ae3477954a8af3149e721dc2b771c878d1f865f30543241f55d33`. The admission and score commands require the Linux judge. Use a fresh private output directory. Resume only if interrupted, leaving every original claim intact.

```sh
python3 -m eval.reapply_judge ../reference.csv
cmp ../reference.csv research/014-admission.csv
python -m eval.trial --study reapply plan
python -m eval.trial --study reapply run SERVER MODEL ../reapply
python -m eval.trial --study reapply resume SERVER MODEL ../reapply
python3 -m eval.trial --study reapply score ../reapply
python3 -m eval.trial --study reapply report ../reapply ../attempts.csv
python -m eval.trial --study reapply compare ../attempts.csv
```
