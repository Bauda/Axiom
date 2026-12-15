# Binary transformations

Each example reads one batch through EOF. Fields occupy complete bytes in the selected order. A truncated final element or a record beyond the declared limit fails the process. Use a fresh output name for each build.

```sh
axc batch sample examples/batches/readings.axb
axc batch build examples/batches/readings.axb -o convert.exe
python -c "import struct, subprocess; raw=struct.pack('>HHH',12,666,65535); print(struct.unpack('<HH',subprocess.check_output(['./convert.exe','--stdio'], input=raw)))"
```

The example keeps 12 and 666, rejects the sentinel and emits `(1, 67)` after rounding. Inspect a change that rounds down with `axc batch edit examples/batches/readings.axb round_units "x // 10"`. The receipt gives the new sample bytes. Add `-o floor.axb` to save a verified copy.

| File | Input → output | Operation |
| --- | --- | --- |
| [readings](readings.axb) | u16be → u16le | Filter invalid sensor values and convert tenths to rounded units |
| [highs](highs.axb) | u16le → u16be | Emit up to five most recent distinct running highs, largest first |
| [routes](routes.axb) | u32le → u32le | Group by the low 12 bits. Keep arrival order within each route |
| [order](order.axb) | u32le → u32le | Sort all values, retaining duplicates |
| [peak](peak.axb) | u32le → u32le | Emit one maximum, zero for an empty batch |
| [transcode](transcode.axb) | u32be → u32le | Change byte order without reordering items |

Use `axc docs get language.batch` for the installed guide and [the specification](../../spec/batches.md) for proof scope, resources and failure semantics.
