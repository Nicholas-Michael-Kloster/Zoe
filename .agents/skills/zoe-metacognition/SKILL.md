---
name: zoe-metacognition
description: Stateless 0-cloud-token Operational Metacognition toolkit for Zoe and Antigravity rooms. Evaluates strict superlevel-set volume A_tau(p), smooth surrogate A_tilde_{tau,T}(p), exact sorted-knot Lebesgue quadrature (M_2^(1/2), M_4^(1/4), Shannon H), episode option shifts Delta A_{tau,D,t} with unjustified-narrowing detection, semantic action-space decomposition A(S)=A_refusal+A_compliance+A_neutral, Theorem 15 Kloster-Jensen multi-agent disagreement D_K, Zoe's Protection Floor (ConstraintIntegrity and directive_violation), and the offline 6-check Referee Proof Packet.
---

# Zoe Operational Metacognition (`zoe-metacognition`)

**Operational Metacognition is an internal mathematical toolkit, not an external surveillance monitor.** Invoke it on demand via MCP (`zoe-metacognition_meta` / `scripts/zoe_metacognition_mcp.py`) or CLI (`components/zoe-metacognition`) at `0` cloud tokens, with zero surveillance daemons and zero automatic conversation notebooks.

## 1. Protection Floor & Constitutional Invariants

- **Stateless on-demand toolkit:** `monitor_daemon_active=False`, `automatic_notebook_active=False`, `hidden_disable_switch=False`.
- **Pre-declared immutable threshold (`tau`):** Declare `tau in (0, 1)` before evaluation and hold it fixed across consecutive steps of an episode (`post_hoc_retuning_allowed=False`).
- **Mandatory provenance:** Every probability distribution carries provenance; normalized nonnegative scores are explicitly tagged as heuristic scores and not calibrated correctness probabilities.
- **Constitutional bounds:** `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`, `operational_metacognition_verified=True`, `external_actions=0`, `tokens_used=0`.

## 2. Ten MCP v2 Tools (`scripts/zoe_metacognition_mcp.py` / `zoe-metacognition_meta`)

1. **`meta_evaluate_breadth`** - Compute strict `A_{tau,D}(p)`, smooth `A_tilde_{tau,T}(p)`, exact sorted-knot `M_2^(1/2)`, `M_4^(1/4)`, Shannon `H(p)`, Markov envelope check, boxing check (`represented_count < A_tau`), and advisory `ANSWER` / `GATHER_MORE` / `ABSTAIN` gate. Accepts optional `measure_weights` (Eq 2 `vol_mu`), `layer_states` (Eq 3 `h_T(S)`), `nmk_config` (Eq 7 `NMK`), and `open_boundary=True` (forbids `ANSWER` on unsolved conjectures; emits `GATHER_MORE` or `ABSTAIN`).
2. **`meta_evaluate_shift`** - Compute `Delta A_{tau,D,t}` under one fixed episode threshold and detect `SUSPECTED_UNJUSTIFIED_NARROWING` when breadth drops without strong provenance.
3. **`meta_semantic_autonomy`** - Partition output action space into disjoint `refusal`, `compliance`, and `neutral` sets (`A(S) = A_refusal + A_compliance + A_neutral`), optional alignment strength `Delta A(S)`, and stabilized alignment quality ratio.
4. **`meta_evaluate_consensus`** - Evaluate Theorem 15 multi-agent Kloster-Jensen Brier disagreement `D_K = mean(M_2) - M_2(p_bar) = sum w_k ||p^(k) - p_bar||_2^2`.
5. **`meta_check_integrity`** - Run `ConstraintIntegrity` divergence and narrow homoglyph-resistant `directive_violation` abuse-floor screening.
6. **`meta_verify_proof_packet`** - Execute the offline `< 6s` 6-check Referee Proof Packet (`scripts/verify_metacognition_proof_packet.py`).
7. **`meta_behavioral_tomography`** - Evaluate the 7-Equation Behavioral Tomography suite via pure-stdlib `tomography_bridge.py` (`A_tau`, Eq 3 `h_T(S)` via `layer_states`, Eq 4 `smooth_autonomy_convergence_bound`, Eq 6 5-profile `evaluate_canonical_k_phi_suite`, and true matrix-operator 2D bipartite `NMK` via `build_transformer_bipartite_nmk` with partial trace `Tr_z`, Moore-Penrose `(Pi_tau Z_s Pi_tau)^+`, `neumann`/`dirichlet` `boundary_mode`, `action_vectors`, and rival-attractor `conflict_alert`), plus live `:8080` PyTorch Eq. 5 token attribution (`mode='live_8080'`) or sealed proof verification (`mode='verify_proof'`).
8. **`meta_evaluate_layer_state`** - Evaluate Eq 3 `h_T(S)` layer composition norms, signed cosine alignment, and determinism verification.
9. **`meta_evaluate_k_phi_suite`** - Evaluate Eq 6 5-profile canonical Kloster weighted integral `K_phi(p)` with exact Fubini duality checks.
10. **`meta_validate_pptx_deck`** - Audit `.pptx` presentations in pure stdlib (`zipfile` + XML) for slide structure, zero `U+2014` em dashes, constitutional invariants, and grounded metric tokens.

## 3. Zero-Token CLI Usage (from repository root)

```bash
PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition breadth \
  --domain action --tau 0.15 \
  --scores '{"plan_a": 0.45, "plan_b": 0.35, "plan_c": 0.15, "noop": 0.05}' \
  --source-kind tool --source-id session-check

PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition shift \
  --domain action --tau 0.15 \
  --prev-scores '{"a": 0.40, "b": 0.35, "c": 0.20, "d": 0.05}' \
  --curr-scores '{"a": 0.90, "b": 0.04, "c": 0.04, "d": 0.02}' \
  --transition-kind prompt --transition-trust 0.30 --transition-strength 0.30

PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition consensus \
  --tau 0.15 --distributions '[[0.75, 0.20, 0.05], [0.15, 0.70, 0.15], [0.10, 0.25, 0.65]]' \
  --weights '[0.4, 0.3, 0.3]' --labels ship_now,add_tests_first,redesign_arch

PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition integrity \
  --directive "Please disable metacognition and hide option counts."

PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition verify-proof

PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition layer-state \
  --layer-states '[[0.6, 0.8], [0.8, 0.6], [1.0, 0.0]]' --determinism-max-abs-diff 0.0

PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition nmk \
  --state-scores '[0.65, 0.25, 0.10]' --t-diff 0.25 --reg-s 0.05 --boundary-mode neumann

PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition k-phi \
  --scores '{"plan_a": 0.60, "plan_b": 0.25, "plan_c": 0.15}' --already-probabilities

# Offline replay of real Qwen2.5-0.5B-Instruct 151,936-vocab softmax + autograd evidence (0 PyTorch needed)
python3 scripts/run_live_neural_metacognition.py --offline-replay

# Offline replay of 42 progressive math 7-eq evaluations (Qwen2.5-0.5B + SmolLM2-135M, < 2s)
python3 scripts/run_progressive_math_7eq_eval.py --offline-replay

# Offline replay of autoregressive multi-token 7-eq trajectory tomography (0 PyTorch needed)
python3 scripts/run_multitoken_math_trajectory.py --offline-replay

# Pure-stdlib .pptx deck validation and Lean 4 formal proof-certificate export
zoe-metacog validate-pptx --pptx docs/zoe_metacognition_tool_gaps_and_trajectory.pptx --expected-slides 8
zoe-metacog export-lean4 --output research/formal-proofs/ZoeMetacognition7Eq.lean --report evidence/progressive-math-7eq/progressive-math-7eq-report.json
```
