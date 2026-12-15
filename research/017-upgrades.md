# 017 · A schema upgrade can change a future reply without changing the current one

**15 December 2026 · Compiler development** · [Revision f8c317e](https://github.com/Bauda/Axiom/commit/f8c317e9c72fa8d95a2445d47fa4b2b2a72adbf7) · [Semantics](../spec/flows.md#preserve-a-protocol) · [Reproducer](../bench/evolution.py)

The [previous tests](016-histories.md) exposed business rules that passed safety checks and then failed in actual histories. A change to a protocol needs a further guarantee. Every old action, including a failed business operation or an out-of-range key, should preserve the caller's observations when translated into the new protocol. A test of immediate outputs alone can miss a silent write. One [regression](../tests/test_flow_relation.py) returns the requested amount while erasing the corresponding stored value. The comparison rejects this revision with a replayed difference in the rows.

## What changed

The owner describes a projection by preserving names and supplying literal defaults. Axiom checks both versions separately. It then asks if any parser-admissible event metadata and prior row values satisfying both sets of invariants could change acceptance, selected rows, stored data or a legacy output. If none can, preservation follows for every sequence of these events starting from zero. The schema version, order of fields, new inputs and new outputs can differ. The solver sees an overapproximation of text properties and row histories. A failing proof can be conservative.

For migrations the owner holds the source lock, verifies the old log, translates and checks every reply, replays the staged copy independently and compares final tables before installing a fresh name. The old journal remains unchanged. This design does not require the owner to describe a corresponding state transformation for each old command. Table layout changes still require a different mechanism.

## Experiment

On Windows x86-64 with Python 3.13 and Ubuntu 24.04 under WSL2 with Python 3.12, run from the revision above with the verifier and native dependencies installed.

```sh
python -m unittest discover -s tests -p test_flow_relation.py -v
python -m bench.evolution --random 512
```

Each application gets the [fixed edge cases](../bench/applications.py) and 512 random events with seed 52631. Include malformed, wrong-version and unterminated records. Compare the old interpreter to the independent oracle. Translate accepted records, compare projected results, compare all final rows and then run the native version 2 executable on the translated stream. In a separate fresh process run new-feature tests with hand-checked replies. Exercise actual journal migration for the map and outbox.

| Application | Default applied to old events | Total records | Admitted | Native new-feature examples | Native differences |
| --- | --- | ---: | ---: | ---: | ---: |
| Totals | paused=false | 527 | 359 | 2 | 0 |
| Map | metadata_only=false | 536 | 531 | 3 | 0 |
| Outbox | dry_run=false | 549 | 545 | 3 | 0 |

All three preservation checks passed. Inverting each default produced a replayed counterexample. Both systems returned the same report. Each checked 1,435 translated events and 8 additional feature events, with 1,076 records in the two upgraded logs. Totals has no journal grant. The 177 rejected wire or admission attempts are outside the stored histories.

These counts describe deterministic checks on the same fixtures, with no sampling interval or estimate of real deployment reliability. The proof covers defaulted histories. It does not cover subsequent behavior once a new option is used, log rollback without an independently retained tip, or trust in the decoder and native compiler. No model wrote these revisions. The next question is whether a small model benefits from seeing alternative edits and their observable consequences.
