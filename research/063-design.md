# 063 · Can a compiler recognize a refactor that changes how a stream is stored?

**16 December 2026 · Development design** · [Sequence semantics](../spec/batches.md) · [Earlier row comparison](../spec/flows.md#preserve-a-protocol)

An agent moves a reversible recoding across duplicate removal. Both pipelines are safe, yet the last word remembered by one can differ from the last word remembered by the other. Checking equality of that storage can reject a correct rewrite. Comparing the final replies of a few examples can miss a regression that only shows up after several inputs.

This experiment tests a different use for observations. A short continuation can suggest a **relation between states**. For example, two accumulators might emit the same value after seeing zero even when their bits disagree. Ask a solver whether that relation holds initially and is preserved for every permitted input. A successful answer can prove a refactor for many more input lengths than were used to propose it.

## Prior work and scope

[Symbolic transducers](https://www.microsoft.com/en-us/research/publication/decision-procedures-for-composition-and-equivalence-of-symbolic-finite-state-transducers/) motivate comparing functions on lists. [Relational verification](https://www.microsoft.com/en-us/research/publication/relational-verification-simd-loop-synthesis/) relates two program executions. [Distinguishing sequences](https://archiv.infsec.ethz.ch/intranet_secured/r/1/chow-testingFSMs.pdf) use future inputs to separate states. [Houdini](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/paper-70.pdf) removes candidate annotations that cannot be established. The question here is how well a small conjunction of projected storage values and continuation tests handles Axiom's existing pipeline representation. No general novelty or completeness claim is intended.

Limit the first implementation to map, where, take, unique, scan and terminal reduce. Defer reordering stages. Require the same input and output encoding, limit and interface contract. Reverify each side independently. Compare well-framed input sequences including the empty sequence, with successful allocation and I/O. The comparison cannot authorize a native optimization or substitute for either safety proof.

## Procedure

Use one transition per input word, with an emission flag, an emitted value when present and a separate state slot per stateful stage. A filter may stop a word before it reaches later state. An ordinary pipeline can emit at most one word per step. A reduction produces one terminal result even on empty input. Equality on all prefixes gives an induction rule that compares the current emissions, or the two terminal values after each step for reductions.

Compare four methods on identical programs. **State** tries matching stored values, saturation counters and simple affine relations suggested by concrete traces. **Projection** also compares stored words after adjacent output mappings and clipped counts. **Future** adds proposed equality of the behavior under short shared continuations to State. **Together** uses both additions. Check each surviving conjunction at initialization and after one arbitrary step, including the actual output obligation. A candidate predicate may be discarded, never trusted based on observed traces. Refutation requires a legal input replayed through the original materializing interpreter with different complete outputs. A failed induction, unrepresentable witness, unsupported stage or solver timeout cannot count as a difference. Limit direct symbolic witness search to four records. Record other unresolved cases as such.

Freeze a public challenge of 24 intended rewrites with a paired faulty alternative for each before measuring the methods. Include stateless reordering, count bounds, duplicate suppression, scan recoding, composition of accumulators and reductions. These are designed stress tests. Check positive identities independently and supply a concrete triggering word sequence for every negative outside the comparison code. Do not feed those triggers to the checker. Vary method order. Check both hosts and compare all replayable failures against compiled execution. Add a separate small-domain differential exercise covering mismatched operations and input lengths.

## Adoption

Primary measure is the number of positive rewrites proved by Together beyond State. Require at least four more on each host with no lost proof. Require at least 22 of 24 faulty alternatives refuted and p95 under two seconds per comparison on the development host. Reject on **any** false proof, false refutation, replay disagreement or native divergence. Report unsolved cases, solver calls, timing and the contribution of the two additions. Treat the cases as a fixed engineering suite. Inference about a broader population would need independent projects. The first release, if the gate passes, must expose uncertainty and the proof boundary to installed agents. It must not change existing native lowering.

## Fixed challenge

[Programs and independent references](../bench/sequence_cases.py) · [Admitted identities](063-admission.csv)

Each case declares three programs with a u8 input, a u32 little-endian output and a maximum length of 1,048,576 records. The two positive programs must both agree with an independent Python calculation on the empty sequence, all 256 single bytes, all two- through four-byte words over 0, 1, 2 and 255, four seeded longer words and the negative trigger. The trigger may duplicate another test. Every faulty variant must disagree on that explicit input. All three programs must be well typed and independently verified. These checks are finite evidence about the fixtures. They cannot establish all-length equivalence.

Run `python -m bench.sequence_cases research/063-admission.csv --check`. Windows and Linux reproduced the same 24 identity triples and 14,352 sequence checks, with two positive executions per check and 24 negative controls. Freeze this version before measuring proof outcomes.

## Implementation and reproduction

[Paired execution](../axiom/batch_state.py) · [Induction and replay](../axiom/batch_relation.py) · [Finite-domain control](../bench/sequence_small.py) · [Measurement and native checks](../bench/sequence_study.py)

First run both existing safety proofs. The paired checker accepts at most 16 stages per program with at most eight stateful stages. It checks the empty input separately. For nonempty inputs the state contains counts, the last word plus its presence flag, and accumulator values. The proof uses the verified element semantics over reachable states. Symbolic values outside that set can make a proposed relation fail. A safety failure, unknown entailment, unestablished induction or input outside the checker scope gives no equivalence claim.

State proposes equality and affine links from the empty prefix, three singletons and both program samples. Projection can additionally carry a stored value through adjacent maps or relate take counters clipped to the smaller quota. Future tries the continuation zero and then inputs from failed step obligations. A failed continuation can be extended by prepending the symbol that led to it. Try at most six continuations of length at most four, with at most 48 induction steps. Drop failed candidates. Each surviving predicate must hold initially and the entire conjunction must survive an arbitrary legal input while observations match. A concrete difference must replay from initialization. The timing budget is 5,000 ms shared by safety and comparison queries. Record full elapsed time.

```sh
python -m unittest discover -s tests -p test_batch_relation.py
python -m bench.sequence_small "$finite"
python -m bench.sequence_study measure "$results"
python -m bench.sequence_study native "$results" --out "$native"
python -m bench.sequence_study report "$results"
```

Use new paths per host. The measurement order shuffles the 48 pairs with seed 631199 and rotates the four methods. The native run builds both guarded and optimized binaries, then checks every reported witness plus the independent trigger, empty input, an edge sequence and four cycles through the byte alphabet. The finite control compares every unordered pair of 24 programs in two settings. In the first it partitions all byte sequences through length two by their exact outputs. In the second the shared first operation takes the remainder modulo four. Its entire image through length six is enumerated. The proof code sees neither partition.

Before the 48 challenge pairs, [finite checks](063-small.csv) on Windows and Linux returned byte-identical aggregate CSVs. On each host there were 1,710,096 independent materializing executions across 24 programs in two settings. Among 552 comparisons, 530 concrete differences replayed, 11 equalities were proved, 11 equalities remained unresolved and no decisive answer contradicted the exhaustive partition. The two-record setting includes a case where “take two” and “take three” are equal by the input limit. The current unbounded induction is deliberately incomplete there.
