# 058 · Will an agent use the evidence it receives before committing?

**16 December 2026** · Prospective installation study · [Cold reference](054-results.md) · [Display selection](057-results.md) · [Session semantics](../spec/sessions.md#preview-a-proved-edit)

The repeated-goal guide in 054 committed ten changes on twelve new tasks. Eight committed changes were wrong. [Six concrete observations](057-results.md) would have exposed all eight. Showing the actual results might prompt a repair. Alternatively the model may simply commit as soon as the tool confirms a proof. A plain reminder may do as much as the observations.

## Predictions and decision

The primary comparison is **Review minus Reminder** in successful cold changes, paired by task. Both have an explicit invitation to revise. Only Review shows outputs. Predict at least three extra successes out of 24, a positive lower bound of a paired 95% interval, no increase in wrong commits and at most 1.2 times the total model tokens per pass. To recommend the combined workflow, also require at least three more successes than Goal with no increase in wrong commits and the same cost limit. A control with zero successes has undefined cost per pass. Do not select a default if the comparison is undefined. These are development criteria, not release thresholds.

Report Preview minus Goal, Reminder minus Goal, Review minus Goal and Review minus Preview as secondary contrasts. Include success counts by installation history and the number of cases that first reached the ready stage. Count attempts to rewrite after seeing a successful proof. For the first ready draft, separately measure errors, exposure by six examples, rewrites, corrections, spoiled answers and wrong commits. Reconstruct the checked edit only after the entire capture is sealed. These are explanations of the final score. A better intermediate edit never replaces the final answer.

Keep all four outcomes together when resampling a task. Stratify by history and use 10,000 resamples with seed 580123. Include gain and loss counts and report the 2.5th and 97.5th percentiles. Treat zero-width intervals from tied outcomes as uninformative. If the intervention fails, distinguish failures to reach review, lack of visible evidence and failures to act on a visible issue. Retain the opt-in display as a diagnostic only.

## Four installed clients

Use the same installed dev35 package and objective in every arm. Repeat the original request after every nonterminal guided reply as in 054. Preserve the same system prompt, command choices and order. The first changed draft that passes an explicit verify advances to ready. Only at that transition and any later such transition can the displays diverge.

| Arm | Sampled outputs | Review instruction |
| --- | --- | --- |
| Goal | No | No |
| Preview | Yes | No |
| Reminder | No | Yes |
| Review | Yes | Yes |

For samples, set the installed guide's optional `preview` flag on a verify request in the review phase. Supply no expected outputs, target labels, tests or extra facts. For the reminder, append this text following the repeated request on that transition.

> A proof only checks the written contract. Check the edit against every part of the request. If anything is wrong, use write to correct it before committing.

Count how often all four first-ready drafts are identical and retain discrepancies. Use new workspaces and empty conversations in all cells. For upgrades create the original store under dev1 and reopen on dev35. Include its installed migration notes. Fresh stores start on dev35. Give every candidate a transaction with one editable definition, a read-only neighbor and a seeded failing draft. Leave the choice to rewrite, commit or abort to the model. The same owner intent applies throughout. Do not install extra materials into the agent environment.

## Tasks and checks

Author 24 new development repairs in four groups of six. Cover Boolean decisions, counts and fees, paired byte operations and encoding rules. Within each group split history evenly. Choose weak contracts so a proof alone cannot identify the intended behavior. Include overflow, shift, divisor, postcondition and incomplete-draft failures. Validate each original, exact seeded diagnostic, changed behavior and independent target formulation. Require complete agreement between a Python formula, the interpreter and isolated native execution. Show the grader rejects a different complete and provable edit per task. The author sees the formulas. This is a self-authored diagnostic and cannot establish generalization to external software.

Use Qwen3-4B Q4_K_M under the pinned Vulkan worker. Use greedy decoding without thinking or grammar, no prompt reuse and seed 580117. One conversation per arm and task, 96 in total, shuffled tasks with rotating arm order. Twelve turns of at most 192 generated tokens each, 8,192 context and 90 seconds per conversation including tool time. No paid calls. Record prompt, output, tool and installed guidance counts, failures, elapsed time, installation setup, reopening, grading, worker time and available board telemetry. Costs per pass include all attempts. Compare both actual time and a deadline charge on failures. Exclude fixture design and owner setup from conversation time and disclose them separately.

Seal all attempts before scoring. A pass requires inspection, identification of the original fault, explicit verification of the changed solution, a single durable commit within budget and correct independent native behavior on every legal input. A timeout, missing step, malformed response, wrong edit or exhausted budget cannot count as a pass. Include protocol mistakes even when recovered. An infrastructure or integrity failure stops the analysis until resolved and recorded. Resume only unclaimed attempts. Release counts and reproduction commands. Keep replies, private workspaces and individual program bodies outside the public tree.
