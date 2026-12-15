# Closed modules 1

A module is a UTF-8 JSON object with exactly three fields. Use integer `format` 1, an `entry` binding and an object of `bindings`. Every name is a [qualified binding](workspaces.md). The last segment must be the name of its definition. Duplicate keys, free references and holes fail. The document is self-contained. No source path, mutable library or ambient effect is resolved during execution.

A binding is a complete [scalar definition](scalars.md) string or an object with a `signature` string ending just before the body keyword, an optional `let` array, an optional `tail` array and a required `body` prefix expression string. Contracts can use only the external signature. For the common case of a call pipeline see [parcel](../examples/parcel.axm).

## Calls

Each element of `let` has the form `["fresh_name","qualified.target","expr1","expr2"]` with as many expression strings as the target takes parameters. Evaluate steps in order, even unused ones. Evaluate arguments from left to right with the target parameter types. Only parameters and prior step results are visible. Local names are immutable. No shadowing. Check the callee precondition and append its returned value. The final body has the declared result type.

## Tail calls

An optional `tail` entry has the form `["guard","target","arg1",...]`. After all ordinary steps, evaluate the boolean guard. If true, evaluate the arguments in order and transfer to the named member. Otherwise evaluate the current body. A returned value must meet the postconditions of every active call. See [mutual parity](../examples/parity.axm).

Every tail edge must be part of a closed cycle. Each cycle has one successor per member, identical ordered parameter types, identical result type and a first parameter of type u8. Its value must strictly decrease on each transfer. Verification checks the recursive precondition and the decrease before assuming the target postcondition. Induction on this finite rank justifies the mutual use of contracts. Publication requires all members to verify. Recursion through ordinary calls is rejected.

The source interpreter checks every deferred postcondition on return. Native execution keeps the input checks, call preconditions, arithmetic guards and explicit decrease check. It uses direct control-flow edges inside one shared stack frame per group. Postconditions are proof-only in the object. No native heap allocation is needed in the module evaluation function. Native input, output and platform assumptions are as in [the scalar backend](native.md).

## Proof scope

The entry domain must be nonempty for every definition. The checker verifies each actual argument and the target's precondition. It models the result as a fresh value constrained by the return type and the target's written postcondition, including all of its safety checks. It assumes no hidden implementation detail or additional correlation between calls. This can rule out a modular proof of a correct implementation.

A failed condition is replayed with the root input on the exact linked interpreter. An abstract counterexample with no corresponding execution failure yields `unknown` and `insufficient_contract`. It includes the hypothetical call results. This diagnostic can justify strengthening a guarantee with appropriate authority or changing a caller to handle all permitted results. A concrete `refuted` result includes the observed failure. All unresolved obligations block native builds.

The per-routine default solver budget is 3,000 ms. The input limit is 16 MiB, 16,384 bindings and 32 ordered calls per binding. Every expression has the scalar limits. At most 16 members form a tail group. Ordinary calls form a DAG of height at most 32 after collapsing groups. The static worst-case visit count for any root must be at most one million. Acyclic costs are one plus the sum of called costs. A tail group costs 256 times the maximum such cost among its members. These are conservative admission bounds.

## Identity and reuse

Domain-separated hashes use the scalar encoding convention. A routine identity includes its own interface, positional argument expressions, target interfaces, body, guard and tail argument expressions. Callee names and local names are excluded. The linked hash extends each routine with its ordered callee implementation hashes. For a tail cycle, follow successors once from the selected root, assigning slots by traversal. Each member therefore has a deterministic rooted encoding under simultaneous renaming and permutation. Symmetric equivalent rooted encodings can share a hash. The snapshot additionally covers the complete parsed document including names, source strings and the binding-to-linked-hash map. A snapshot can change while the entry's linked hash stays fixed.

Proof reuse is internal to one engine process. The key covers the routine identity, scalar proof policy, module source and checker fingerprints and timeout. A changed implementation with the same interface can reuse a caller proof. Every affected implementation is relinked. A changed target contract changes the caller's proof key. No new proof set is installed after a failure. A native build runs verification in a fresh engine and accepts no supplied certificate.

## Commands

```sh
axc module check examples/parcel.axm --json
axc module verify examples/parity.axm --json
axc module run examples/parcel.axm 255 --json
axc module impact examples/parcel.axm examples/parcel.axm --json
axc module inspect examples/parity.axm ir --json
axc module build examples/parcel.axm -o parcel.exe --json
```

The parcel result is 215. Impact verifies both inputs and reports changes to interfaces, local proofs and linked dependencies. Module documents and [scalar workspace transactions](sessions.md) are separate interfaces in this version. Module commands do not update a workspace.

## Live module revisions

`axc module revise FILE NAME [-o NEW_PATH]` accepts one JSON object per line on stdin, with the [session framing limits](sessions.md). The input module must be a file. The owner selects a single editable final body, plus an optional new output path. The whole module must verify before the first request. No client-supplied paths, types, declarations, effects, references or certificates are accepted. Editing a member of a tail group only changes the base-case body.

| Request | Action |
| --- | --- |
| `{"op":"head"}` | Read current receipt, scope, contract, fan-out and save permission. |
| `{"op":"edit","base":0,"body":"min units 175"}` | Replace the current target's complete final expression in its original scope. Reject holes. A semantically identical syntax tree leaves the revision unchanged. |
| `{"op":"event","revision":0}` | Retrieve an accepted receipt including its canonical body. |
| `{"op":"restore","base":1,"revision":0}` | Verify a previous body, restoring its precise source and snapshot as a new revision. Restoring the current source is a no-op. |
| `{"op":"save","base":2}` | Reparse the complete projected document, compare it to the in-memory graph and verify in a fresh engine. Require an identical linked proof key. Publish once to the owner-selected unused path. |

A nonnegative integer base must exactly match the current revision, starting at zero. `proved` accepts a change, `unchanged` retains the head. Errors, unresolved proofs and invalid stale requests do not advance it. The limit is 512 accepted changes per process. Every receipt covers revision, action, previous event digest, binding, snapshot, linked entry, full proof key and body. Its event hash uses tag `module-event`. Retain the receipts externally for review. The history is process-local and discarded at EOF. The saved document contains only the ordinary module. The owner can version it in Git.

The editor keeps all signatures, call sites and tail edges fixed. The inbound closure follows both ordinary and tail edges, including each member of an affected cycle. Recompute linked identities of all affected roots in dependency order. Every proof key is checked against the current engine. Unchanged caller obligations can use the same key even when their linked code changes. A failure leaves the prior graph intact. The proof covers the stated contracts. Separate behavioral tests remain necessary.

Saving serializes compact sorted JSON up to the module size limit. A complete, synced temporary file in the destination directory is hard linked under the new name, then the temporary name is removed. Existing names are never replaced. Require a trusted directory and hard-link support. A crash can leave a temporary name, and media durability of the directory entry depends on the filesystem. The input file is a snapshot read at startup. No lock is held on it. Use the scalar workspace service when concurrent durable transactions are needed.
