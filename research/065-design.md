# 065 · Which safe changes are unreachable by safe swaps?

**16 December 2026 · Compiler development protocol** · [Prefix comparison](064-design.md)

A caller wants a validation step to precede a conversion. Swapping the two neighbors may change behavior, even when moving three operations together would be safe. We can test the necessity of a search over complete orders independently of whether a particular theorem prover happens to find the required relation.

[Opening the Black Boxes in Data Flow Optimization](https://www.vldb.org/pvldb/vol5/p1256_fabianhueske_vldb2012.pdf) studies when to reorder user functions. [Kayak](https://www.cs.ox.ac.uk/files/9156/stream-extended.pdf) studies synthesizing verified transformations to streams. This experiment asks a narrower reachability question on named stages in one sequential program. It preserves exact byte order, multiplicity and every permitted input length. It does not measure a speedup.

## Population and commitments

Draw 24 programs in each of five families with seed 650311. Each starts with the fixed map `x % 4` on input bytes. Keep that map first. Permute five other named operations, all closed on the four values, with no syntactically repeated operation in one program. Use a two-byte little-endian output, a limit of 65,536 bytes of input and a true postcondition. Require at least one emitted value on the public sequence `[0,1,2,3,3,2,1,0]` and discard duplicate starting orders. Make these exclusions before looking for useful changes. Record the total draws per family. Freeze every initial order and operation definition before computing the reachability labels.

| Family | Movable operations |
| --- | --- |
| Bijection | Five different permutations of the alphabet |
| Merge | Two permutations and three many-to-one maps |
| Selection | Two permutations, one many-to-one map and two filters |
| History | Two permutations, one many-to-one map, one filter and one adjacent duplicate suppressor |
| Fold | Two permutations, one many-to-one map, one running accumulator and one quota or duplicate suppressor |

Each project generates the ten requests of the form “make this later operation precede that earlier one”. Preserve all five operations and their identities. Allow movement of any other stage to enable the requested change. Every arm faces all 1,200 requests, including impossible ones.

## Independent oracle

Enumerate all 120 orders per program. Use a separate table implementation of the maps, filters and state updates. Explore reachable pairs of states from their real initial values, breadth first, once per pair. For every current pair examine all four input symbols. A difference in emission or value produces a concrete separating sequence. The shortest path to a pair has at least as much remaining length as every other path to the same pair. If no difference exists within the limit, certify that order as equivalent in this finite model.

The fixed map reaches all four symbols. The remainder of each program sees only those symbols. Two prefixes of equal output diverge on their next step exactly when one appends a different record or only one appends a record. Thus synchronized step comparison is sufficient and necessary here. Reductions with end-of-input observations and ordering buffers are absent.

Check the independent step model against Axiom's materializing interpreter for a representative input reaching each individual state followed by each symbol for every order. Also replay every reported difference on the interpreter. Reject any discrepancy. Retain the output digest, visit counts and every difference. Do not equate programs by their digests.

## Four controls and the unrestricted target

1. **Stable.** Always put the first available operation in original order next, subject to the requested precedence. Check that one complete order.
2. **Swap.** Reach other orders using any number of adjacent swaps. Every intermediate order must equal the original on the whole domain. Explore the entire connected component with an exact oracle.
3. **Move.** As above, but allow arbitrary removal and insertion of a single stage in one step.
4. **Block.** Allow removal and insertion of any contiguous group of stages in one step without changing the order inside the group.
5. **Whole.** Any order equivalent to the original, regardless of intermediates.

Among eligible orders, choose minimum pair inversions relative to the source, then lexicographic original indices. Report accepted requests out of 1,200, per-family gaps and the number of sources showing any gain. Also report success among feasible requests, counts of equivalent orders, shortest difference lengths and the distance of each chosen change. These counts describe the generated population. They measure neither model performance nor a production distribution.

Use the gain of Whole over Swap as the primary signal. Require at least 60 extra requests and at least one in a stateful family to pursue a general alternative to adjacent verification. If Move or Block stays within 12 requests of Whole, include it as a cheaper algorithmic hypothesis. A success motivates a bounded search with independent admission checks and model evaluation. It does not justify changing program execution or publishing an edit automatically.

## Frozen cases

[Program list](065-programs.csv) · [Generator and operation definitions](../bench/order_cases.py)

Run `python -m bench.order_cases research/065-programs.csv --check`. All five families needed 24 draws for 24 programs. No draw was excluded. Map names encode the four output digits in order. A filter excludes the suffix digit, a quota keeps that many records, and a scan starts with the declared initial value. Each request changes the relative order of two of the five named stages. Every row pins the original program identity and public sample result.
