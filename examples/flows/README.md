# Stateful applications

Use synthetic data. Each executable owns its state for one run. Install the [compiler and native dependencies](../../README.md), then run these commands from the repository root. Use a fresh path for each build.

```sh
axc flow sample examples/flows/totals.axf
axc flow build examples/flows/totals.axf -o totals.exe
axc flow build examples/flows/kv.axf -o kv.exe
axc flow build examples/flows/alerts.axf -o alerts.exe
python -m bench.verify_apps --random 100
```

Launch a program with `--stdio`. Input is binary UTF-8. Each line in the examples below is TAB-separated with LF at the end. Use `python -c "import subprocess; print(subprocess.check_output(['./kv.exe','--stdio'],input=b'1\t1\t7\t1\t12\t0\t5\t8\n1\t0\t7\t0\t0\t6\t0\n').decode())"` for a put and get without shell newline conversion. The replies are `0 1 0` and `0 1 12` with tabs between fields. See the [common framing rules](../../spec/flows.md) for all error markers.

## [Running totals](totals.axf)

```text
1	bucket	amount	label
```

A bucket is 0 through 4095. The label must be nonempty and fit in 96 bytes. A successful record increments the count and total, stores the largest amount and replaces the last label hash. A sum or count that would exceed u32 leaves every field unchanged. Output fields are outcome (0 accepted, 1 overflow), total, count, maximum and the number of Unicode scalar values in the input label. The [text inspection program](utf8.axf) exposes lengths and hash for one tag plus an optional empty label.

## [Bounded key-value map](kv.axf)

```text
1	op	key	seq	value	expect	now	until
```

Each key from 0 through 4095 owns an independent revision and monotonic clock. The caller supplies unsigned logical time. Expiry is exclusive. A zero expiry means indefinite storage. The reply contains a code, current revision and a value only on a successful get. An absent value and stored zero have different outcome codes.

| op | Request |
| ---: | --- |
| 0 | Get. Set seq, value, expect and until to zero. |
| 1 | Put value, replacing any previous value. Set expect to zero. |
| 2 | Delete a present key. Set value, expect and until to zero. |
| 3 | Replace a present value only at revision expect. |

A mutation supplies a positive sequence greater than the last successful sequence for that key. Repeating the latest successful request with identical operation, sequence, value, expected revision and expiry returns success without advancing the revision. The clock may advance on retries and failed commands. A retry never restores expired data. Older IDs and different payloads at the same successful sequence fail. A failed operation does not consume its sequence. The invariant `revision <= last_seq` and the fresh sequence requirement imply the next revision fits in u32.

Codes in priority order are 6 for time reversal, 0 or 1 for a successful or missing read, 0 for an exact retry, 3 for a stale or conflicting ID, 5 for invalid expiry, 1 for a missing conditional update or deletion, 2 for a compare failure and 0 for an applied write. A syntax or input predicate rejection happens earlier.

## [Alert outbox](alerts.axf)

```text
1	op	account	topic	province	selection	generation	attempt	now	until
```

The example supports 256 synthetic accounts, 128 topic IDs and 32 province positions numbered from zero. The caller supplies a positive generation and nondecreasing logical time per account. A bit in the selection marks a subscribed province. One outbox row belongs to an account and topic. Replacing the subscription invalidates all older tickets logically, with no scan of the table.

| op | Request |
| ---: | --- |
| 0 | Subscribe with nonzero selection and a newer generation. Repeating the same subscription succeeds. |
| 1 | Cancel with zero selection and a newer generation. Repeating the same cancellation succeeds. |
| 2 | Queue a matching alert through the exclusive expiry `until`. Two matching provinces for one topic share the ticket. |
| 3 | Claim an available ticket until a time strictly between now and expiry. Increment the attempt number. An elapsed lease may be claimed again. |
| 4 | Acknowledge the exact live generation and attempt before the lease ends. |
| 5 | Schedule another attempt by giving the current lease's attempt number and a new availability time strictly between now and expiry. |
| 6 | Inspect a ticket under the current subscription. |

Always send the complete field list, using zero for unused fields except generation. Replies contain a code, the current generation, stage and number of attempts. Stage 0 is absent, 1 pending, 2 leased, 3 acknowledged and 4 expired. A repeated enqueue returns code 2 even after acknowledgement or expiry within the same generation. Reuse a topic only under a newer generation. Code 0 means success, 1 inactive or conflicting subscription, 3 unavailable, 4 invalid time window, 5 stale lease or too early, 6 attempt limit and 7 time reversal.

