# 056 · Does a rough first draft transfer to new projects?

**16 December 2026** · Prospective development protocol · [Earlier replay](053-results.md) · [Editor design](035-design.md) · [Installed advice](../spec/modules.md#read-a-rough-draft)

A secondary result in 053 suggested that an incomplete Python expression can identify the intended Axiom component graph. The short and expanded searches each solved 45 of 120 on those familiar tasks. Seven successes in each direction changed hands. Prefer the smaller shipped method here. The test is a new round of data collection with the rule fixed in advance.

[Synchromesh](https://arxiv.org/abs/2201.11227) constrains decoding. [HySynth](https://arxiv.org/abs/2405.15880) guides search with a learned approximation. [Synthesize, Execute and Debug](https://proceedings.neurips.cc/paper/2020/hash/cd0f74b5955dc87fd0605745c4b49ee8-Abstract.html) studies repair of neural proposals. Our question is narrower. Can one ordinary, unfiltered edit guide a fixed compiler menu even when the edit does not run? Does the same idea work with an independent Python search?

## New requests

Author 20 small projects, four each in commerce, scheduling, transformations, application state and presentation. Give each two distinct feature requests on the same initial branch for 40 tasks. Each application has an existing service, a policy with typed parameters, an existing local library and a bounded input domain. The service calls the policy. Only the policy expression may change. Use natural requests, a description of each existing operation, signature, input ranges and the current implementation. Leave the postcondition open. Give every arm the same two public examples, one changed input sampled uniformly and a second distinct input sampled uniformly from the remaining domain. Use the existing example sampler in application order. No reference expression, grading feedback, private labels or selection by menu coverage.

Before generating menus, check the old and both requested behaviors in each project on **every** legal input. Require agreement of the independent formula, Python program, Rust program, Axiom interpreter and isolated native executable. Check distinct behaviors, preserved and changed rows and a plausible incorrect alternative per request. Publish the tasks, identities and admission counts. Freeze every request before reviewing search yields or collecting model data. These are self-authored public development fixtures. The model sees only the rendered editor view. This is a requirements pilot on component wiring with finite domains, a narrow slice of software development.

## Arms

Use the [035 editor](../eval/rewire/dialogue.py), with **Python**, **Rust**, Axiom **calls** and Axiom **menu**. The first three edit directly. Menu additionally offers up to six verified Axiom expressions with the option to write another. All four get up to four model calls with public compiler or test feedback and stop on the first public pass.

From those same conversations run the following predeclared branches. Each gets one visible first answer, or none for the deterministic control. They share a random draw and each pays in full for using it. They cannot see reasoning, retries, public feedback or the direct editor's verdict. Each produces **one** final candidate. Seal all branches before opening grading tables.

| Branch | Information and decision |
| --- | --- |
| **Guided** (primary) | Use the first Python reply as plain text in dev33's links advice on the ordinary verified menu. Take the earliest best match, or the first option with no overlap. Fail on an empty menu. |
| **Dynamic** | Use the same reply and identical ranker on a menu from an independent Python enumerator. Only public argument and return types, input ranges, Python API implementations and examples are available to that enumerator. Execute its selections as Python. |
| **Expanded** | Use that reply and the 053 full-pool links method, with at most 48 proof attempts and a six-second search budget. |
| **Axiom draft** | Substitute the first direct Axiom reply for the first Python reply on the same short Axiom menu. |
| **Literal** | Submit the first Python answer as written to the ordinary Python editor and stop after one check. |
| **First** | Take the original first verified Axiom option without a model, once per task. |

Dynamic searches in increasing tree size, then function name, with the same ceiling of five calls, 24,576 examined combinations, 65,536 distinct component evaluations, six seconds and six options. Merge expressions by output type and behavior on up to 20 public inputs including the examples. Sample additional unlabeled valid inputs from the whole finite product with a fixed seed. Do not query expected behavior on these inputs. Use only total library functions. Run the independent enumerator in an isolated Python process. The common text ranker has no compiler or oracle access. This control tests transfer to a conventional language augmented with a custom tool. Record the exact overlap between menus. Also run every publicly accepted Axiom final expression as ordinary Python and compare complete output digests.

## Collection and accounting

Use Qwen3-4B Q4_K_M with the [existing pinned worker](../eval/local.py) and [reasoning profile](../eval/sampling.py), prompt reuse disabled, a fresh conversation per cell, 512 thinking and 256 visible tokens budgeted per call. Three seeded repeats (560903, 560909, 560917), shuffled task order by seed and rotating arm order within tasks. This makes 480 physical conversations plus 600 one-turn decisions and 40 deterministic decisions. The time limit is 90 seconds per attempt including preparation, model time, checks and mandatory final evaluation. Cap each model request at 60 seconds. Use the same hardware for all arms, zero paid calls. Record tool, solver, generation, context, stop, truncation, energy and time measurements separately where available. Hardware telemetry is for the whole capture. No inferred wall-power or cash advantage from tokens. Report measured shared work outside the per-attempt timer. Count the full cost of search preparation for each use even when results are frozen and reused. Show costs per success including failures and a charged-time variant assigning the deadline to failures.

Grade in a separate process after validating the complete manifest, event history and selections. Require exact type and behavior on all inputs. Preserve required old behavior and meet every new behavior. A wrong result, invalid edit, unsupported expression, exhausted search or candidate runtime failure counts as a failure. Include failed public checks and timeouts in all denominators. An unexplained tool failure, inconsistent control, corrupted record, interrupted claim or disagreement between execution paths makes the run ineligible. Resume only unclaimed work. Never replace a failed attempt. No post hoc best-of selection. Keep the processed inputs, model outputs and executable candidates private. Publish aggregate and per-attempt measurements with reproduction commands.

## Decision rule

The **primary comparison is Guided minus ordinary Rust**, the stronger direct conventional arm in 035. Compare all arms on the same 40 requests, retaining all seeds, both changes and all arms within each project. Resample four projects with replacement per family, 10,000 paired draws with seed 560921. Report percentile 95% intervals for differences in success rates and ratios of tokens and active seconds per success. Report per-family rates, median, p95, failure stages, regressions, successes at each achieved budget and how frequently a correct answer was available. Treat a zero-success denominator as unbounded.

Require a lead of at least five observed percentage points with a positive lower bound over Rust and no observed increase in tokens or active seconds per success to advance this policy. Also compare to ordinary Python, menu, calls, first, literal, expanded, Axiom draft and dynamic. If Dynamic is competitive, attribute the improvement to transferable search assistance. Require a positive lower bound over both ordinary Python and Dynamic before attributing an advantage specifically to the Axiom implementation. Report any tradeoff even if the primary test passes. No secondary result can rescue a failed primary test. This pilot cannot establish general language superiority or an advantage over a hosted frontier model.

## Admission and reproduction

The [40 requests](056-public.json) and [admission table](056-admission.csv) are fixed before generating assistance. The 20 initial programs and 40 revisions agreed with the independent formulas on all 90,570 inputs in each of four execution paths. The revisions require 29,780 changed and 30,600 preserved results. The [40 deliberate errors](../eval/sketches/mutations.py) also executed consistently across all four paths. They disagreed with the target on 13,526 of 60,380 inputs. All 40 would fail complete grading, but **26 passed both examples**. The admission checks use the entire domain, including the two public cases.

Use the [Linux evaluator](../eval/README.md) with the pinned tools. Choose new output paths. The first command is independent of candidate generation. The second uses only public project materials. The Python enumerator samples without replacement using seed 560929 after placing the two public inputs first.

```sh
python3 -m eval.sketches.admission ../requests.json ../admission.csv
cmp ../requests.json research/056-public.json
cmp ../admission.csv research/056-admission.csv
python3 -m eval.sketches.prepare ../menus.json
```
