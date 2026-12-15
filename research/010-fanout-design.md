# 010B · Editing a definition shared by 9,999 callers

**15 December 2026 · Engineering protocol.** [Harness](../bench/fanout.py) · [Editor](../axiom/revision.py) · [Independent leaf study](010-leaf.md)

A changed body with an unchanged interface should invalidate every linked implementation that contains it while preserving each caller's modular proof. Measure the cost against rebuilding the whole graph with a warm proof cache. The target is a warm local type and effect check below 50 ms at p95 and incremental verification below one second at p95. Test the latter both in isolation and including every in-memory step.

Build a closed pure module with a common bounded u32 function and 9,999 distinct callers. Each caller takes a different offset and promises a corresponding upper bound. Initialize two separate engines with the same definitions. Both must compute all 10,000 proofs, agree on the key and expose the full incoming dependency closure. Keep the interface fixed and vary the common bound without replacement, seed 101041. Retain the first edit and 12 warmups, then measure 200 changes. Report every failure and timeout.

Each measured edit includes request decoding, prefix type and scope checks, source projection, recomputation of all 10,000 linked identities and the named snapshot, verification, revision receipt and response encoding in one process. No terminal I/O, native object generation or disk publication in the edit latency. Check all 10,000 linked hashes changed. Require one local proof check and 9,999 proof hits. Use the same processor affinity as 010 with no concurrent model inference.

On the first edit, last warmup and every tenth timed edit, independently resolve the entire module from a prepared source document and verify it with the second engine. The control gets the same unchanged interfaces and warm caller proofs. Randomize paired order. Compare the entire graph and aggregate proof key. The control skips intermediate edits, and each common body is new to both engines. Count only the 20 timed controls in the paired comparison.

End with a separate full export, fresh verification and reopen. Check all callers on zero, the last input before the cap, the cap and the maximum u32. Compare the exact final snapshot between platforms. Report the first execution, medians, nearest-rank p95, maxima and cold costs. This benchmark covers one graph shape and one type of edit. No claims about changing contracts or stronger program semantics follow from it.

```sh
python -m bench.fanout OUT --core 4
python -m bench.fanout OUT --report
```

Use a new private destination per run, with the verify extra from the commit adding this design. The CLI writes a fixture manifest and a latency CSV. A changed schedule, missing pair or inconsistent reuse count rejects the report.
