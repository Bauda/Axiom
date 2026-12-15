# 010B · One shared rule and 9,999 callers

**15 December 2026** · [Design](010-fanout-design.md) · [Frozen fixture and code](https://github.com/Bauda/Axiom/tree/62797e115aa65d13cd1638425c0ef1274b66f044) · Windows [manifest](010b-windows/fixture.json) and [samples](010b-windows/latency.csv) · Linux [manifest](010b-linux/fixture.json) and [samples](010b-linux/latency.csv)

Every edit changed all 10,000 linked identities, checked one new body with two solver calls and reused 9,999 caller proofs. Zero timeouts and zero failures in either run. All 213 revision hashes matched across platforms. The independent reopens each passed 39,996 output checks.

## Measured times

One six-core Zen+ host, logical CPU 4, local temporary volumes. CPython 3.13 on Windows and CPython 3.12 on Ubuntu under WSL2. Z3 4.15.4, no concurrent inference. Responses include in-process JSON decoding and encoding. The 200 timed edits exclude the first edit and 12 warmups. Time in milliseconds, with median, nearest-rank p95 and maximum. Component quantiles need not add.

| Stage | Windows | Linux under WSL2 |
| --- | ---: | ---: |
| Local type, scope and purity check | 0.169 / 0.242 / 0.288 | 0.162 / 0.205 / 0.285 |
| Project, relink and hash snapshot | 121.57 / 155.78 / 194.45 | 106.80 / 113.66 / 121.48 |
| Check all proof keys and verify | 75.44 / 98.40 / 116.13 | 62.71 / 66.41 / 76.58 |
| Total in-memory request | 197.29 / 248.80 / 298.08 | 170.43 / 178.80 / 196.56 |

First edits took 193.05 and 174.15 ms. The local check and verification met the 50 ms and one second p95 targets on this graph. Relinking dominates the median. The editor still serializes and hashes the entire document. A warm edit pays for each affected root. This is a pure module with a fixed call graph and unchanged interfaces. Contract edits, changes to authority and native object rebuilding are outside this result.

## Whole-document control

On every tenth timed edit, resolve the full in-memory document with the same warm proof reuse. Alternate order using the frozen random schedule. Graph and proof keys agreed on all paired checks. The median full-to-editor time ratio over 20 pairs was 7.54 on Windows and 8.09 under WSL2. The control does not charge file I/O or draft preparation. Both sides use one solver check per edit.

| Paired observations, ms | Windows median / p95 | Linux median / p95 |
| --- | ---: | ---: |
| Whole-document type check and link | 1,416.86 / 1,598.73 | 1,308.71 / 1,420.26 |
| Whole-document warm proof phase | 75.53 / 99.05 | 63.24 / 68.73 |
| Whole-document total | 1,493.03 / 1,714.52 | 1,373.15 / 1,483.29 |
| Editor total on those pairs | 196.70 / 229.88 | 169.68 / 174.36 |

Initial editor verification took 70.94 and 60.21 seconds. The independent control engines took 70.91 and 59.56 seconds to start. A separately timed save re-resolved and verified all definitions from source with no prior proof set. That step took **68.06 and 60.59 seconds** for the same 1,556,679-byte document. Ordinary host activity was uncontrolled. A separate offline replay overlapped part of the Linux export, after all timed edits. The slow full proof remains a substantial publication cost. Preserve a clean verification path in any attempt to optimize it.

Use the [live editor](../spec/modules.md#live-module-revisions) with several edits per opening. The [leaf study](010-leaf.md) instead measured a durable scalar transaction for every edit. These are different workflows.

## Recompute

```sh
python -m bench.fanout research/010b-windows --report
python -m bench.fanout research/010b-linux --report
```

For a new run use the [frozen protocol](010-fanout-design.md) and a fresh destination.
