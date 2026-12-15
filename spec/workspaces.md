# Verified workspaces 1

A workspace is an owner-controlled SQLite file. Use a private, local filesystem with working SQLite locking and durable flushes. Anyone who can replace the database or run arbitrary owner commands controls the project. Give agents a [scoped session](sessions.md). Keep the database, side files, local paths and draft history out of version control. Review exported text for sharing.

## Owner commands

| Command after `axc store` | Behavior |
| --- | --- |
| `init DB` | Exclusively create a new database with empty revision 0. No overwrite. |
| `head DB` | Read the published revision, snapshot, event and verifier policy. |
| `add DB REV NAME FILE [NAME FILE ...]` | Verify complete new definitions from a pinned base. Add the entire group or none. |
| `show DB NAME [REV]` | Export a normalized source string, identity and interface from the selected snapshot. |
| `rename DB REV OLD NEW` | Move an existing binding to a free name. Preserve the underlying identity. |
| `history DB [LIMIT]` | Read the last 20 events, or up to 100. |
| `rollback DB REV TARGET` | Reverify the retained target, append an event and restore its bindings under the current policy. |
| `revalidate DB REV` | Reprove the current bindings under the installed verifier. Use after a policy change. |
| `audit DB [EXPECTED_TIP]` | Validate the chain and all retained roots. Reprove each distinct definition, checking an optional external tip. |
| `gc-plan DB` | Check structure and count unreachable blobs without proving or deleting. |

Names are one to eight dot-separated identifiers, at most 255 characters in all. The final segment must equal the declared name on import. The scalar subset has no calls between bindings. Several versions can coexist under different names. The same canonical definition can have multiple names and projections. A change to a reviewed contract requires a new owner-authorized binding.

## Identity and publication

Hashes use the [scalar encoding](scalars.md). The domain tags are `interface`, `definition`, `projection`, `bucket`, `snapshot` and `event`. A projection stores the source and definition identity. A name selects one of 256 buckets via the first byte of its `name` digest. Buckets map names to projections. The snapshot pins bucket hashes, a format number and a policy digest covering the core, parser, interpreter, verifier, distribution version and solver version. Reordering imports leaves this identity unchanged. The event chain stores the prior event, revision, root, changes with proof keys, action and optional restore target. History remains reachable through rollback. An event hash authenticates content only relative to a trusted tip.

Body edits must leave the signature, parameter names, constraints and effects unchanged. Incoming definitions are checked from normalized source. Publication requires all proofs and a nonempty domain. One transaction can share successful verification of exactly equal semantic identities. No disk proof is trusted to approve a new body. SQLite uses an immediate write transaction and full synchronous commits. The head changes only if the expected revision and event still match. A failed operation leaves the old head intact.

Disjoint changes can merge if no intervening event touched any name in the read or write set, including a change later undone. A whole-project read, rollback or verifier migration prevents this merge. On `conflict` the owner CLI exits 6. Reload the current project and review the change. A corrupt blob or unavailable policy blocks affected operations. A digest check does not defend against an attacker rewriting the entire file and its history. Retain the expected event separately where that matters.
