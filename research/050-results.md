# 050 · Native mathematical entry checks

**16 December 2026 · Compiler development results.** [Protocol and original failure](050-design.md) · [Rule](../spec/native.md#mathematical-checks) · [Implementation](../axiom/widen.py) · [Generator](../bench/logical.py)

A migrated library function needed to check `x + y <= 4294967295` before performing an unsigned 32-bit addition. The old native backend rejected the mathematical sum. Running that check in the same machine type could overflow exactly where the program must reject the input. Dev30 assigns sufficient width to the entire precondition. The original example needs 64 bits.

## What ran

[Windows x86-64](050-windows.csv) · [Linux x86-64 under WSL2](050-linux.csv)

| Observations | Per build | Three builds per host |
| --- | ---: | ---: |
| Accepted with the expected return | 88,762 | 266,286 |
| False precondition, status 3 | 78,214 | 234,642 |
| Invalid input, status 2 | 4 | 12 |
| Total | 166,980 | 500,940 |
| Disagreements | 0 | 0 |

Both platforms produced identical tables. Each row represents agreement on a full input and expected output sequence in guarded O0, guarded O3 and optimized O3. We also checked every row against the interpreter. The 64 generated definitions cross eight numerator expressions, four divisors and both floor division and remainder. They include products and cubes near signed limits. Twenty-four use a 128-bit representation and forty use 256 bits. The last definition models signed inputs by subtracting 128 in a mathematical expression. We check all 65,536 byte pairs at width 64 plus four invalid inputs. Tests include negative divisors, zero divisors behind guards, narrowing and an overly wide precondition that must fail explicitly.

For every generated definition the expected result may itself be too large for a machine slot. Compute it independently using Python integer arithmetic. Encode it exactly in two or three signed 64-bit arguments. The mathematical precondition compares the actual value against the reconstructed integer. For nonzero divisors we also change one of the lower 63 bits of one limb. The first call must succeed and the second must reject. This comparison avoids projecting away high bits. A zero divisor must reject without evaluating the division. These inputs are constructed tests on two operating systems on one machine. They give no throughput claim or proof of the backend.

## Migration regression

The first 046 validation stopped after 111 entries at the unsupported `epoch` adapter. We kept both original search captures and restarted external validation from the first graph. The revised backend passed all 294 entry programs from 98 snapshots. All 1,939,164 input tuples across these entries matched the separate expected functions in the interpreter and the isolated Linux executables. The results include the old library behavior, all distinct proposed replacements from both hosts and both clients. No example was modified to eliminate a guard. See the [migration outcomes](046-results.md) and [entry records](046-recheck.csv).

## Reproduce

Run the following on each platform using [the native prerequisites](../README.md#start). Choose a fresh local path. Each collected record carries the definition identity and a digest over exact inputs and expected answers. The report checks stored records against regenerated definitions and tables. Only collection executes new native code.

```sh
python -m unittest discover -s tests -p test_widen.py -v
python -m bench.logical collect ../local.csv
python -m bench.logical report research/050-windows.csv research/050-linux.csv
```

The supported native representation is finite. Magnitudes above 2²⁵⁵ − 1 under a conservative estimate remain unsupported. Machine expressions retain their original semantics. Logical integers remain confined to contracts.
