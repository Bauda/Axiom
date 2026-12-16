# 033 · Turn failed proof traces into tests for other compositions

**16 December 2026 · Compiler development result.** [Protocol and prior work](033-design.md) · [Original tasks](../bench/assembly_cases.py) · [Partial contracts](../bench/assembly_partial.py) · [480 attempts](033-assembly.json) · [Native checks](033-native.csv)

**Result.** Across 80 module variants, the search using equation preference and hypothetical test rows proved all 80. It examined 4,633 calls compared with 33,263 for the previous full-structure refinement at the same coverage. We adopted the combination for [`axc module compose`](../spec/modules.md#component-search). No language model was needed for these supplied contracts.

## What changes during search

Suppose a component returns 21 on input 5 and promises only that dividing the result by four yields the input. A caller that relies on 21 exactly can be refuted by a hypothetical 20. Both satisfy the guarantee. A second caller that only needs the quotient can work with either. Keep the real test on 5. Add a row where just that call returns 20 and screen the other proposed callers with both rows. A component with a stronger guarantee may be worth retaining even if it gives the same answer in real execution.

Each row holds a finite table of named calls and typed argument tuples from a failed modular proof. Recompute the downstream arguments using **the hypothetical results** and check every participating contract. The generator can apply this table in new contexts. If two calls on identical arguments require inconsistent results, fall back to retaining structural distinctions. New rows can guide search and reject proposals. They cannot establish correctness or alter a saved implementation.

## Comparison

The first twelve calculations had APIs with exact equations. The additional eight each require a component with a less specific guarantee. There are four catalogs per calculation, including an earlier same-output component with a weak interface. Each method sees all 80. Counts include failed searches.

| Method | Original /48 | New /32 | Calls examined | Terms kept | Solver queries | Total s | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Exact components only | 48 | 0 | 2,124 | 891 | 3,338 | 13.02 | 301 |
| Equation preference | 47 | 16 | 26,848 | 4,562 | 3,836 | 16.55 | 307 |
| One bit for any weak guarantee | 48 | 16 | 28,923 | 4,659 | 3,875 | 18.61 | 335 |
| Preserve challenged structures | 48 | 32 | 33,263 | 25,089 | 4,848 | 20.07 | 428 |
| Hypothetical tests | 48 | 32 | 17,486 | 5,136 | 4,709 | 17.96 | 413 |
| **Equation preference and hypothetical tests** | **48** | **32** | **4,633** | **1,714** | **4,533** | **16.15** | **307** |

The combination added 21 hypothetical tests, made 186 substitutions and added 60 ordinary inputs from replayed failures. It used 86.1% fewer applications and retained 93.2% fewer terms than preserving challenged structures. These are counts of work. Timings on Windows include competing local inference. Do not interpret the count reduction as an equivalent latency improvement.

The paired coverage gain over equation preference alone was +21.25 percentage points [11.25, 32.50], and +20.00 [10.00, 30.00] over the extra bit. It tied both full structural refinement and hypothetical tests alone. Intervals resample the 20 underlying calculations, with four catalogs kept together. The constructed frequency of partial guarantees is part of the design. These intervals do not generalize to a population of repositories.

The crowded bonus case took 431 applications and two proof attempts with the combination, versus 12,100 and sixteen for structural refinement in this run. The latter examined 17,593 in [032](032-results.md). A solver can return different satisfying models, even with a fixed seed. Search order and resource limits matter.

All 80 distinct verified programs matched 19,048 independently specified outputs in the interpreter and isolated Linux native execution. Constant-output mutations were rejected for all 20 computations. Tests also reject fabricated out-of-range values and illegal hypothetical inputs and check conflicting results for the same key.

## Second host environment

A [Linux repeat](033-linux.json) under WSL2 on the same machine reproduced all 480 statuses and replacements. It examined 4,658 applications with the combined method versus 35,261 with structural refinement. Combined time was 15.34 s versus 15.83 s. Tests without equation preference took 13.70 s. That reversal in elapsed time reinforces the need to distinguish proposal counts from latency. The first collection used the prototype on dev19 and the repeat used dev20 with the same search settings. Both sessions shared the machine with other development work.

## Reproduce

Use the commit introducing this note. Start with the [Linux judge prerequisites](../eval/README.md) for native validation.

```sh
python -m bench.assembly collect --matrix 033 ../proposals.json
python3 -m bench.assembly native --matrix 033 ../proposals.json ../grades.csv
python -m bench.assembly report --matrix 033 research/033-assembly.json research/033-native.csv
python -m bench.assembly report --matrix 033 research/033-linux.json research/033-native.csv
python -m unittest discover -s tests -p test_compose.py -v
axc module compose examples/layout-gap.axm layout.border -o layout.axm --json
axc module run layout.axm 4 --json
```

The example should return 40. An ambiguous caller specification is still refused. The mechanism does not infer a user's requirements or establish that a given contract captures them.
