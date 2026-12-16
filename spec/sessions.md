# Scoped edit protocol 1

Start `axc session DB [--edit NAME | --read NAME]...`. Pass UTF-8 JSON objects, one per line on stdin. Each line receives a single JSON response on stdout. EOF drops drafts. Use `axc protocol --json` for the generated structural request schema. Runtime checks enforce types, limits, ownership and state. No socket or network access is required.

Only an owner starts the process. A read grant exposes that binding. An edit grant includes read access and permits only body changes. No bindings are accessible by default. Up to 128 can be granted. A grant is fixed at startup. No request can add dependencies, change signatures, weaken constraints, read files, execute shell commands, rename bindings or roll back the workspace. A client with separate access to the owner's operating system or database is outside this boundary.

## One change

Prepare a disposable workspace once as owner.

```sh
axc store init policy.axdb
axc store add policy.axdb 0 plans.eligible examples/selection.ax
axc session policy.axdb --edit plans.eligible
```

Send the following requests in order. Substitute the current `ref` returned by `begin` and replace it with the new one from `patch`.

```json
{"op":"begin"}
{"op":"context","ref":"CURRENT"}
{"op":"patch","ref":"CURRENT","mode":"delta","text":"if all_areas: return paid"}
{"op":"run","ref":"NEW","args":[true,true,0]}
{"op":"compare","ref":"NEW","except":"all_areas"}
{"op":"verify","ref":"NEW"}
{"op":"commit"}
```

The test returns true. The comparison proves unchanged behavior outside nationwide selections. Verification checks the original contract, which here only requires safety. The commit publishes revision 2. A fresh process can export the committed source with `axc store show policy.axdb plans.eligible`.

## Requests

| Operation | Fields and behavior |
| --- | --- |
| `docs` | Read the [offline reference](../docs/agent/start.md). Optional `action` defaults to `start`. The positional lookup argument is `query`. CLI options become plain fields such as `since`. Like `hello`, this operation also works outside a transaction. |
| `hello` | Protocol and compiler versions, operation names and edit modes. |
| `guide` | Use one editable `ref` and optional command `text`. Set `preview` on a guided verify to see examples. Retrieve a state-specific menu and grammar as described below. Can write and takes no budget. |
| `begin` | Pin a snapshot and get names, current refs, result types and edit permissions. Optional integer `revision` rejects a different head. |
| `search` | Filter granted bindings by case-insensitive name or parameter substring `query`, exact result `returns` or parameter `types`. Page with `offset` and `limit` (1–32). |
| `context`, `source` | Use `ref`. Return the complete current scalar context or normalized projection. Contracts are immutable. |
| `choices`, `holes` | Use `ref`. Optional `path` for choices, default `body`. Options describe syntax only. Paths count children from zero. |
| `patch` | Use `ref`, `mode` and the payload below. Success replaces that binding's ref. Invalid edits leave the current draft unchanged. |
| `check`, `verify` | Use `ref`. Check reports structural type and holes. Verification runs all obligations from scratch. Request `full: true` for proof details. |
| `run` | Use `ref` and positional JSON `args`. Test a single input in the interpreter. |
| `compare` | Use `ref` and optional prefix predicate `except` to compare with the pinned implementation on the remaining nonempty domain. |
| `commit` | Reprove all changed bodies and publish them together under [workspace conflict rules](workspaces.md). |
| `abort` | Discard all drafts, leave the published snapshot untouched and invalidate refs. |

For a `patch`, the `prefix` mode takes `text` and optional node `path`. It can introduce typed holes. The `infix`, `math`, `function` and `delta` modes take `text` for the entire body as in [expression edits](edits.md). A delta always uses the pinned original as its previous behavior. The `solve` mode takes no payload and asks for a unique implementation of the pinned contract. The `reuse` mode takes `from`, the ref of a granted definition. It maps parameter positions, checks signature compatibility and proves the copied body against the destination contract.

Refs are opaque and local to the session. A successful patch invalidates the prior ref even if the body is unchanged. The entire grant set counts as read. An ordinary proof failure leaves drafts available for repair. A conflict drops the transaction. Begin again against the current snapshot before reapplying a reviewed change. A successful commit also invalidates all refs. `compare` is a diagnostic unless the owner independently makes its relation a required acceptance check.

The request limit is 131,072 bytes including the newline and the normalized JSON representation must also fit. Duplicate fields, extra fields and non-finite numbers are rejected. The default read budget is 4,096 encoded ASCII bytes. Set `budget` from 256 to 262,144 on a read request. If the complete payload does not fit, `context_overflow` reports its size. No requirement is silently hidden. Edit responses do not take a budget. A status of `typed`, `tested` or `draft` cannot authorize a verified publication.

## Guided single-binding edits

Grant exactly one editable binding and any permitted read-only references. After begin, send `{"op":"guide","ref":"CURRENT"}`. Keep the returned ref on the client and show only the `display` to the model. The `grammar` field contains optional llama.cpp GBNF for the next command. Regenerate it after every response. The grammar constrains the action and payload shape. A write still needs to parse, type-check and prove.

Send one command as a string in `text` with the latest ref. Example exchange for a definition with an integer input x and a postcondition limiting the result to ten.

```json
{"op":"guide","ref":"CURRENT","text":"inspect"}
{"op":"guide","ref":"CURRENT","text":"verify"}
{"op":"guide","ref":"CURRENT","text":"write return min(x, 9)"}
{"op":"guide","ref":"NEW","text":"verify"}
{"op":"guide","ref":"NEW","text":"commit"}
```

The guide keeps track of which operations have been completed. An inspection shows the original requirements and the current body. Verify returns the real proof status. Write uses the complete [function edit](edits.md) with its normal safety and contract checks. The right to publish through the guide requires a changed body followed by a fresh explicit verification. Commit reproves in the transaction. Unchanged drafts and failed writes stay editable. Use `docs TOPIC_ID` for one complete installed record. Use `abort` to drop all changes.

The response includes the underlying operation in `action` and its result in `observation`. A terminal response has an empty list of actions. A conflicting commit drops the transaction. An ordinary patch through the lower-level protocol expires the guided ref. This convenience interface does not add permissions or change the lower-level proof requirements. It cannot certify requirements absent from the contract.

### Preview a proved edit

On a guided `verify` call, set the optional Boolean `preview` to true. For example, after a write, use `{"op":"guide","ref":"NEW","text":"verify","preview":true}`. The flag applies only to that request. It adds text to `display` when verification advances a changed draft from review to ready. The proof in `observation`, menu, ref and saved definition are unchanged.

```text
Checked outcomes. Compare with the request.
(x) old -> edit
(0) 0 -> 0
(255) 10 -> 9
(1) 1 -> 1
(2) 2 -> 2
(3) 3 -> 3
(4) 4 -> 4
```

The left value is from the binding at begin, even after several writes. The right is the current checked draft. No requested answer is supplied. Inspect both preserved and changed behavior. Issue another write followed by verify if an outcome contradicts the request.

Up to six distinct inputs satisfying the precondition run in the interpreter. Try zero, extremes, single-argument changes and small values first. Fill from a bounded search over the typed domain. Limit the search to 2,048 proposals, four arguments and 512 nodes across the shared contracts and both bodies. Stop at 512 UTF-8 bytes of preview text, keeping complete rows. A limit message or empty search supplies no evidence of equivalence.
