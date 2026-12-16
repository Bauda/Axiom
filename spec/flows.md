# Bounded row machines · format 1

A flow consumes ordered records. Each accepted record selects at most one row in each fixed table, runs one rule and produces a record. The process owns the tables. A rule can read an old row and propose replacement fields, but cannot obtain a reference, transfer ownership or retain an input buffer. There is one writer, no concurrent read and no arbitrary foreign call.

Use `axc docs get language.flow` offline. See [running totals](../examples/flows/totals.axf) and [text inspection](../examples/flows/utf8.axf) for complete programs.

## Document

UTF-8 TOML, up to 131,072 bytes including the canonical form limit. The file reader permits an initial UTF-8 BOM. Require distinct keys and reject unrecognized fields. Array order matters. Spaces and comments outside strings do not. Use [scalar](scalars.md) identifiers excluding Python keywords, the prefixes `out_` and `new_`, and the three implicit text names. Each list of fields is a whitespace-separated string of `name:type` pairs. Allowed field types are `bool`, `u8` and `u32`.

| Top-level key | Type and rule |
| --- | --- |
| `flow`, `name`, `schema` | Integer 1, an identifier, and the positive u32 on the wire |
| `effects` | Exactly `["read.stdin","write.stdout"]` or both plus `"read.journal"` and `"append.journal"`, any order. Declarations are ceilings. The standalone driver can grant only stdin and stdout. |
| `input`, `output` | 1–16 and 1–8 ordered fields respectively |
| `text` | Optional integer from 0 to 4096. Positive enables one final text field with that byte limit. Default 0 |
| `requires` | Optional boolean formula over the input and text metadata. Default True |
| `sample` | Optional TOML array of typed input values and the optional string, without schema. Default zero, false and empty. Must admit this concrete frame. |
| `table` | 0–8 ordered tables. Each needs a unique `name`, 1–65,536 `rows`, a u32 `key` formula over the event and 1–16 `fields`. Its optional boolean `invariant` sees just this row's fields. Default True. |
| `let` | Optional array of up to 32 strings of the form `local:type = formula`. Each sees the event, old rows and earlier locals. |
| `ensures` | Optional boolean formula over the event, old rows, locals, proposed rows prefixed with `new_` and emitted fields prefixed with `out_`. Default True |
| `rule` | 1–32 ordered rules, each with a unique `name`, a boolean `when` formula, optional `set.FIELD` formulas and an `emit` array of formulas matching output types in order. The last guard must be literal True. |

A formula is a string in [checked infix](edits.md) or a string beginning with `@` followed by a checked prefix expression. No holes. Checked overflow, left-to-right evaluation, short-circuiting and division use scalar core semantics. Bound the total number of expression nodes by 8,192 in addition to the per-expression limits. Table fields and locals share a scope with inputs. No shadowing. A table cannot select a row based on another row, and cannot overlap another table. Total row width is at most 32 fields. State uses at most 1,048,576 four-byte words.

## Frame protocol

A line contains the schema and all numeric fields as unsigned decimal, followed by the raw text field if enabled. A single TAB separates adjacent fields. Use 0 and 1 for booleans. Decimal fields have 1–10 ASCII digits, no sign and no leading zero except 0 itself. Terminate each record with LF. There is no CR translation. The whole line excluding LF must fit in 4096 bytes. No delimiter escaping. An empty stream has zero frames.

