# 035 · Do concrete behavior questions help an agent change an existing application?

**16 December 2026 · Development protocol.** [Compiler precursor](034-results.md) · [Task authorship](../eval/rewire/corpus.py)

We are moving from known calculations with an oracle selector to written change requests and a real local agent. The top-level Axiom postcondition remains true. Neither the compiler nor the agent receives the target formula.

## Comparison

The primary result is **interactive questions minus conventional Python**, accepted changes in percentage points. Predict higher acceptance on these tasks and require an observed gain of at least five points and a positive lower bound of a paired two-sided 95% interval before calling this a development win. To adopt questions over a simpler menu, require the same acceptance criterion against menu review or tied or better observed acceptance with a reduction of at least 30% in total tokens per accepted change. Report all costs incl. failures. These applications and their test oracles were authored here. This is a joint test of the tooling and model on a small development set.

Use 10 new applications in pricing, scheduling, state transitions, data conversion and presentation. Each of four changes per application starts from the same existing policy. A public adapter calls the policy and each policy can call the library. Every target can be implemented with existing calls. Give all agents the same written brief, parameter types and legal ranges, full API inventory with behavior, previous expression, and two test cases. Draw the first uniformly from changed inputs and the second from all other inputs. Seed a separate Python Random with 350513 plus the zero-based task position in corpus order. Do not select or replace examples or tasks using any search result. Three changes have no preserved inputs. Include them in all rates and separate preservation counts.

Check all existing and revised reference implementations across the full finite input tables using the Axiom interpreter, native Axiom, Python and Rust. Require an initial difference on every task, distinct target tables, no disagreements across execution paths and rejection of the old program for the new request. Establish behavior with independent functional oracles. Repair any fixture issues before generating assistance. Use the same shipped dev21 compiler throughout.

## Conditions and actions

1. **Python** edits an expression in an ordinary Python function. Use the public test result and any syntax or runtime error for repairs.
2. **Rust** edits an expression in a Rust function. Give compiler diagnostics and the same public tests.
3. **Calls** writes the nested API expression for Axiom. Give proof and public example feedback. Use the familiar parameter and call syntax.
4. **Menu** reviews the generated call expressions. It can select an option or write a different expression.
5. **Questions** answers one concrete distinguishing call at a time with an index for the intended result. The answers determine a leaf. It can decline and enter the direct editor.
6. **Quick** uses the same interaction with reasoning off for choosing results. Retain reasoning for direct edits.

Run a compiler-only first-choice baseline and the upper bound of a perfect selector. Replay the final selected calls through ordinary Python as a transfer check. Keep identical choices and charge for all prior Axiom assistance on that replay. A shared gain measures tool assistance, not an isolated language effect. Give conventional editors access to pure integer expressions beyond library calls. Keep a single expression slot, immutable surrounding definitions and a side-effect-free subset in every arm. This tests single-policy editing, not unrestricted repository work.

Use at most four model turns per attempt. A menu answer or a question answer costs a turn. In the question arms, follow a singleton immediately. When a question remains at the last turn, permit a direct edit. On an empty menu use the direct editor. Publicly accepted edits are final even if wrong. On a failed edit allow a replacement up to the same limit. No private feedback, selecting the best hidden result, or resetting the deadline. Charge each assisted attempt for its full menu search. Store the generated assistance before running the model.

Use three complete passes per condition with seeds 350519, 350527 and 350537. Shuffle tasks within each pass and rotate conditions within task. Use the pinned Qwen3 4B Q4_K_M with the b13335 Vulkan worker, context 8,192, cache reuse off and the 512 thinking plus 256 visible token reasoning profile from 031. Use grammar-constrained result numbers for the question arms. Quick uses the 256-token no-thinking profile on those decisions. Bound each model call at 60 seconds. Use a common 90-second combined budget including preparation, model, tools and final evaluation. Track end-to-end attempt times and tool and model time separately. No hosted calls. A claimed request is never issued again. A missing meter, infrastructure loss or incomplete receipt disqualifies the complete comparison.

## Grading and analysis

Seal all attempts before evaluating private outcomes. Grade the single final candidate over all admitted inputs in isolated processes, requiring the right output type and exact result. Include the same initial and target transition labels when counting missed changes and regressions. Publish first attempt and final success, budget curves, failures, retries, model calls, wall seconds and tokens per success. Report unmeasured labor, electricity and money as such. Show per-application, family and seed counts. Average seeds and changes within application. Use 10,000 paired bootstrap resamples of the ten applications with seed 350543 and show a stratified sensitivity check with both applications per family resampled. Treat other contrasts as exploratory.

The specific risk from 034 is that choices can cover every displayed result and still omit the intended program. Measure coverage only after sealing. Disclose how often a successful change required leaving the choices and how often selected proposals matched examples but failed other inputs. Compare correctness with the simplest automatic choice before interpreting the contribution of the model.
