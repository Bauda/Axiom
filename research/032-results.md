# 032 · The observable output can be the wrong search key

**16 December 2026 · Compiler experiment.** [Protocol](032-design.md) · [Task generator](../bench/assembly_cases.py) · [All proposals and costs](032-assembly.json) · [External grades](032-native.csv)

A caller needs a promise it can rely on, even when two components compute identical values today. In one regression, both increment their input. One contract only bounds the output. The other specifies the exact increment. A solver may legally supply zero to a caller of the former on input five. The implementation returns six. No additional ordinary test distinguishes the two APIs. Keeping only one function per observed output can hide the useful one.

The prototype [enumerates typed call trees](../axiom/components.py), reusing common subexpressions. It [replays failed proofs](../axiom/compose.py). A real failure adds its input. An abstract failure identifies the first call where the implementation differs from the solver's allowed result. The next round keeps structurally different terms involving that interface separate. All proposals use the ordinary checker. The outer caller must also prove.

## Results

Twelve calculations each have four variants. Every method faced the same deadline, term budget, seeds and domains. Windows timings include proposals, proof, and a fresh complete module check on success. A separate local inference job was active. Treat differences in timing as exploratory. Totals include unsuccessful searches.

| Method | Proved | Applications examined | Solver queries | Total s | p50 ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Keep each typed tree | 48/48 | 40,844 | 2,851 | 13.631 | 120 | 1,605 |
| Merge by observed output | 24/48 | 62,335 | 1,813 | 8.583 | 105 | 712 |
| Put exact equations first, then merge | 47/48 | 3,761 | 2,554 | 9.817 | 115 | 817 |
| Separate all non-equation paths | 48/48 | 33,838 | 2,897 | 14.172 | 126 | 1,213 |
| Separate interfaces after a failed proof | 48/48 | 29,161 | 2,863 | 12.255 | 126 | 1,342 |

The unrestricted scalar solver solved the twelve relations independently in 0.231 s combined. It could write new arithmetic and did not need to use the supplied library or check the calling module. Use it when that freedom exists.

The adaptive improvement over merging alone was +50.0 percentage points [50.0, 50.0]. The interval is degenerate because every calculation gained exactly two of four deliberately engineered variants. The improvement against equation-first search was +2.08 points [0.00, 6.25]. Two simpler methods tied on coverage. In particular, keeping all trees was cheaper at the median. The targeted strategy inspected 28.6% fewer applications than that control. This comparison says little about unrestricted software development.

The equation-first ordering missed the crowded bonus calculation. An unrelated division helper produced an output sufficient on the initial samples. A legal hypothetical result differed at input 3. Merging discarded further alternatives before a stronger composition could be checked. The adaptive search solved this one case after examining 17,593 applications, or about 60% of the entire method's work. Preserving whole trees involving challenged interfaces is expensive.

## Independent checks

The comparison produced 60 distinct complete programs, including scalar controls. All 17,340 admitted inputs agreed with independently written formulas under both the interpreter and Linux native execution in a separate judge. The ordinary verifier rejected a constant-output mutation per calculation. Unit tests cover an impossible goal, ambiguity, invalid domain, unsafe library, unrelated failed caller, absent solver, exhausted budget, unapproved writes, zero-call identity and nullary components. No assistance from a model went into a proposal.

The refinement recovered all the planted gaps. Before choosing a default, test whether the permitted alternative value itself makes a more economical search input. Include components whose guarantees determine only a quotient of the result. These are absent from this first matrix.

```sh
python -m bench.assembly collect ../candidates.json
python3 -m bench.assembly native ../candidates.json ../grades.csv
python -m bench.assembly report research/032-assembly.json research/032-native.csv
python -m unittest discover -s tests -p test_compose.py -v
```

Use the revision introducing the results. The native stage uses the [Linux judge](../eval/README.md). A report checks the schedule and matches each distinct program and expected table to its recorded digest. Use the native stage for a fresh execution.
