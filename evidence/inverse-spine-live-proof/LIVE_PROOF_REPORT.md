# Zoe + ABLATION 3-Book Inverse Spine: Verified Real-Time Live Proof

- **Contract:** `zoe-inverse-spine-live-proof/v1`
- **Mode:** `live`
- **Recorded UTC:** `2026-12-17T00:37:40.245707+00:00`
- **All Deterministic Assertions Passed:** `True`
- **Constitutional Guardrails:** `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`

## Proof 1: 16-Step Straight-Line x86-64 Arithmetic Block (Leighton Sec. 2.6 MRK Fold)
- **Exact Ground Truth:** `43460687281220041731982`
- **Leighton MRK Fold (0 tokens):** `43460687281220041731982` | exact=`True` | latency=`1.604 ms` | phases=`6`
- **Raw Qwen4-35B-A3B (:8088, no spine):** `20056049013007` | exact=`False` | latency=`11628.0 ms` | tokens=`503 in / 15 out`
- **Measured Speedup:** `7249.4x` faster | hallucination eliminated=`True`
- **Prior Thinking-Mode Run (Default :8088):** burned `76,472.6 ms` and `758` tokens (`502` in / `256` out) without emitting an answer (`62,506x` slower than Leighton MRK at `1.22 ms`).

## Proof 2: 12-Block Stripped Firmware CFG (All 3 Books Live Pre-Analysis & Compression)
- **0-Token 3-Book Pre-Analysis Latency:** `52.6 ms`
- **Book #1 Hromkovic:** `rank_gf2=1`, `rank_q=1`, `observer_dfa_cut_bits=2b`
- **Book #2 Cosnard:** `entry_to_exit_shortest_hops=10`, `eisenbeis_jalby_L0=4`, `optimal_unroll_k=1`, `fork_makespan=2.0`
- **Book #3 Leighton:** `retiming_k*=2`, `mrk_phases=5`, `degree=13`, `height=26`, `connected_components=1`
- **Warmed Live :8088 Raw CFG:** `prompt_tokens=754` | `latency=33875.22 ms` | reached `memcpy` sink=`False`
- **Warmed Live :8088 3-Book Compact Crux:** `prompt_tokens=211` | `end_to_end=37346.94 ms` | reached `memcpy` sink=`True`
- **Measured Live Prompt Token Reduction:** `754 -> 211` (**`72.02%` fewer input tokens**)
- **Measured Warmed End-to-End Speedup:** `0.91x`

## Proof 3: Cross-Family THM-15 + 3-Book Drawer Audit + Live Fault Injection
- **THM-15 Cross-Family Referee:** `verdict=CROSS_FAMILY_VERIFIED` | `C_K=0.95904` | `D_K=0.015315`
- **Drawer SHA-384 Receipt:** `62d998a2cbb6188231fe058aa77041ab9d83c1a46f4381180d3fa526742308d73a62e1221eab8096b43f551679a67ac2`
- **Cosnard Mattern Normal Cut:** `valid=True` | `fx_belief_unmutated=True` | `neiger_toueg_quorum_met=True`
- **Leighton Pipeline Audit:** `retiming_k*=2` | `ida_lossless=True` | `ranade_steps=3` (`collisions=0`) | `cs_p_final=0.090706`
- **Attack A (Causal Time-Travel Cut `[[1, 3, 0], [0, 1, 0], [0, 0, 1]]`):** `consistent_cut_valid=False` | `attack_caught=True`
- **Attack B (33.3% Receipt Destruction - 2/6 Shares Deleted):** recovered `278` bytes in `2.452 ms` | `byte_exact_recovery=True` | `sha384=1fd97e25c466678284756c890cc4b4cb...`

## Proof 4: Hromkovic Thm. 2.4.4.3 1-Way vs. 2-Round Escalation Detector
- **8x3 Cut Matrix (`1.943 ms`, `0` tokens):** `rank_gf2=3`, `rank_q=3`, `best_2way_det_lb=2b`, `one_way_cc1=3b`, `recommend_interactive_2round=True` (saves `1b` across cut).

## Reproducibility
```bash
# Verify archived cryptographic SHA-384 seal (0 tokens, <50 ms)
python3 tools/run_inverse_spine_live_proof.py --verify

# Re-run deterministic 0-token proofs offline (no GPU/LLM required)
python3 tools/run_inverse_spine_live_proof.py --offline

# Re-run full live A/B suite against local :8088 (Qwen4) and :11434 (Gemma4)
python3 tools/run_inverse_spine_live_proof.py --live
```
