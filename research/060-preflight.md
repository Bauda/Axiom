# 060 · Decoder preflight

**16 December 2026** · [Decision rule](060-design.md) · [Reader variants](../bench/streams/decimal.py) · [Boundary checks](../bench/streams/decimal_check.py) · [Digests](060-check.json)

The test stream changes the order of three fields so a Boolean, a byte or a word can be the last field. A fourth layout adds trailing UTF-8. Each accepted frame flips a state bit and reveals its former value. Each test is followed by a valid frame so a mistaken state change will be visible. A separate grammar and range checker supplies expected results. The interpreter and executables must agree on every response and the final state.

Each of Current, Inline and Single passed 45,884 frame checks in both guarded and proved builds. There were 20,791 expected rejections per combination. The corpus includes the empty string, all possible single bytes, a digit followed by each possible byte, invalid terminators, overlong fields and conflicting errors. Those cases distinguish a malformed number from a valid number outside the field's range.

The existing stream suite then passed on all five arms, including both Rust controls. All 44 input and response fingerprints and boundary checks matched [036 B](036-b-stream/builds.json). All eight Current executables matched the hashes of the measured dev31 binaries. These are preflight results. Timing will use independent, fresh builds.

## Code emitted by LLVM

The table gives Linux symbol bytes for the owned frame function and, if present, its separate decimal reader. The transition and UTF-8 routines are excluded. Results are specific to this toolchain.

| Program | Current | Inline | Single |
| --- | ---: | ---: | ---: |
| Alerts | 742 + 189 | 1,766 | 1,103 + 189 |
| Key-value | 671 + 189 | 1,264 | 893 + 189 |
| Totals | 545 | 545 | 505 + 136 |
| UTF-8 | 518 | 518 | 485 + 136 |

## A build path changes the Rust binary

Across two differently named checkouts the Rust sources and flags were the same, but the matched executable hashes differed. The [path experiment](../bench/streams/decimal_paths.py) compiled the same matched alerts kernel in three temporary directories. With two different 21-byte directory names the executable instruction sections were identical. The read-only data sections differed and became byte-identical after replacing the directory bytes in memory. A 54-byte directory changed the linked text size from 310,528 to 310,560 bytes. Even the instruction section digest changed, although its length remained 242,394 bytes. See the [section digests](060-paths.json).

This test demonstrates a source of variation. It cannot certify the equivalence of arbitrary binaries. Keep absolute source path lengths fixed for timing checkouts, record the actual binary hashes, check the pinned sources and rerun all behavioral tests. Publish no absolute paths. No compiler flag was changed.

## Commands

Use the Linux toolchain from [the release comparison](036-design.md), in the study checkout. Supply a new directory outside the source tree. The check-only mode builds all five variants, checks every input and writes a manifest. Run the measurement separately on an idle host.

```sh
python -m bench.streams.decimal_check
python -m bench.streams.decimal_paths
python -m bench.streams.decimal_run "$PREFLIGHT" --check-only --core 4
python -m bench.streams.decimal_run "$TIMING" --core 4
python -m bench.streams.decimal_report "$TIMING"
```

The planned comparison uses 7,040 observations. Each run validates the original randomized order and all outputs. The shared ratio calculation still reproduced all seven tables and both release audits from 036.
