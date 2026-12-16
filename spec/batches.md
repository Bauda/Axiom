# Bounded binary sequences

A batch document denotes a total transformation on a finite sequence of fixed-width unsigned integers, subject to the stated resource and I/O failures. A running program consumes a single binary stream through EOF. Its only result is a binary sequence. A verifier checks the scalar operations, accumulator invariants and a property of each output element. It does not infer a desired algorithm or prove that the output order, cardinality or bytes implement a request.

## Source and identity

Use one UTF-8 TOML document of at most 131,072 bytes. The [examples](../examples/batches/README.md) exercise all operations. Additional fields, declarations of ambient capabilities or spelling a boolean as an integer fail resolution. Require the following fields.

| Field | Rule |
| --- | --- |
| `batch` | Integer 1 |
| `name` | A valid [flow name](flows.md), used only for presentation |
| `input`, `output` | One of `u8`, `u16le`, `u16be`, `u32le`, `u32be` |
| `limit` | Maximum input records, 1 through 1,048,576 |
| `effects` | Exactly `read.stdin`, `write.stdout`, `alloc.temp`, once each |
| `ensures` | A boolean expression over each emitted `x` |
| `sample` | 1 through min(64, limit) valid input integers, producing at least one output |

Zero through 32 ordered `[[stage]]` declarations follow. Each has a unique name and one operation. All expressions use [checked scalar semantics](scalars.md) in infix or in prefix after an initial `@`. Bindings are positional. Values are u32 regardless of wire width. Unchecked casts, holes and free variables are forbidden. The combined expression tree limit is 8,192 nodes in addition to the per-expression bounds. Canonical source must fit the byte limit.

The interface digest binds the formats, bounds, effects and output guarantee. The program digest also binds the ordered resolved stages, including operations, initial values, thresholds, invariants and group counts. Names and sample data are excluded. The proof identity additionally binds sample, compiler and solver versions and timeout. Proof records serve as audit receipts. Every build rederives its proof.

## Operations

Stages consume values in order. Only `reduce` can turn an empty sequence into a nonempty one.

| Stage | Meaning | Extra parameters |
| --- | --- | --- |
| `map = "expression"` | Replace each x by its checked u32 result | None |
| `where = "predicate"` | Keep each x satisfying a boolean predicate | None |
| `unique = true` | Keep the first item of each consecutive run of equal values | None |
| `take = n` | Keep the first min(n, length) values | Integer n in 1 through 1,048,576 |
| `sort = "asc"` or `"desc"` | Order by unsigned numeric value | None |
| `group = "key"` | Stable partition by increasing u32 key, preserving arrival order within each key. Emit the original values | `groups` in 1 through 65,536. Require key below groups |
| `scan = "update"` | Replace each x by the updated state, using the old acc and current x | u32 `initial` and boolean `invariant` over acc |
| `reduce = "update"` | Emit one final state. Emit the initial value on empty input. Must be the last stage | Same as scan |

Each stage has a bounded pass over the incoming values. Adjacent duplicates are tested at the stage where `unique` occurs. For a global distinct set, sort first. The filter `where` restricts the domain of later formulas. A `take` stage limits downstream items but cannot justify unsafe arithmetic upstream. The language permits implementations to evaluate upstream computations after the prefix filled. These formulas are pure and must be total.

## Proof obligations

* Start with any u32 in the input format's range. Prove each evaluated operation safe under all preceding refinements and the active branch. A surviving concrete sample witnesses filter feasibility. Use a solver when no survivor is available. Reject an abstractly impossible filter. Permutation and subsequence operations preserve sound per-element facts.
* For every scan or reduction, prove the invariant expression safe over all u32 states, its truth at the initial state, and its preservation by each update on any incoming element and invariant state. Prove the update itself safe. The next scan stage sees actual symbolic updates. For a final reduction forget the incoming element facts and require the invariant alone to imply the output requirements, including the empty case.
* Fresh integer aliases retain the unsigned range of a bit-vector conversion of at most 32 bits. Prove all keys in bounds. Prove each result fits the wire format and satisfies `ensures`. Reuse only the just-proved wire bound for that result in the output proof. Interpret the declared sample and require nonempty output. A failed sample can disprove a guarantee. A passing example alone never proves it. These checks can refuse programs when the abstraction includes unreachable states. A reported failure replays the offending expression or predicate on its *local* arguments. The argument tuple for a key or invariant failure contains the failed value. A full input reaching that state may not exist.
* A timeout, missing solver or replay disagreement blocks native publication. In a default optimized build, the compiler may discard proved assertion calls and specific proved add, subtract and multiply checks at exact typed expression paths. It emits ordinary integer arithmetic without overflow assumptions. The audit build `--guarded` retains assertion and arithmetic checks. Both builds retain input, space, key, conversion and division guards. LLVM may subsequently simplify provable checks.

