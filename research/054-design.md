# 054 · Can a cold model complete an installed repair on the release candidate?

**16 December 2026 · Development protocol.** [Original test](009-results.md) · [Earlier guided trial](011-results.md) · [Current tasks](../tools/candidate_cold.py) · [Frozen controller](https://github.com/Bauda/Axiom/blob/d1eea9868fb241defff6c021389dc38c1e939666/eval/cold.py)

## Question

Twelve fresh public changes test what a model learns from the installed package before it has seen a worked solution. Each begins with an owner-staged incorrect expression and a valid earlier commit. The user supplies a requirement and a binding name. The model must inspect, diagnose, repair, prove and commit. The owner has already installed the package, selected the workspace and started a transaction. No credit for setting up those steps. The model receives no project files, evaluator code, internet, private plans or case-specific hints.

The primary prediction is more successful sessions with **guide** than **packet**. Report the unfiltered outcomes even if the opening reference consumes the context window or a valid proof accompanies a wrong change. The earlier threshold of half of fresh tasks is also of interest. **Goal** against guide is secondary. Report the eight earlier new tasks from 011 separately as repeats. Both sets have equal numbers of clean and upgraded workspaces. This is a development sample by the compiler author. It says little about general application work and cannot replace a comparison with another language or model.

| Interface | What the model receives |
| --- | --- |
| packet | Installed hello, bootstrap card, one installed record for every session operation and edit mode, raw handles and a JSON request per step |
| guide | A live set of available commands with the current reference carried by the controller. One plain command per step |
| goal | The guide with the unchanged requested behavior repeated at the end of each later live menu |

The same installed package supplies each interface. Upgrades start with a [dev1 wheel](https://github.com/Bauda/Axiom/tree/af55faa2537e9dec6b438f46181c1a49db934b46). The owner reopens using dev31 and shows the installed change record since dev1. If this exceeds the default documentation budget, query again with the exact returned size within the session limit. Support for this longer history was added before this study. Model responses receive no syntax constraint or automatic correction. Compiler proof only covers the written postcondition and safety obligations. A separate complete behavior check is essential.

## Frozen setup

Use the [candidate source](https://github.com/Bauda/Axiom/tree/d1eea9868fb241defff6c021389dc38c1e939666), its unmodified controller, and an isolated install of each wheel. The candidate wheel SHA-256 is `c3616084ec6208f8016dc0ea677d8526aa82f95773978be5d0208a8228366160`. The installed documentation digest is `7e7ff4a3750baac1f6a9015e1b15a8b00f7b521dccf863220f98d81e3dee62fa`. The task file sits outside the controller's recorded module set. Its SHA-256 is `c7ae355dd46b70ed9563ec29f783f4c6bef0466e0c4696a34a4721c48df4407b`. The [schedule](../tools/candidate_cold.py) digest is `18d6b628b5f99b7f8635b6137d507271e999095fb1b42156ee0d224c767eb5d4`. The [independent answers](../tools/candidate_check.py) are used only during admission. The controller does not import them.

- Windows, CPython 3.13, official Qwen3 4B Q4_K_M with llama.cpp b13335 Vulkan. One warm worker, no prompt cache. Context 8,192. Greedy decoding, thinking disabled, fixed seed 540727. Shuffle tasks and rotate arm order. Each of the 60 sessions gets independent history, a fresh workspace and a read-only neighbor.
- Per session allow 12 requests, up to 192 generated tokens each, 90 seconds from bootstrap through tool use. Charge late calls. Count repeated prompts. No request after context overflow or the deadline. No retries of claimed jobs. Record setup and reopening separately. Report sum of all session times and all tokens divided by accepted changes, including failures. Report the combined menu and documentation token count alongside all tool output. They overlap with input tokens. No API billing.
- Before inference check both wheel identities and the reference digest, then the seeded proof failure, initial menu, full reference and persistent state for each exercise. Check each new reference against its independent behavior rule on every input, using both the interpreter and a linked executable inside the isolated Linux judge.
- Grade only after all conversations are sealed. Reopen to check revision, signature, adjacent binding and durable contents. Require inspection of the original draft, correct tool diagnosis, proof of the changed draft, commit and complete output agreement of the independently rebuilt native executable. A missed required action fails even if the result happens to be right.
- Publish one non-content row per task and arm. Report gains and losses and a paired percentile interval on the fresh set. Draw 10,000 resamples of tasks with replacement within each installation history, six per history, seed 540733. Use sorted positions 250 and 9,749 counting from zero. The interval reflects only task variation within this small authored sample.

## Admission

All 20 seeds produced the intended tool diagnostic, menu and reopening behavior through the installed executables. All 12 new references proved. The independent behavior rule, interpreter and native output agreed on all 264,208 new inputs, including 258,471 changed outputs. These checks cover the exercise definitions. Model outcomes remain unknown.

## Replication

Start with two checkouts. Let `STUDY` name the absolute path to this revision's `tools` directory. Run from the pristine candidate checkout. Use the environments in [CHECKS](../CHECKS.md) and [the offline evaluation instructions](../eval/README.md). Provide absolute interpreter paths for the installed dev31 and dev1 packages and absolute paths to the pinned server and weights. Keep the output directory outside both trees.

```sh
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
sha256sum "$STUDY/candidate_cold.py"
python3 -P "$STUDY/candidate_cold.py" plan
python3 -P "$STUDY/candidate_cold.py" admit
# On Linux with the isolated judge
python3 -P "$STUDY/candidate_check.py"
# On the model host with fresh local state
python3 -P "$STUDY/candidate_cold.py" run "$SERVER" "$MODEL" "$CURRENT" "$OLD" "$RUN"
# On Linux after the complete capture
python3 -P "$STUDY/candidate_cold.py" score "$RUN"
python3 -P "$STUDY/candidate_cold.py" report "$RUN" attempts.csv
python3 -P "$STUDY/candidate_stats.py" attempts.csv
```

Use a platform-appropriate path separator for `PYTHONPATH`. The client invokes each installed interpreter in isolated mode. The repository is visible to the evaluation harness only. A public CSV suffices for the last command, including validation of the schedule and acceptance conditions.
