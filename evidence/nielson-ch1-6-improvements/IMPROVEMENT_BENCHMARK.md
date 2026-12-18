# Book #6 (Nielson, Nielson & Hankin 1999) Verified A/B Improvement Benchmark

- **Recorded UTC:** `2026-12-18T21:54:28.617566+00:00`
- **All Assertions Passed:** `True`

## A. ABLATION CFG Dominator Tree Speedup (Legacy BFS vs. Nielson Table C.1 rPostorder)
- **51 blocks:** legacy `0.185 ms` -> Nielson rPO `0.071 ms` (**`2.62x` faster**, parity=`True`)
- **151 blocks:** legacy `1.26 ms` -> Nielson rPO `0.173 ms` (**`7.3x` faster**, parity=`True`)
- **301 blocks:** legacy `4.866 ms` -> Nielson rPO `0.33 ms` (**`14.73x` faster**, parity=`True`)

## B. Chapter 6 Worklist Solver Scaling (Naive LIFO vs. 3-Queue SCC)
- **61 blocks:** LIFO `394` iters -> 3-Queue SCC `85` iters (**`78.43%` fewer evaluations**, RR passes=`4`, parity=`True`)
- **121 blocks:** LIFO `1255` iters -> 3-Queue SCC `169` iters (**`86.53%` fewer evaluations**, RR passes=`4`, parity=`True`)

## C. Live 7/7 Engine Cross-ISA RuntimePrimeCruxCache (`x86_64` -> `aarch64`)
- `x86_64`: `active_engines=7/7`, `action=ESCALATE_RESIDUAL_SLICE`
- `aarch64`: `prime_crux_cache_hit=True`, `cloud_tokens_used=0`, `savings_ratio=1.0`
- Ledger: `total_runs=2`, `jsonl_entries=2`, `max_active_engines=7`, `receipt=16ffb09d7077c218c6a87fe3...`

## D. Precision & Errata Regressions
- `1-CFA vs 0-CFA`: `2 -> 1` callees (`-50.0%` spurious targets)
- `Coupled Signs dead-branch pruning`: `True`
- `rho_SIP`: impossible pruned=`True`, const synthesized=`3`
- `Table 5.5 if-clause o theta_0 fix`: `True`
