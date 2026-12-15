# 013 · More edits reached the contract checker

**15 December 2026 · Compiler replay.** [Original scores](011-results.md) · [Frozen replay and compiler](https://github.com/Bauda/Axiom/tree/d3b5cd46dd549adf2a0f1e878e33a016af4973e7) · [108 individual writes](013-replay.csv) · [Tests](../tests/test_finite.py)

In study 011, a simple bit edit timed out on a single byte. Twenty rejected edits tested membership in a set. Test the compiler independently by submitting each recorded guided write against its original pinned definition. Ignore later choices in the conversation. Preserve every repeated attempt, including the wrong ones. Raw model responses remain private.

| Diagnostic | Observed |
| --- | ---: |
| Recorded writes in 48 guided conversations | 108 |
| Proved with the original / revised compiler | 38 / 54 |
| Previously proved writes rejected by the new compiler | 0 |
| New proofs with correct behavior across the finite domain | 16 |
| All proved writes meeting the behavioral oracle | 43 of 54 |
| First writes meeting the behavioral oracle | 28 of 48 |
| Newly accepted correct first writes | 3 |
| Recorded / replayed timeouts | 5 / 0 |

All 16 additional proofs came from the arm that repeated the requirement. Ten involved set membership, five involved a bit mask, and one used boolean XOR. These were three distinct tasks. Ten other set-literal writes now reached verification and failed the original postcondition. The same failed attempt can occur repeatedly. These numbers cannot predict later actions or the probability of completing a fresh session. The original task scores stand.

## Mechanism

Expand membership in a small set or list of like-typed literals to equality tests, as for tuples. Evaluate both sides of boolean XOR and compare for inequality. Keep all checks on the original operand. No mutable container or dynamic evaluation is added.

When the solver already has an unsigned vector, avoid going back through general integer arithmetic just to represent that value at another width. Zero-extend or extract the low bits exactly. Check a narrowing guard against the **full original word** separately. This preserves counterexamples to unsafe casts. Five writes that had timed out now projected and proved in 128–143 ms each on the replay host. Total projection time was 6.36 s. These are diagnostic timings. The replay used one logical CPU and briefly overlapped another process's full verification.

The new `axc verify FILE --enumerate` path checks an entire input product of up to 65,536 tuples. It first checks entry safety and non-vacuity, then executes every admitted input including postconditions. It uses no symbolic translation. It has a separate evidence key and does not authorize removal of native checks. Both methods agreed on all 46 tested mixed-width programs. Each accepted replay also required a complete finite proof and comparison with the external Python expression using the interpreter, 405,072 comparisons in all. This replay performed no native rebuilds, paid calls or new model requests.

## Reproduce

```sh
python -m unittest discover -s tests -p test_finite.py -v
python -m eval.replay_writes research/013-replay.csv
```

With a fresh [011](011-design.md) run and its own per-attempt table, pass a new CSV name with `--replay TRIAL --receipts ATTEMPTS.csv`. The reader checks exact task, arm and edit counts. Every replay is ineligible for agent scoring.