The trusted base includes the scalar verifier and encoder, sequence lowering, loop bounds, collection implementations, LLVM and the host ABI. Neither the compiler nor library is mechanically verified. Use the [differential checks](../bench/batch_fuzz.py) and independently check the behavior of deployed programs.

## Resources and effects

Require `--stdio` at process entry. The runtime reads at most one byte beyond the maximum input data to detect excess. Truncation or excess fails the whole operation before output. There is no header, delimiter or padding. Use the specified byte order. The driver owns the staging buffers, publishes bytes after success only and releases all temporary storage. A failed physical write can leave a partial stream. Always check exit status.

The native entry `batch32-v1` is internal to the trusted runner.

```c
uint32_t ax_batch(const uint8_t *input, uint64_t bytes,
                  uint8_t *output, uint64_t capacity,
                  uint32_t *scratch, uint64_t words, uint64_t *written);
```

All buffer pointers must be nonnull, valid for their declared lengths, nonoverlapping and exclusively held for the call. A dummy pointer suffices for zero capacity. Scratch and written require 4 and 8 byte alignment. Byte buffers need no extra alignment. The runtime checks for nulls, scalar alignments and lengths. It relies on its caller for pointer validity, ownership and disjointness. A guest cannot supply pointers or access arbitrary memory.

For n input records the output capacity requirement is n times the output width, or one output item for a reduction. Scratch requires two spans of n words if the program contains a permutation and zero otherwise. The private write cursor starts at zero and advances at most once per input element. A segment can therefore compact its own input in place after reading each current element. The two spans persist across stages. Storage can be reserved without touching every page.

**Sorting.** For at least 256 integers the runtime first counts up to 128 distinct full u32 words in a fixed dictionary. It compares exact keys after hashing. Four probes per element bound the work. On success it orders the representatives, repeats each according to its multiplicity and checks the total. If any value cannot be counted, the original sequence is still intact. The fallback uses four stable byte passes alternating the two spans. Each bucket cursor consumes exactly its observed count, with a bound check before each scatter. Descending order uses the complemented sort key. Counter widths cover the full input bound. Dictionary probing and radix use fixed-size stack arrays.

**Grouping.** The second span holds checked keys. In a default optimized build a final group can allocate one zeroed u32 per group. Prefix sums of counts give disjoint ranges covering the sequence. Each key occurrence advances the corresponding cursor by one, so two items never share a slot and order is stable within a key. The key buffer becomes the list of final positions. The compiler checks each destination before storing in the output format. For a sole grouping stage it rereads the immutable input. Otherwise the first span holds the materialized values. This path remains linear in elements plus groups and can fail before publication on allocation or bounds errors.

Intermediate groups and the guarded build use growable vectors. A directory of 16 bytes per key on x86-64 owns growable word buffers. Capacity starts at four and doubles when full, yielding at most 4 × groups + 2 × n live word slots plus an old buffer of at most n words during a resize. Allocator metadata and the C and LLVM stacks are separate. No references escape.

On a valid written pointer, failures return a zero length. Output and scratch storage is private and may contain intermediate values. The driver ignores them on failure. Native status 0 succeeds, 2 rejects shape, 18 rejects capacity, 20 reports allocation failure, 21 reports I/O failure and 64 indicates a missing grant. Internal arithmetic, invariant, postcondition or key failures after proof warrant investigation.

## Edits

`axc batch edit FILE STAGE FORMULA [-o NEW_PATH]` accepts only expression stages. Resolution, the original and revised proofs, interface equality and sample execution precede publication to a new file. The receipt includes both program and proof identities. A switch back to the original file restores the old program. Check behavior against independent examples before selecting a revision.
