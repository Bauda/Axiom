# Changing one decision from examples

A search suggests one replacement for the condition of an existing nonfinal rule. All tables, data types, effects, contracts, local definitions, actions and other decisions remain fixed. The final rule is still the fallback. See [flow semantics](flows.md) and the [worked example](../examples/flows/README.md#repair-an-expiry-rule).

## Input and output

`axc flow suggest FILE EXAMPLES [-o NEW_MENU]` reads a flow and a separate UTF-8 JSON object with exactly two fields.

- `request` is a string of 1–4096 characters describing the change.
- `histories` contains 1–16 nonempty arrays of observations. Each observation is `[input, output]`. The two inner arrays follow the declared field order. Omit the schema number, use JSON integers and booleans, and append the text string when the input has one. Each history starts with fresh zero rows. The total limit is 64 observations in a document of at most 131,072 bytes.

The initial source must verify. Each event must pass its decoder, entry condition and table bounds. Include the expected business response, including ordinary business failures. Input errors cannot be changed by this operation. The request contributes identifier words and decimal constants for search and ranking. It is never executed or treated as a specification.

The result includes ordered choices, contrasts, stop cause, search counters and an integrity digest. A choice has an index starting at 1, rule, exact checked prefix expression in `when`, familiar display, identity and evidence status. `screened` is a preview. The compiler does not authorize publication on its strength. Timing and limits can affect how many choices are shown. An empty set can mean that the observations already hold, that the repair requires a different class of change or that search ran out of resources.

## Search and evidence

1. Replay each failing example up to the first incorrect response. Before the first different reply or stored row, both machines see exactly the same event, keys and context. Consequently a changed guard must flip a reached decision on at least one such step. Force each reached decision the other way in the reference machine. Keep potential locations where the required reply is possible and a row or reply changes. Intersect the necessary conditions across failing histories. A remembered change can precede the first incorrect reply.
2. Enumerate local perturbations of literals, comparisons, logic, field references and conjunctions or disjunctions. Favor conditions using named fields. Identify possible command tags using repeated equality tests on one input against different literal values. Try restricting changes to a tag seen at a possible divergence. This is a bounded heuristic. It can miss valid solutions or admit a solution that overfits a demonstration.
3. Check potential flips, replay all histories with sparse rows and reparse the candidate's canonical source. Reject interface changes. For each changed location, generate the normal verification conditions with an independent boolean in place of its decision. Reuse earlier obligations from the freshly proved source. Check the new predicate's own arithmetic on the path reaching it. A changed downstream obligation can fail only where the new decision differs. Check those obligations and require every affected rule to remain feasible. Replay counterexamples before using them to reject additional candidates.
4. Recheck every surviving history on the ordinary array-based reference machine. Coalesce two choices only if a solver proves their projected updates and outputs identical at equal invariant rows and typed events. A distinction at an abstract row does not establish a reachable difference.
5. Produce at most three contrasts from at most 256 concrete observations. Try varying one numeric field or boolean of a supplied event after its original prefix. Keep only admitted observations. A contrast stops at the named step, shows a subset of reply and selected row fields sufficient to distinguish its groups, and gives the original values in that same projection. An empty change uses the original event. Field prefixes are `out_` and `new_`. History and step numbers start at 1. These are predicted results of alternatives, never assertions about which behavior is desired. The report counts remaining pairs without a concrete distinction.

The default search considers up to 4,096 terms, checks at most 24 candidates after example filtering and stops at six distinct choices. It uses a ten-second solver and search budget with cooperative checks. This is not a wall-clock limit for parsing, reference replay, examples and output. A timeout can leave a partial menu. Preserve the stop cause in reports.

## Apply one reviewed change

`axc flow pick FILE EXAMPLES MENU INDEX -o NEW_PATH` uses files from the preceding command. It accepts a decimal index from 1 through 6 within the list. It checks the compiler version, the canonical source including spelling and sample, the exact example bytes and the menu digest. Then it reconstructs the specified guard from the typed source, checks its display and identity, fully verifies both programs with the ordinary verifier and replays all examples. It independently regenerates the choices and contrasts before saving. Differences in elapsed time and diagnostic counters are excluded. Mismatching lists or altered illustrations block the save. Generate a fresh menu after an upgrade.

The result is a separate file. An existing name is never replaced. Preserve the old source for rollback. The digest cannot authenticate the owner or protect against replacement of all input files. Keep those files in a trusted directory. Selection does not establish general compliance with the request. Add independent tests, use [comparison](flows.md#preserve-a-protocol) for unchanged behavior, and use [journal migration](journal.md#change-the-program) only when full compatibility holds.

[Tests](../tests/test_policy.py) cover silent changes, sparse and full row replay, first-divergence filtering, altered guard reachability, unsafe arithmetic, non-vacuity, stale data and rehashed menus. The [calibration harness](../bench/policy_lab.py) evaluates exact transition equivalence against separately supplied target edits.