The optional tail is [strict UTF-8](https://www.rfc-editor.org/rfc/rfc3629) without NUL, TAB, CR or LF. Metadata consists of three u32 values. `nbytes` counts bytes. `nchars` counts Unicode scalar values with no normalization. `hash32` starts at 2166136261 and for each byte computes the [FNV-1a](https://www.rfc-editor.org/rfc/rfc9923) recurrence `((h xor byte) * 16777619) mod 2^32`. The library specifies this wrap explicitly. Collisions are possible. Never use this hash to establish identity or authority.

Successful answers are ordered output values in the same decimal representation, separated by TAB and followed by LF, without a schema field. For rejection write one of the following markers followed by LF. Each external rejection leaves state unchanged.

| Reply | Meaning |
| --- | --- |
| `!frame` | Missing LF, line too long, malformed numeric field or wrong separator |
| `!schema` | First complete numeric field names another wire version |
| `!type` | Valid decimal field outside the declared range |
| `!text` | Invalid, forbidden or oversized tail |
| `!requires` | Event predicate false |
| `!bounds` | A computed key lies outside its table |

Discard an overlong line through LF even across chunks. An unterminated suffix gives one frame error. Check framing length before fields, fields in order, and syntax before numeric range within a field. In native code, `!invariant`, `!ensures` and `!internal` indicate failed internal guards. Stop with exit 5. Treat these as implementation failures. Never continue from a process whose output failed. Input or output failure exits with 4 under ordinary error returns. OS termination such as a closed pipe may end the process independently.

## Transition and evidence

1. Validate the entire record. Check `requires`, then all table keys and bounds in declaration order. Load one old row from each table and check all invariants.
2. Compute locals eagerly. Visit guards in order. The first true guard selects the rule. All right-hand sides read the same old values. Evaluate assignments in table and field order. An omitted assignment keeps the old value.
3. Check all proposed row invariants. Evaluate each emission against the old scope plus `new_FIELD` values. Check `ensures` against those values and the emitted `out_FIELD` values. Publish the exact listed writes only after the last guard. Return one reply. A stream write occurs after the in-memory commit. A successful commit cannot establish delivery.
4. The verifier checks safety of the entry expression, keys under prior checks, and update expressions along actual paths. It checks row invariants are defined, hold on zero and are preserved from any allowed old row. It checks the transition guarantee on every rule. Untouched rows frame through by construction. The final True rule ensures coverage. Reject rules with unsatisfiable abstract paths. An out-of-range key can be marked `guarded` because rejection precedes all access. Every other required proof must succeed.

For an existential rule check involving integer-to-word conversions, try a restricted query with values 0–3 for at most 16 such operands. Each preliminary query gets at most 75 ms and one quarter of the remaining budget. A model must satisfy the exact original formula, including the complete domain and path. If it does not, or the preliminary search finds nothing, use the full solver within the remaining original budget. Regional guard screening uses the same feasibility test.

The current rule's witness can suggest a false postcondition. Check that the full formula fails on that assignment and that the ordinary interpreter reports the same failure on the same path. A passing example never discharges a universal obligation. All successful safety proofs still use unrestricted reasoning. The report's `witness_search` object gives preliminary `probes`, `confirmed` models, `fallbacks` and postconditions `refuted` through reuse. The last count can include a witness from an unrestricted query. See the [adoption test](../research/041-results.md).
5. The proof checks a concrete sample at zero to exclude an impossible entry. It overapproximates prior rows by their individual invariants. It models text with the length bound, a count of one to four bytes per scalar and the empty-string hash. Any nonempty string hash is allowed. A symbolic counterexample is replayed with these abstract inputs. Its row or text metadata might be unreachable through real events. A failure to replay is an inconsistency. Missing solver, timeout and missing valid sample cannot authorize publication.

## Commands and identity

`axc flow check FILE` reports typing, content ID, interface, maximum effects, table storage and rule write sets. `verify` reports evidence. `fmt` produces canonical TOML with prefix formulas. `sample` verifies and runs a single frame. `run FILE --stdio` uses the independent interpreter on real input. `inspect FILE ir|optimized|assembly` and `build FILE -o APP` verify from source and lower to x86-64 LLVM. The executable requires an explicit `--stdio` grant and starts with all-zero tables. It opens no application path. No code generated from an input field can execute outside its declared formula.

`axc flow edit FILE RULE SLOT FORMULA [-o NEW_PATH]` accepts a nonfinal `when`, an existing `set.FIELD` or an `emit.FIELD`. It verifies both revisions, reparses the canonical replacement, checks interface equality and returns a receipt. A save atomically creates a new file without overwriting existing names. The unmodified source is the rollback point. A full document edited by an owner can alter the interface. An ordinary slot change cannot do so.

The interface identity covers the wire schema and field names, effects, tables, key and invariant expressions, local equations by position, contracts and each rule's writable field positions. The complete identity also includes the ordered guards, replacements and emissions. Program name, rule labels, local binding names, comments and sample values are excluded. The proof key binds the concrete sample and compiler and solver policy. Content IDs use the domain-separated encoding in [scalar semantics](scalars.md).

The reference implementation checks every assertion dynamically. With optimization, a fresh proof can discharge assertions on the proposed rows and emitted results. Before removing those checks the compiler matches all table preservation and postcondition obligations by exact rule and table path. For a proved `add`, `sub` or `mul` overflow obligation on the very same path and operation, ordinary machine arithmetic gives the proved result. No no-wrap, alias or in-bounds annotation is attached. The emitter retains external framing, field range, metadata, input predicate, key bounds and old row type checks. When borrowing storage it always checks the old row invariant too. It retains division, conversion and shift guards in all executed terms. These checks dominate any store that depends on them.

Pass `--guarded` after the output path or inspection mode to retain the assertions and arithmetic guards for auditing. Both builds require a fresh proof of the complete source. Optimization level zero always retains all checks. Object metadata reports the selected policy, the count of discharged assertions and the exact arithmetic sites. A compiler defect could still violate the proved source semantics. Compare the guarded executable, the interpreter and independent behavior before attributing a discrepancy.

The native decoder reads the leading byte of each UTF-8 scalar before computing the required width. A multibyte scalar requires the full remaining width before any suffix load. E0, ED, F0 and F4 narrow the allowed second byte. Forbidden ASCII bytes and invalid suffixes reject the record before the step. The hash advances for each byte in wire order and the character count once per complete scalar.

The standalone `owned32-v1` object has an internal, zero-initialized store. Neither its frame nor its step entry accepts a state pointer. A single trusted caller executes operations serially. Only completed transitions or reset can write the store. A reset supplies only zero, and the diagnostic snapshot writes a copy to a disjoint caller buffer without returning an address. These two operations are available to the test harness and are absent from the guest language. For optimized builds, removing the old-row invariant check requires a fresh proof at every initial table and every transition preservation site. The initial state establishes the invariant, a rejected input leaves state unchanged and an accepted transition preserves it. A standalone executable runs exactly one instance. This argument would not apply to a concurrent caller, shared mutable storage or an imported snapshot.

The separate `row32-v1` object permits the trusted test caller to supply its own store. It always validates old rows before processing them, even with optimization. The small trusted [C driver](../axiom/flow_driver.c) supplies input chunks and numeric formatting. The private ABI uses nonoverlapping arrays of aligned u32 for state, scalar inputs and outputs, and byte-aligned bounded input slices. Rows are contiguous in table, row and field order. Booleans take a full word in storage. The step borrows the event until it returns, takes exclusive access to state and output, exposes no pointers, allocates no heap storage and makes no external calls. Up to 4 MiB of fixed state, two 64 KiB buffers and a 4096-byte fragment are distinct from stack spills, runtime overhead and measured process RSS. Trusted obligations include correct linking, the pointer and alignment contract, the decoder, the solver and LLVM. Differential tests do not prove compiler correctness.

For an example-driven repair of one decision, see [policy search](policy.md). Use `--relative` when comparing quantities and `--local` for nearby substitutions. The search has a separate advisory status. Applying a change always uses the ordinary full verifier.

## Persistence

The standalone driver remains volatile. A separate [journal owner](journal.md) can provide recovery across invocations for flows that declare both journal effects. It owns the file and mediates each request and reply.

## Preserve a protocol

A single `requires`, table `invariant` or `ensures` accepts either a formula or a list of 1–16 formulas. A list is an ordered, short-circuit conjunction. Later formulas can rely on earlier conjuncts. The same combined expression limits apply. Canonical serialization emits one formula.

`axc flow compare BEFORE AFTER [--default NAME=VALUE ...] [--except FORMULA]` compares two complete programs, even across schema numbers. Each legacy input and output keeps its name and type. Field order can change. Assign each added input one explicit decimal or boolean literal. Omit new outputs from the old observation by projecting the new reply back into old field order. The translator replaces the leading schema, remaps inputs, inserts defaults and copies any text payload byte for byte. It rejects extensions that could overflow the frame bound based on maximum field widths. This conservative check can exclude an application with tighter input constraints.

Keep the same text bound, effects and ordered tables including row counts and named field layouts. Each side must first pass its own inductive verification. The relation starts from the same rows satisfying both sets of invariants. It checks all legacy events at the chosen defaults. Entry tests must agree. For permitted events, both sides must agree whether all keys are in bounds. Whenever both accept, the selected row indices, all updated values and legacy output fields must be equal. An unchanged field contributes its old value. This detects a write that only affects a later request. A difference in rule label alone is immaterial.

The zero rows meet both invariants. Rejection leaves the state intact and successful updates preserve the relation, so induction gives the same observations over any sequence of translated legacy events. This statement concerns decoded events. A reader must still translate old wire records. Feeding the raw old schema to the new decoder will generally fail. There is no such guarantee once the new options have been used.

An exception can mention only explicit legacy inputs. Check the exception expression for safety on the whole input domain, then require at least one admitted legacy event inside and outside it. With text the check uses concrete sample metadata to certify existence or returns unknown if it cannot establish a real example. A scoped proof covers sequences consisting entirely of preserved events. It says nothing about a sequence after an exempt event. Use a full proof for [journal migration](journal.md#change-the-program).

Counterexamples are checked against the reference transition on the reported abstract rows. A reported row or text hash need not have a reachable history. Unknown or inconsistent results never authorize migration. See [the comparison tests](../tests/test_flow_relation.py) for silent writes, key differences, vacuity and invalid exceptions.
