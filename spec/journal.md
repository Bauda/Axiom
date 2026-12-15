# Owner-held flow journal · format 1

A verified [flow](flows.md) may declare both `read.journal` and `append.journal` alongside the two stream effects. These effects grant no authority by themselves. A trusted owner supplies a single local file in a trusted directory and the two stream handles. The program cannot name a file. Without a journal option state lasts for one process.

## Commands

| Owner action | Command |
| --- | --- |
| Create a fresh file | `axc flow journal FILE init LOG` |
| Verify, lock, replay and serve | `axc flow run FILE --stdio --journal LOG [--native] [--expect TIP]` |
| Recompute all replies and the tip | `axc flow journal FILE audit LOG [--expect TIP]` |
| Copy a checked prefix to a fresh file | `axc flow journal FILE recover LOG -o NEW_LOG [--expect TIP]` |

Use a local filesystem with locking, hard links and working sync semantics. The owner must control directory entries and exclude noncooperating writers. Refuse symbolic links and ordinary files with extra hard links. Keep logs outside any public worktree. Content includes exact accepted frames and replies. The default `.axl` extension is ignored. Never redirect stdout into a journal.

Initialization pins the complete semantic identity. Open an existing file without creating or truncating it. A writer requests a nonblocking exclusive lock. Readers use a nonblocking read lock. The operating system releases it when the descriptor closes. The [Windows lock](https://docs.python.org/3/library/msvcrt.html#msvcrt.locking) covers the first byte. On [Linux](https://docs.python.org/3/library/fcntl.html#fcntl.flock) the advisory lock covers the file. Recompute the hash chain and replay each committed record from zero, checking every response. Replays produce no client replies. When supplied, `--expect` must match the exact tip of the complete prefix before execution proceeds.

With `--native` the owner compiles a fresh verified binary in a private temporary directory and runs it over pipes. The worker does not inherit the log descriptor. The default owner uses the independent interpreter. Only the owner sees persistent state. One record at a time, the owner sends a frame to the machine, obtains the response, appends the complete journal entry and calls [fsync](https://docs.python.org/3/library/os.html#os.fsync) before acknowledging. Rejections beginning with `!` precede all state writes and stay outside the journal. Ordinary business replies are durable even on a failed application command, which can still advance a logical clock.

Stop on any storage failure, failed write or internal error. Replies go to stdout. Stream-level diagnostic JSON goes to stderr. Recover from the log on restart. A complete record may survive a lost reply or a failed sync, so retries must be idempotent at the application level. A successful sync relies on the filesystem and hardware. No claim is made for durable directory creation across power loss or exactly-once external delivery.

## Bytes and validation

All lengths count bytes. Define `H(tag, ...)` as SHA-256 over ASCII `axiom/flow-journal/1/`, the ASCII tag, one zero byte and the listed byte strings in order.

1. The 40-byte file header is ASCII `AXFLOW`, bytes 0 and 1, then the 32-byte flow identity. The initial tip is `H("start", header)`.
2. Each record starts with ASCII `EV01`, the 1-based u32 index, u16 request length and u16 reply length in little-endian order. Append the first 16 bytes of `H("lengths", previous_tip, these_12_bytes)` to form the 28-byte header.
3. Next come the input without LF and the reply including LF. Their bounds are 1–4096 and 2–88 bytes. The last 32 bytes are the new tip `H("record", previous_tip, record_header, input, reply)`.
4. The owner admits at most 65,536 records and 64 MiB total, whichever comes first. Replay time grows linearly with the recorded work. There is no automatic rollover or eviction.

A torn final record blocks normal opening. Recovery accepts a structurally plausible incomplete suffix and replays the entire complete prefix twice, including a recheck of the staged copy. It never writes to the original. A malformed complete record, an incompatible header, a response disagreement or an invalid known checksum blocks recovery. Preserve the original and restore a trusted copy on corruption.

The chain detects accidental changes. An attacker with write access could recompute it or remove a complete suffix. Keep an independently trusted latest tip to check identity and rollback. Changes to program semantics require a new journal. A host-level kill test, forced short histories, single-bit changes at each byte offset and a simulated sync error live in [the journal tests](../tests/test_journal.py).

## Change the program

Stop the owner. Retain the old program, log and independently recorded tip. Use a higher schema number and both journal grants. Run `axc flow migrate BEFORE AFTER LOG -o NEW_LOG --default enabled=false --expect TIP` with the actual new fields and a fresh destination in a trusted directory. Repeat `--default` once per added input. Using `--expect` is optional and strongly recommended to detect rollback.

First the owner proves [legacy compatibility](flows.md#preserve-a-protocol) without exceptions. Under the source lock it checks the old chain and recomputes every old answer, translates the inputs, recomputes full new answers and compares the old projection. It serializes a separate ledger with the new identity. It replays that ledger and compares the complete final row stores before syncing and linking the result to the destination. The source remains untouched. A larger encoding can exceed the journal limits even when the proof succeeds.

Audit the new tip and preserve it separately before switching writers and clients to the new schema. This operation cannot merge concurrent histories or transform the table layout. Returning to the original log loses later writes to the new log. See the [map upgrade](../examples/flows/README.md#upgrade-a-record-format).