Queueing is deduplicated. A crashed claimant can lead to a second external delivery. This example performs no network calls. Code outside the machine must handle external idempotence. Failures after an external side effect are outside the in-memory transaction.

## Scripted change and independent checks

```sh
axc flow edit examples/flows/alerts.axf exhausted when "op != 4 and tries >= 3" -o fewer.axf
axc flow verify fewer.axf
axc flow compare examples/flows/alerts.axf fewer.axf --except "op in (3,5)"
python -m unittest discover -s tests -p test_applications.py -v
```

This changes the retry limit from six to three without changing the existing write set, schema or safety guarantees. The [test](../../tests/test_applications.py) checks the first different response. All three applications also have a deliberate incorrect modification that still satisfies the declared safety and partial functional guarantees. The [independent oracles](../../bench/applications.py) reject these modifications. Preserve those external checks when editing a rule.

## Restart with the same state

Use a new private path for each flow. The owner can initialize and audit a journal with the interpreter. Add the native option to process records through a freshly built worker. End the input stream before auditing.

```sh
axc flow journal examples/flows/kv.axf init state.axl
axc flow run examples/flows/kv.axf --stdio --journal state.axl --native
axc flow journal examples/flows/kv.axf audit state.axl
```

The same commands apply to the outbox using a different file. For a changed program keep the matching old source and use a separate history. Keep logs private. See [crash recovery](../../spec/journal.md) for the limits of retries after a lost reply.

## Upgrade a record format

Generate three second revisions with [these recipes](../../bench/evolution.py). Totals gains a pause flag. The map can report expiry without the stored value. The outbox can check whether an enqueue would succeed, advancing the logical clock without allocating a ticket.

```sh
python -m bench.evolution --random 512
python -m bench.evolution --write kv -o next.axf
axc flow compare examples/flows/kv.axf next.axf --default metadata_only=false
axc flow migrate examples/flows/kv.axf next.axf state.axl -o next.axl --default metadata_only=false
axc flow journal next.axf audit next.axl
```

The example assumes the stopped journal from the preceding section. In actual use pass `--expect TIP` with a separately retained source tip to the migration and check the new tip independently. The [compatibility proof](../../spec/flows.md#preserve-a-protocol) covers old events translated to the new schema with the flag set to false. Setting it to true produces a counterexample. New clients send schema 2 with an additional 0 or 1 at the end of the numeric fields. The map appends expiry to each reply. A metadata-only read of a live key reports the revision, a zero value and its expiry.

## Repair an expiry rule

Allow a write whose expiration equals the current instant. Keep rejecting earlier nonzero deadlines. Save the menu to a fresh file.

```sh
axc flow locate examples/flows/kv.axf examples/flows/expiry.json
axc flow suggest examples/flows/kv.axf examples/flows/expiry.json -o options.json
axc flow pick examples/flows/kv.axf examples/flows/expiry.json options.json 1 -o revised.axf
axc flow compare examples/flows/kv.axf revised.axf --except "now == until and until != 0"
```

Check the actual list before selecting. For this build choice 1 excludes equal times from the invalid-expiry rule. A zero deadline remains indefinite. A successful write for an already expiring key remains unreadable at the same instant because the read policy uses exclusive expiry. The last command checks the effect on events outside the exception. It does not imply preservation once an exempt write changes a row. See [the search boundaries](../../spec/policy.md).

## Distinguish a gap from a cutoff

Two sensors report unsigned bytes. Either value of 255 always raises a signal. Also raise the signal for a gap of at least three while the lock is active. The first example alone could mean a threshold on the left sensor. A comparison between both readings works in either order.

```sh
axc flow suggest examples/flows/gap.axf examples/flows/gap.json --relative -o gaps.json
axc flow pick examples/flows/gap.axf examples/flows/gap.json gaps.json 1 -o changed.axf
axc flow compare examples/flows/gap.axf changed.axf --except "locked and abs(left - right) >= 3"
```

Check that the first condition keeps both 255 tests and adds `locked and max(left, right) - min(left, right) >= 3`. The comparison establishes preservation outside the stated exception. Within the exception test both orders of 1 and 4, a gap of two and an inactive lock.
