# 055 · Do neighboring-input probes help new migrations?

**16 December 2026 · Development protocol.** [Known outliers](052-results.md) · [Earlier search](051-results.md) · [Contracts and settings](../spec/modules.md#infer-new-settings)

## Prediction

With a constant initial sample, small intervals and special outputs can be invisible to an ordinary fit. Ask for adjacent inputs that give different outputs in the old program. Use a direct SMT check for these advisory questions only. Expect the method chosen in 052 to retain every migration solved by the shipped fallback while reducing the number of complete adapters that need verification. A meaningful gain must survive the removal of any single project.

## New tasks and admission

Use 30 new self-authored projects in three equally sized groups. Run two library layouts for each project, exchanging the order of the intended operation and a plausible distractor. Keep all 60 settings in every result.

1. **Sparse** includes short signed and unsigned intervals, isolated values, periodic markers and complements. A method that only helps near the signed minimum should fail to dominate.
2. **Plateaus** includes clamping, conversion, quantization and piecewise numeric behavior. These cases test the overhead paid when the seed already distinguishes some outputs.
3. **Mixed** includes two varying inputs, switches, disjoint preconditions or restrictions on legal coordinates. Some changes cannot be located by varying one adjacent input.

Each project has an old implementation, a permitted replacement package with two operations, a live client and an archive client. Each proposed adapter must call exactly one new operation, use each old parameter once and infer one or two typed literal settings. The names of clients, target package and old API are public. Keep the known solution and oracle out of the search. No selecting tasks on method behavior. Include rare outcomes and unequal valid domains.

Before running a method, resolve and prove both layouts of every original and known replacement. Check equivalence of the old and new interfaces and all other surviving bindings. Compare both clients and the migrated operation with the independent oracle in the interpreter and isolated native executable. Check complete small domains and fixed samples on wide types, including both neighbors of legal landmarks. Reject an incorrect replacement on at least one valid input per project, requiring the candidate to be compilable and its declared preconditions to hold. Publish the exact admission identities and input counts before collecting outcomes.

## Methods and checks

Use [the controlled implementations](../bench/shortcuts.py) from 052. Fallback is the dev32 behavior. Direct is primary. Early universal fitting and the generic solver for advisory probes are secondary controls. The new queries must never authorize publication. Give every method the same immutable starting document, output check, 12-second search allowance, proposal and execution bounds. Track timeouts, queries including failures, complete proposals, measured time, old evaluations, restarts and probe failures. No retries for analysis. Stop if replay ever disagrees with a proof or a reported result.

Use one shuffled run per system with seed 550809. Keep the same order on Windows and Linux. Report both separately. An independent GPU model study may be active. Keep CPU benchmarks, full test suites and unrelated solver jobs out of the two collections. A user-mode virtualized machine can introduce variation. Treat proposal counts as the primary effort metric. Reprove, compare and execute every distinct successful snapshot against the independent client and operation tables, including all unsuccessful approaches in the quality and work denominators.

## Decision rule

Compare direct with fallback on each system. Require all of the following before integration.

- No loss of any successful setting. No incorrect result.
- At most 70% as many complete proposals, with the upper paired 95% resampling bound below 1.00 on each host. Also require at most 85% of total proposals after removing **each** single project in turn.
- At most 1.10 times the total elapsed time and at most 1.25 times the p95 on both hosts. After removing any one project require total time at most 1.20 times fallback. This protects against a single unusually favorable timeout.
- Recheck all successful settings from 046 and 051 before changing a default. Retain the same proof and output protections.

Use 10,000 paired project bootstrap resamples with seed 550811. Keep both layouts and all methods together within a sampled project. Use the existing [paired estimator](../bench/defaults.py), showing the three group summaries as well. If a secondary control satisfies the same gates and uses fewer proposals and less total time than direct on both hosts, prefer it. If the primary fails, keep the current compiler behavior. Report the nearest loss or costly case and use fresh evidence for any revision.

This comparison concerns the compiler's ability to infer settings. It cannot show that a model can understand or implement the rest of the user's requirement.

## Admission record

The [admission file](055-admission.csv) fixes the 60 layouts before search. Both execution paths agreed with the independent oracle on 967,092 results each across the originals and replacements. Each also reproduced the compiled negative controls on 161,182 inputs. All 60 controls differed from the oracle, on 70,204 inputs in total. The Windows replay matched the Linux record.

```sh
python -m bench.probe_admission research/055-admission.csv
# On the isolated native test host, use a fresh path to rebuild the whole record.
python -m bench.probe_admission admission.csv --collect
cmp admission.csv research/055-admission.csv
```
