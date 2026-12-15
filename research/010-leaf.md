# 010 · Single-leaf edits in a 10,000-definition store

**15 December 2026** · [Frozen fixture and code](https://github.com/Bauda/Axiom/tree/2cddae3722d7a789d90fad64341d869e1d0a2f8c) · Windows [manifest](010-windows/fixture.json) and [samples](010-windows/latency.csv) · Linux [manifest](010-linux/fixture.json) and [samples](010-linux/latency.csv)

How much of a large scalar workspace must a local agent pay for on every change? An immutable root contains a map to 256 possible hash buckets. Reading a grant needs its bucket and the referenced objects. A body-only edit updates the affected bucket, an event and the new root. The event also records all changes. The first read after a large import may therefore cost considerably more.

Both runs used the same six-core Zen+ host, pinned to logical CPU 4, with no concurrent model inference. Native Windows with CPython 3.13 and Ubuntu under WSL2 with CPython 3.12 used their own local temporary volumes. Both used the pinned Z3 4.15.4. The comparison tests reproducibility of the fixture. The different systems, filesystems and interpreters prevent attributing timing differences to a single cause.

## Observations

Each value is the median / nearest-rank p95 in milliseconds over 200 measured edits. Each edit selects a distinct binding after a separate first edit and 12 warmups. The [runner](../bench/incremental.py) measures in-process session requests. Opening reads the head and authorized definition. Checking includes opening, constructing a replacement, reparsing and checking the draft. Publication repeats verification and durably commits. Component percentiles need not add.

| Stage | Windows | Linux under WSL2 |
| --- | ---: | ---: |
| Open | 1.463 / 1.564 | 0.675 / 0.755 |
| Replace and check in open transaction | 0.219 / 0.271 | 0.199 / 0.250 |
| Open through type and effect check | 1.687 / 1.813 | 0.878 / 0.966 |
| Fresh verification | 6.520 / 7.648 | 5.887 / 6.087 |
| Publication with another proof | 15.821 / 17.734 | 17.026 / 18.577 |
| End to end | 24.120 / 26.265 | 23.829 / 25.367 |

No failed edits or timeouts. First check after the 10,000-definition import took 32.662 and 31.883 ms respectively. First end-to-end change took 111.674 and 113.507 ms. Initial bulk verification and publication cost 67.669 and 56.040 seconds. Structural history audit without reproof took 20.524 and 16.033 seconds. Reconstructing and comparing all current definitions cost a further 5.529 and 2.313 seconds. Both databases retained 215 events and 14,540,800 bytes. Initial and final snapshot hashes and every restored definition agreed.

These observations satisfy the 50 ms check and 1 s verification targets on this small, pure leaf workload. Each measured proof has two solver queries. There are no callers, concurrent writers, elaborate effects, native rebuilds, model requests or cross-process message costs in the timed path. The [high-fan-out follow-up](010-fanout.md) covers a shared dependency with an unchanged interface. Representative application edits remain to be tested. History audit remains expensive.

## Repeat

```sh
python -m bench.incremental ../fresh-leaf --core 4
python -m bench.incremental research/010-windows --report
python -m bench.incremental research/010-linux --report
```

See the [fixture details](../bench/README.md#incremental-scalar-fixture) and use a fresh destination.
