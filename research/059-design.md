# 059 · Search in the direction of a damaged draft

**16 December 2026** · Development replay design · [035](035-results.md) · [053](053-results.md)

In 053, ranking the full pool by the names and call relationships in a first Python draft solved 45 of 120 attempts. The small menu tied that total, but seven gains and seven losses lay behind the tie. The full search hit its term limit on 37 of the 40 requests. The compiler chose which call trees to consider before seeing the draft. It could eliminate a useful expression in favor of a different one that agreed on a small sample.

We have seen these tasks and results. Freeze a different search before scoring any new choices. This study reuses the 120 first Python replies from those ten projects. They contain a mean of 3.57 distinct recognized functions from 6.7 available and 5.05 directed links. One reply has no recognized name. No new generation, teacher intervention or correction from hidden verdicts. Treat this as a test of a search mechanism on familiar tasks, even if it wins.

## Hypothesis

Use the draft to prune incomplete programs. Preserve the [existing links score](../axiom/hints.py) so that an improvement cannot be attributed to changing the target. [Li and colleagues](https://arxiv.org/abs/2403.03997) combine iterative model feedback with weighted enumeration. [Bee Search](https://arxiv.org/abs/2310.04327) studies ordering bottom-up generation by cost. Here the score counts a dependency only once, wherever and however often it occurs. There is no model inside the search loop. Test a top-down bound on the best score a partially built expression could still reach.

The primary arm **Union** ranks both a normal pool and a second pool of trees explored under that bound. Compare to **Full**, the original larger 053 algorithm under the current compiler. Predict at least six additional successes net, a positive lower bound of a paired 95% interval, no timeouts, p95 search and proof below three seconds and at most 1.2 times the total seconds per success of Full. Require passing these gates and the correctness checks to recommend Union for fresh evaluation. If it loses, keep the present interface and identify whether search, ambiguity or cost limited the result.

## Algorithms and controls

For each binding use its existing API, types, contract and two public examples. A draft supplies only the ordinary vocabulary reader's sequence of names and set of labels. Labels are recognized names and directed parent-child pairs. Never evaluate or repair the text as source. All policies score a candidate by twice its common label count divided by the combined label count. Each selected expression still needs a new program proof and replay of both public examples.

* **Full** uses size-first bottom-up search with the standard extra unlabeled probes and merges. Reconcile choices with the prior recorded 053 version, including any mismatches.
* **Order** moves functions mentioned by the draft to the front of the bottom-up library, in first-mention order. Other functions keep their original order. Same size, probes and merging as Full.
* **Bound** starts from a hole of the required output type. Fill a typed slot with an input or a legal API call. Track labels using sets. Bound the number of new matching labels by how many are reachable for the remaining argument types and call budget, and by how many more functions, terminals and edges could fit. Give no penalty for future mismatches. Visit larger upper bounds first. Test complete trees on the public examples. Preserve syntactically distinct trees, including ones indistinguishable on those inputs. Bound is allowed to stop once a matching tree cannot be outscored. State whether the limit prevented that conclusion. No claim of optimal intended behavior follows from optimizing this score.
* **Union** adds Bound candidates to Full, placing Full first on ties. Charge both preparation costs and count both sets of search work. This arm has more potential work. Use Bound alone and Order to examine the tradeoff.
* Keep the original small menu and direct Python results as historical comparisons. Report matched gains and losses against the small menu.

Limit expressions to five API calls and three arguments per call. The bottom-up arms get 24,576 component combinations. Bound gets up to 24,576 generated typed prefixes, including complete ones. These units are different. Each pool has at most 65,536 distinct component evaluations. Charge a single six-second search, ranking and proof budget per decision and at most 48 proof attempts. Failure to find a verified result counts as failure. Reuse prepared work for execution economy only, charging its entire measured cost on each use.

## Measurement

Freeze the 480 decisions before executing against the [035 grader](../eval/rewire/grade.py). Use the same 90-second overall deadline including the charged first reply, selection and grade. Check every distinct selected module snapshot by reloading its projection, verifying the module and comparing the interpreter and isolated executable on all inputs. Publish counts, timing, disagreement with earlier rankings, failure decomposition and reproduction commands. Keep all private drafts and selection artifacts outside Git. Exclude no failed attempts. Stop on inconsistency between execution paths or invalid evidence.

Use 10,000 paired resamples of the ten projects with seed 590231, retaining all four requests and three repeats of each. Report percentile intervals on differences in percentage points and time per pass ratios. Report tokens including the entire first call and all failures. The shared input and earlier model times are measurements from 035. This is a replay with reconstructed costs, not a live interaction. Another local inference job may run during preparation. Avoid interpreting small timing differences as machine-independent gains.
