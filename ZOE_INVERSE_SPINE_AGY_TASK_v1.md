# Antigravity CLI (`agy`) Execution Spec: Zoe + ABL∀TION Inverse-Reasoning Spine (`v1`)

## Detected Environment Grounding
- **Zoe Repository**: `/home/cowboy/research/Zoe`
- **ABL∀TION + GEM Repository**: `/home/cowboy/ablation`
- **Verified Phase-1 Mathematical Spine**: `/home/cowboy/research/Zoe/desktop/zoe_inverse_spine_v1.py` (`8/8` unit tests passing)
- **Local `:8088` White-Box Endpoint (`zoe-qwen4.service`)**: `http://127.0.0.1:8088/v1` (live detected: `True`)

## Guardrails (Non-Negotiable)
1. Preserve all existing passing tests in `/home/cowboy/research/Zoe/tests/` and `/home/cowboy/ablation/tests/` (`test_fuzzy_trace_v26.py`, `test_cli.py`, etc.).
2. In `/home/cowboy/ablation/README.md`, NEVER remove or alter the `## Capabilities` section (keep all 11 collapsible drawers 100% intact) and use exact `ABL∀TION` / `ABL∀TION + GEM` naming.
3. Keep `:8088` requests trace-free (`chat_template_kwargs={"enable_thinking": False}`, `top_logprobs=16`, `120s` timeout).

## Unified 3-Phase Execution Plan for `agy`

### Phase 1: Zero-Token Prime-CFG & Semiring Pre-Compression in `zoe-partition`
- Import `ZuseFlowgraphAnalyzer` and `semiring_fold_straight_line` from `/home/cowboy/research/Zoe/desktop/zoe_inverse_spine_v1.py` into the `zoe-partition` preprocessing path (`PartitionedAgentWrapper`).
- Before constructing crux prompts for `:8088` (`qwen4-35b-a3b`) or escalated verifiers:
  1. Decompose each function CFG into 1-entry/1-exit Zuse primes (`extract_sese_regions_and_primes`) and compute additive ratio-scale `MCC-V2` + `piwowarski_unstructured_violations`.
  2. Fold deterministic straight-line basic-block chains in logarithmic depth (`semiring_fold_straight_line`) and auto-collapse structured low-complexity primes (`is_irreducible_crux == False`) locally at `$0` token cost.
  3. Record `yao_cut_lower_bound_bits` alongside Edmonds-Karp min-cut weights in the benchmark telemetry JSON.
- Re-run the 30-task `qwen4-partition-benchmark` harness and emit an updated SHA-384 Merkle receipt comparing net token usage against the `1,217`-token baseline.

### Phase 2: Galois/Region-Effect Gate, `Divide-and-Query` Referee, & Causal Vector Cuts in `Zoe`
- Integrate `RegionEffectGate`, `shapiro_divide_and_query`, `SynchronousSafetyObserver`, and `MatternVectorClock` into `/home/cowboy/research/Zoe/desktop/zoe_fuzzy_trace_v26.py`:
  1. Enforce `RegionEffectGate.verify_stage_isolation` across `MEASUREMENT` (`top_logprobs=16`), `EVIDENCE` (`EQ-16` counterfactual citation-collapse), `BELIEF_UPDATE`, and `ACTION`, and verify `can_parallelize_safely` across `EQ-15` Parallel Gist + Verbatim drawers.
  2. When `THM-15` cross-family referee (`qwen4-35b-a3b` vs `smollm2-135m`) detects divergence on a multi-step derivation tree, invoke `shapiro_divide_and_query` to localize the exact faulty node in `ceil(log2(N))` referee checks instead of re-running the full trace.
  3. Attach `MatternVectorClock` consistent-cut timestamps and `SynchronousSafetyObserver` (`ANSWER / ASK / ABSTAIN`) status into the `/api/fuzzy-trace/evaluate` SHA-384 receipt.
- Add pytest coverage (`tests/test_inverse_spine_v1.py`) and verify 100% of existing + new tests pass.

### Phase 3: `ABL∀TION` Multi-ISA Synthetic Inverse-Training Trace Generator
- Create `/home/cowboy/research/Zoe/tools/generate_ablation_inverse_traces_v1.py` pairing `ABL∀TION`'s deterministic static analyzers with `ZuseFlowgraphAnalyzer`:
  - Takes compiled test binaries across target ISAs, lifts each function's CFG and deterministic analyzer invariants via `ABL∀TION`, decomposes into Zuse primes, and writes verified JSONL records `{prime_cfg, semiring_summary, a_tau_target, ground_truth_invariant, sha384}` into `/home/cowboy/research/Zoe/evidence/ablation-inverse-corpus/` for zero-training local episodic crux lookup and future single-GPU QLoRA/GRPO post-training.
