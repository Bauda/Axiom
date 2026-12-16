# 044 · Can a small agent change a feature while replacing a dependency?

**16 December 2026 · Development protocol.** [Migration precursor](043-results.md) · [Earlier interactive experiment](035-design.md) · [Module semantics](../spec/modules.md)

An existing project has two local adapters in need of replacement. One client will be changed and a second client must keep its old behavior. The owner has authorized the same new package in every language and wants thin adapters so the business calculation lives in one place. Every solution must implement the feature and preserve both old interfaces on all inputs. We will not ask a model to select the authorized package. We ask whether delegating the compatibility work helps it complete the whole request.

This is a small controlled experiment in compound changes. External benchmarks such as [CodeMEnv](https://aclanthology.org/2025.findings-acl.140/) and [RefactorPlatform](https://aclanthology.org/2026.emnlp-demos.29/) address much broader migration and repository behavior. Our projects and oracles are new, self-authored development fixtures. No external or blind performance claim is possible here.

## Testable predictions

- Primary comparison is **Axiom with migration and compact context minus ordinary Python** on full task acceptance. Choose Python from the earlier local development results. Predict at least a five-point gain with a positive lower bound of a paired 95% interval. Count failures on either part as a failed task.
- Separate migration assistance from syntax by testing a manual Axiom editor against the full-context assisted editor. Compare compact and full context with the same automatic mechanism. Require positive lower bounds and at least five observed points for an acceptance improvement. With tied or better acceptance, a saving of at least 30% in all tokens per success can instead support a smaller-context default. Report any losses.
- Give Python an independent automatic migration algorithm that has no Axiom proof dependency. Compare it with the primary arm, even if it matches or beats the primary. A positive primary result alone would be a system advantage on this task mix. To attribute an additional quality advantage to Axiom over this purpose-built control, require the same five-point and positive-lower-bound test against assisted Python as well. Treat secondary contrasts as exploratory.
- Replay completed Axiom solutions on ordinary Python to check transfer. No extra inference on this replay. Include failed attempts and original tool work in any transfer cost. Report explicit gaps, including compiler rejection of behaviorally correct changes if measured.

## Tasks and information

Write twenty independent projects in five families, four projects per family. Give each project two different natural-language change requests, both starting from the original code. Use 40 tasks and three independently seeded attempts per condition. In each project two old functions consume one byte and return a byte. A caller computes a byte using the input, a Boolean feature flag and both results. A separate readout accesses the existing results. The old requirements deliberately allow several return values on at least one API. The new library supplies typed unary byte functions, including distractors. Require preserving both old results using only nested calls to that library and the original parameter, at most 32 calls each. Give the feature editor one side-effect-free expression over its four arguments. The approved locations, types and edits are identical across conditions.

Publish the two old formulas, replacement library including any preconditions and guarantees, original caller, owner request and two revised examples. From the 512 legal inputs choose one uniformly from changed results and one from all remaining inputs. Use independent random seeds 440511 plus zero-based task number in corpus order. Never choose examples with a synthesis result. Verify both old functions on all 256 inputs, and the old and both new callers on all 512 with separately written formulas, the Axiom interpreter, native Axiom, Python and Rust. Confirm the new examples reject the original policy and a plausible API mutation fails even when the primary client masks the error. Keep expected tables and solutions away from the editor, search and public checks. No replacement of tasks after assistance is measured.

## Conditions

| Arm | Compatibility | Feature editor | Context |
| --- | --- | --- | --- |
| python | Qwen writes both wrappers | Ordinary Python | Full |
| rust | Qwen writes both wrappers | Rust 2021 | Full |
| manual | Qwen writes both wrappers | Axiom checked infix | Full |
| packet | Axiom verified migration | Axiom checked infix | Full |
| compact | Axiom verified migration | Axiom checked infix | Client and old formulas |
| dynamic | Independent Python exhaustive migration | Ordinary Python | Client and old formulas |

The controller handles namespace moves, scaffolding, file locations, invoking the compiler, checking the result and retaining earlier edits for all arms. Give ordinary editors Python interpreter and Rust compiler feedback and public executions in Linux isolation. Axiom uses the shipped migration command's implementation, with caller formula editing against checked calls. All conditions get compatibility checks over all 256 inputs from the **original program** and the same two public examples for the feature. None get a new contract specifying the feature. Compact context hides implementation work already done and the replacement library once the two adapters are fixed. It retains all information needed to implement the feature. If an automatic migration cannot complete, revert to the appropriate full manual editor within the same budget.

The independent dynamic control enumerates the same approved unary calls to depth five, up to 24,576 examined terms per endpoint. Execute Python implementations to obtain their complete byte tables. Compose tables and merge identical partial functions. This unusually strong control exploits a tiny finite domain. It must use no target values or Axiom choices. Count the measured time and any setup for both automatic methods on every attempt. Also report success of each mechanical step before model editing.

## Procedure

Use local Qwen3 4B Q4_K_M under the pinned b13335 Vulkan worker, 8,192 context, no prompt cache, and the 512 reasoning plus 256 visible token configuration of 035 on all turns. Use seeds 440513, 440519 and 440537. Shuffle tasks within each seed and rotate all six arms per task. Keep one final candidate. Up to four model turns per attempt with a 60-second request cap. Stop on the first public pass. Keep a combined 90-second limit for preparation, editing, tool calls and external grading. Infrastructure failures invalidate the complete comparison. Malformed replies, truncation, budget overruns, unsupported edits and uncorrected compilation errors stay in the denominator. Preserve the first replies and repairs privately, with immutable claim and event receipts. Never regenerate a claimed attempt. No paid calls.

Seal all 720 attempts before computing feature grades. Require exact typed outputs from isolated candidate processes, including freshly compiled native Axiom. Treat failures on unexposed legal inputs as failures even if the public run succeeded. Disallow edits outside the slots or use of the grader. Report public passes, first and final accepted attempts, missed changes, regressions, failure classes, solver and tool work, model calls, all processed tokens, generated and visible tokens, latency, success versus budget and gross GPU-board energy where available. Hardware time, electricity and operator labor require explicit evidence for monetary claims. Do not equate GPU energy with system energy.

Weight projects equally, averaging the two tasks and all three seeds within each. Compute 10,000 paired resamples of the 20 projects with seed 440543, keeping all arms, tasks and repeats together. Report a stratified sensitivity check resampling four projects per family. Show per-family and per-seed totals. Cost per accepted task charges all failures. No hosted comparison, independent holdout or proof of general economic parity in this experiment.

## Eligible projects

[Requests and libraries](044-public.json) · [Verification table](044-admission.csv) · [Admission checker](../eval/upgrade/admission.py) · [Authoring helpers](../eval/upgrade/corpus.py)

We verified all 20 original programs and both revisions of each. The 60 programs agreed with separate formulas on 30,720 client outputs and 15,360 archived pairs per execution path in Python, Rust, the Axiom interpreter and standalone native Axiom. Of 20,480 revised outputs, 6,929 change and 13,551 remain the same. The smallest revision changes just one output. The original decision fails at least one of the two published examples on every task.

The archive exposes two compatibility results in a single integer, 256 times the first plus the second. In every project, substituting a similar but wrong wrapper changes old results while leaving the decision intact on the untouched branch. All 20 of these substitutions were caught in Python and interpreted Axiom even with both feature examples on that branch. In total 4,688 archived pairs changed under these mutations, with zero changes to the 5,120 selected client outputs on either path. This tests that a feature example cannot certify a compatible migration.

The user-visible manifest contains the old code, complete old compatibility observations, the two revised examples and written request. New feature formulas and remaining expected outputs are not supplied to the editor. Reference implementations here are public development fixtures. The isolation boundary protects the evaluated model from unintended hints. These tasks are unsuitable as a secret holdout.

Run on Linux with [the isolated judge](../eval/README.md) using the exact frozen revision.

```sh
python3 -m eval.upgrade.admission ../requests.json ../admit.csv
cmp ../requests.json research/044-public.json
cmp ../admit.csv research/044-admission.csv
```

The public task file SHA-256 is `1090521af70c59729259e9e0fd1ddc7e5ab1c4fa91d355e2adb070364ecb59be`. The admission file SHA-256 is `c680d5894ceea366646d2cc1700120cc4510f7e8b741cbb18dc069ebe81f340a`.
