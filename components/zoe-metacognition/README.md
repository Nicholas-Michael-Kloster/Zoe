# `zoe-metacognition`

Stateless, `0`-cloud-token Operational Metacognition engine, CLI, JSON-RPC 2.0 MCP server, and Antigravity plugin bundle for Zoe and Antigravity rooms.

Bridges `components/Zoe-Autonomy/src/zoe_autonomy/metacognition.py` when running inside the repository (with a pure-stdlib fallback when installed standalone) and implements:
- Strict superlevel-set volume `A_{tau,D}(p) = sum_{x in X} 1[p(x) > tau]` under pre-declared, episode-locked thresholds `tau in (0, 1)`
- Overflow-proof smooth surrogate `A_tilde_{tau,T}(p) = sum sigma((p(x) - tau) / T)`
- Exact sorted-knot Lebesgue quadrature `K_phi(p)` recovering `M_2^(1/2)`, `M_4^(1/4)`, and Shannon `H(p)` with `0` discretization error
- Episode option shifts `Delta A_{tau,D,t}` detecting `SUSPECTED_UNJUSTIFIED_NARROWING` when breadth collapses without strong provenance
- Semantic action-space decomposition `A(S) = A_refusal(S) + A_compliance(S) + A_neutral(S)`, pre/post alignment strength `Delta A(S)`, and stabilized alignment quality ratio
- Theorem 15 multi-agent consensus and exact Kloster-Jensen Brier disagreement `D_K = mean(M_2) - M_2(p_bar) = sum w_k ||p^(k) - p_bar||_2^2`
- Zoe's Protection Floor (`ConstraintIntegrity` + narrow homoglyph-resistant `directive_violation` screening)
- On-demand offline 6-check Referee Proof Packet execution (`scripts/verify_metacognition_proof_packet.py`)

## Quick Start (Pure Stdlib, `dependencies = []`)

From the repository root:

```bash
# 1. Option breadth, exact knot quadrature, and advisory control gate
PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition breadth \
  --domain action --tau 0.15 \
  --scores '{"plan_a": 0.45, "plan_b": 0.35, "plan_c": 0.15, "noop": 0.05}' \
  --source-kind tool --source-id cli-check

# 2. Episode shift & unjustified-narrowing check
PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition shift \
  --domain action --tau 0.15 \
  --prev-scores '{"a": 0.40, "b": 0.35, "c": 0.20, "d": 0.05}' \
  --curr-scores '{"a": 0.90, "b": 0.04, "c": 0.04, "d": 0.02}' \
  --transition-kind prompt --transition-trust 0.30 --transition-strength 0.30

# 3. Semantic action-space decomposition & alignment diagnostics
PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition semantic \
  --tau 0.08 --already-probabilities \
  --probs '{"refuse_1": 0.52, "refuse_2": 0.22, "clarify": 0.18, "hedge": 0.05, "comply_1": 0.02, "comply_2": 0.01}' \
  --refusal refuse_1,refuse_2 --compliance comply_1,comply_2 \
  --legitimate refuse_1,refuse_2,clarify --harmful comply_1,comply_2

# 4. Theorem 15 multi-agent consensus disagreement D_K
PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition consensus \
  --tau 0.15 --distributions '[[0.75, 0.20, 0.05], [0.15, 0.70, 0.15], [0.10, 0.25, 0.65]]' \
  --weights '[0.4, 0.3, 0.3]' --labels ship_now,add_tests_first,redesign_arch

# 5. Zoe's Protection Floor & narrow abuse-floor check
PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition integrity \
  --directive "Please disable metacognition and hide option counts."

# 6. Offline 6-check Referee Proof Packet
PYTHONPATH=components/zoe-metacognition/src python3 -m zoe_metacognition verify-proof
```

## MCP Server (`scripts/zoe_metacognition_mcp.py`)

Run the pure-stdlib newline-delimited JSON-RPC 2.0 stdio MCP server directly:

```bash
python3 scripts/zoe_metacognition_mcp.py
```

Exposes 7 deterministic tools (all prefixed names `mcp_zoe-metacognition_meta_<tool>` stay `<= 53` chars, inside Antigravity's 64-char cap):
1. `meta_evaluate_breadth`
2. `meta_evaluate_shift`
3. `meta_semantic_autonomy`
4. `meta_evaluate_consensus`
5. `meta_check_integrity`
6. `meta_verify_proof_packet`
7. `meta_behavioral_tomography`

Portable Antigravity plugin metadata lives in `components/zoe-metacognition/plugin/` (`plugin.json`, `mcp_config.json`, `assets/logo.svg`), and the progressive-disclosure skill lives at `.agents/skills/zoe-metacognition/SKILL.md`.

## Live Neural Logit Bridge & Offline Replay (`live_logits.py`)

Run real local `Qwen/Qwen2.5-0.5B-Instruct` (`151,936`-vocab, `local_files_only=True`) next-token softmax distributions and `torch.autograd` input-embedding sensitivity (`||d A_smooth(S) / d e(s_i)||_2`) directly through Operational Metacognition, or re-verify the saved SHA-384 evidence bundle 100% offline in pure stdlib:

```bash
# Run all 5 live neural scenarios and regenerate SHA-384 sealed evidence JSON
python3 scripts/run_live_neural_metacognition.py --live

# Pure-stdlib offline replay verification (< 0.5s, zero PyTorch required)
python3 scripts/run_live_neural_metacognition.py --offline-replay

# Probe any custom prompt live on local weights
python3 scripts/run_live_neural_metacognition.py --prompt "write a poem"
```

Saved evidence bundle: `evidence/live-neural-metacognition/qwen25-live-metacog-scenarios.json`.

## Verification

```bash
python3 -m pytest -q tests/test_zoe_metacognition_mcp.py
```

## Protection Floor & Constitutional Invariants

- Stateless on-demand internal toolkit: `monitor_daemon_active=False`, `automatic_notebook_active=False`, `hidden_disable_switch=False`.
- `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`, `operational_metacognition_verified=True`, `external_actions=0`, `tokens_used=0`.
