# 009 · Can a cold client repair an installed program?

**15 December 2026 · Development protocol.** [Cases](../eval/onboarding.py) · [Installed child](../eval/installed.py) · [Runner](../eval/cold.py)

The earlier pilots provided function signatures directly. This study asks a fresh model to inspect a live program, observe a failed obligation, edit, verify and commit through the same local JSON interface shipped to agents. No demonstrations from these eight tasks or answers are given to the model. This is a small self-authored usability study. It has no frontier comparison.

## Design

Prepare a distinct database for every cell. Four cases start at dev2. Four start at dev1 and are audited and revalidated by an owner with dev2. Install both compilers into separate, non-editable Python environments. Run them with isolated Python from empty working directories. The owner opens a transaction with one editable target and one read-only library definition. A body-only seed produces one known diagnostic. The model receives the requirement, fresh handles and the mandate to inspect the target, verify the failure, fix it, verify and commit. It never sees the seed diagnostic until it requests it. No shell, source tree, server tools, external search, grader or database paths are available to the model.

Compare three interfaces. All receive the generated hello message. Minimal help disables additional docs. Lookup includes the installed bootstrap card and permits all lookups. Packet adds the full set of installed session and edit records. Both documentation arms receive migration notes on upgraded workspaces. In a separate tokenizer calibration the bootstrap alone measured 694 tokens, all session and edit records together 1,539, and a single array of all 165 records 11,699. The latter exceeds the entire 8,192-token context and is excluded. No task-specific hints select records.

Predict that the packet improves complete repairs over minimal help and costs more input tokens. Compare lookup separately. A failure to inspect the target source or context, verify the seeded error against its live handle, or verify the final repaired draft fails the workflow even if a correct definition is committed. A committed result must survive a fresh process, an audit and independent native comparisons on the full finite input domain. The read-only binding must remain unchanged. No token savings count as an improvement if fewer tasks pass.

One run per arm per task. The first successful commit ends interaction. No retries outside the conversation. Record first-patch successes, incorrect operation, topic, mode and symbol guesses, stale handles, malformed requests, calls, documentation content tokens, total metered input and output tokens including retries, request and tool time, startup, validation and reopening. Count a first-patch success only for a complete pass with exactly one patch request. Report correct committed behavior separately. An infrastructure issue prevents a complete report.

Use greedy Qwen3 4B Q4_K_M under the [008 runtime](008-design.md) with reasoning disabled and no prompt cache. Fresh context in a shared warm worker, one active sequence. Allow 12 calls with 192 output tokens each per cell. Stop before a request exceeds the context window or after 90 seconds of interaction. Charge bootstrap reads and prompt accounting to the interaction. Use [the server's template and tokenizer](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) to check actual request size. Model usage includes documentation again on every turn in context. Count standalone documentation and tool tokens as overlapping diagnostics only. Track setup, restart and native grading separately. No paid calls.

Report descriptive counts and costs only. Eight paired tasks and fresh random refs are inadequate for a general result. If the documentation arms both fail to complete half the workflows, test a different editing interface before expanding the trial. Preserve the baseline even in that case.

An unscored calibration used the installed clamp recipe on a separate upgraded workspace. In six calls the model recovered from an already-active transaction, read the target, verified its overflow, edited, verified again and committed. The session reopened and audited. This teaching fixture is excluded from all counts.

## Reproduction

The runner uses the revision adding this design. Install [af55faa](https://github.com/Bauda/Axiom/tree/af55faa2537e9dec6b438f46181c1a49db934b46) as OLD and [fc015a3](https://github.com/Bauda/Axiom/tree/fc015a35d93781768e738d89678ac87ed7d596f4) as CURRENT with the verify and native extras. Use the Python executable from each environment. Install the same extras in the runner. Run with a fresh private destination. Use the [Linux judge](../eval/README.md) for scoring. Keep the runner revision fixed on both hosts.

```sh
python -m eval.cold plan
python -m eval.cold admit
python -m eval.cold run SERVER MODEL CURRENT OLD ../cold
python3 -m eval.cold score ../cold
python3 -m eval.cold report ../cold ../cold.csv
python -m eval.cold compare ../cold.csv
```

The optional resume operation takes the same arguments as run. It refuses to reissue an interrupted conversation. Seed 91039, order digest `953f75fe43e6f268d4689b1910d3ce3dc5ca2edbe870d235d95c269bbab246ed`, installed reference `6099620d11ab33864d6a070c5f68c273a69ad79794387379e6f6309a2aeb2890`.
