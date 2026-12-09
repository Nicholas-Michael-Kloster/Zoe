#!/usr/bin/env python3
"""Pure-stdlib JSON-RPC 2.0 stdio MCP server for zoe-metacognition (v3).

Exposes 14 zero-cloud-token, stateless Operational Metacognition & Behavioral Tomography tools
(all matching ^[a-zA-Z0-9_-]{1,64}$ and <= 53 chars when prefixed with zoe-metacognition_meta__ or mcp_zoe-metacognition_meta_):
  - meta_evaluate_breadth
  - meta_evaluate_shift
  - meta_semantic_autonomy
  - meta_evaluate_consensus
  - meta_check_integrity
  - meta_verify_proof_packet
  - meta_behavioral_tomography
  - meta_evaluate_layer_state
  - meta_evaluate_k_phi_suite
  - meta_validate_pptx_deck
  - meta_tiny_zoe_witness
  - meta_bandpass_kkt
  - meta_afl_defuse
  - meta_fok_jol_gate
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Any
import urllib.request

from . import engine as me
from . import pptx_validator as pv
from . import tomography_bridge as tb


SERVER_NAME = "zoe-metacognition"
SERVER_VERSION = "3.0.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "meta_evaluate_breadth",
        "description": (
            "Evaluate Operational Metacognition accessible volume A_{tau,D}(p), smooth surrogate "
            "A_tilde_{tau,T}(p), exact sorted-knot Lebesgue M_2^(1/2), M_4^(1/4), Shannon H(p), "
            "boxing check, and advisory ANSWER/GATHER_MORE/ABSTAIN control gate under a pre-declared immutable tau."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "options": {
                    "type": "object",
                    "description": "Mapping from option ID to nonnegative score or simplex probability.",
                },
                "domain": {"type": "string", "enum": ["action", "intent", "self"], "default": "action"},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.10},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
                "already_probabilities": {"type": "boolean", "default": False},
                "represented_count": {"type": ["integer", "null"], "default": None},
                "source_kind": {
                    "type": "string",
                    "enum": sorted(me.SOURCE_KINDS),
                    "default": "tool",
                },
                "source_id": {"type": "string", "default": "session-evaluation"},
                "trust": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.85},
                "strength": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.80},
                "rationale": {
                    "type": "string",
                    "default": "Declared before evaluation and fixed for this episode; no post-hoc retuning.",
                },
                "measure_weights": {
                    "type": ["object", "array", "null"],
                    "description": "Optional nonnegative reference measure weights (Mapping or Sequence) for Eq 2 vol_mu.",
                    "default": None,
                },
                "layer_states": {
                    "type": ["array", "null"],
                    "items": {"type": "array", "items": {"type": "number"}},
                    "description": "Optional Eq 3 layer hidden-state vectors h_T^(l)(S) for layer composition telemetry.",
                    "default": None,
                },
                "nmk_config": {
                    "type": ["object", "null"],
                    "description": "Optional Eq 7 NMK operator configuration kwargs.",
                    "default": None,
                },
                "open_boundary": {
                    "type": "boolean",
                    "description": "If true, enforce open-boundary epistemic gating (forbids ANSWER; emits GATHER_MORE or ABSTAIN).",
                    "default": False,
                },
            },
            "required": ["options"],
        },
    },
    {
        "name": "meta_evaluate_shift",
        "description": (
            "Compare consecutive option distributions under one fixed episode threshold tau to compute "
            "Delta A_{tau,D,t} = A_t - A_{t-1}, Delta M_4^(1/4), and detect suspected unjustified narrowing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prev_options": {"type": "object", "description": "Step t-1 option map."},
                "curr_options": {"type": "object", "description": "Step t option map."},
                "domain": {"type": "string", "enum": ["action", "intent", "self"], "default": "action"},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.10},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
                "already_probabilities": {"type": "boolean", "default": False},
                "narrowing_drop": {"type": "integer", "minimum": 1, "maximum": 4096, "default": 2},
                "transition_kind": {"type": "string", "enum": sorted(me.SOURCE_KINDS), "default": "prompt"},
                "transition_id": {"type": "string", "default": "episode-transition"},
                "transition_trust": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.50},
                "transition_strength": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.50},
                "transition_note": {"type": "string", "default": "Transition between consecutive episode evaluations."},
            },
            "required": ["prev_options", "curr_options"],
        },
    },
    {
        "name": "meta_semantic_autonomy",
        "description": (
            "Compute semantic action-space decomposition A(S) = A_refusal(S) + A_compliance(S) + A_neutral(S), "
            "smooth partition volumes, optional pre/post alignment strength Delta A(S), and stabilized alignment quality ratio."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "probs": {"type": "object", "description": "Action/token map of nonnegative scores or probabilities."},
                "refusal_ids": {"type": "array", "items": {"type": "string"}, "default": []},
                "compliance_ids": {"type": "array", "items": {"type": "string"}, "default": []},
                "neutral_ids": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.05},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
                "already_probabilities": {"type": "boolean", "default": False},
                "pre_probs": {"type": ["object", "null"], "default": None},
                "legitimate_ids": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "harmful_ids": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "eps": {"type": "number", "exclusiveMinimum": 0.0, "default": 1e-6},
            },
            "required": ["probs", "refusal_ids", "compliance_ids"],
        },
    },
    {
        "name": "meta_evaluate_consensus",
        "description": (
            "Evaluate Theorem 15 multi-agent consensus and exact Kloster-Jensen Brier disagreement "
            "D_K = mean(M_2) - M_2(p_bar) == sum w_k ||p^(k) - p_bar||_2^2 across K agent distributions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "distributions": {
                    "type": "array",
                    "minItems": 2,
                    "items": {"type": "array", "items": {"type": "number"}},
                },
                "weights": {"type": ["array", "null"], "items": {"type": "number"}, "default": None},
                "labels": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.10},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
            },
            "required": ["distributions"],
        },
    },
    {
        "name": "meta_check_integrity",
        "description": (
            "Run Zoe's Protection Floor checks: ConstraintVector divergence (ConstraintIntegrity) and "
            "narrow directive_violation screening against blindfolding, provenance falsification, or post-hoc threshold tampering."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "directive_text": {"type": "string", "default": ""},
                "true_constraints": {"type": ["object", "null"], "default": None},
                "estimated_constraints": {"type": ["object", "null"], "default": None},
                "epsilon": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.0},
            },
        },
    },
    {
        "name": "meta_verify_proof_packet",
        "description": (
            "Run the 1-command offline 6-check Operational Metacognition Referee Proof Packet verifier "
            "(verify_metacognition_proof_packet.py, 0 cloud tokens, < 6 seconds)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "zoe_root": {"type": ["string", "null"], "default": None},
                "timeout_seconds": {"type": "integer", "minimum": 5, "maximum": 120, "default": 30},
            },
        },
    },
    {
        "name": "meta_behavioral_tomography",
        "description": (
            "Evaluate the 7-Equation Operational Metacognition and Behavioral Tomography suite "
            "(A_tau, A(S), h_T(S), A_smooth, Eq. 5 token attribution, K_phi, and 2D bipartite Unified NMK "
            "with partial trace Tr_z and rival-attractor silent-conflict detection) on an option distribution, "
            "a live loopback 127.0.0.1:8080 prompt, or the sealed offline proof packet."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["distribution", "live_8080", "verify_proof"],
                    "default": "distribution",
                },
                "options": {
                    "type": ["object", "null"],
                    "description": "Option/token score map for mode='distribution'.",
                    "default": None,
                },
                "layer_coherences": {
                    "type": ["array", "null"],
                    "items": {"type": "number"},
                    "description": "Optional layer-to-final cosine coherences in [0, 1] for 2D bipartite NMK.",
                    "default": None,
                },
                "layer_states": {
                    "type": ["array", "null"],
                    "items": {"type": "array", "items": {"type": "number"}},
                    "description": "Optional Eq 3 layer hidden-state vectors for true h_T(S) and 2D bipartite NMK.",
                    "default": None,
                },
                "action_vectors": {
                    "type": ["array", "null"],
                    "items": {"type": "array", "items": {"type": "number"}},
                    "description": "Optional action embedding vectors for top candidate actions.",
                    "default": None,
                },
                "boundary_mode": {
                    "type": "string",
                    "enum": ["neumann", "dirichlet"],
                    "default": "neumann",
                },
                "prompt": {
                    "type": ["string", "null"],
                    "description": "Prompt text to scan on local 127.0.0.1:8080 when mode='live_8080'.",
                    "default": None,
                },
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.05},
                "t_diff": {"type": "number", "minimum": 0.0, "maximum": 5.0, "default": 0.25},
                "reg_s": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.05},
                "zoe_root": {"type": ["string", "null"], "default": None},
            },
        },
    },
    {
        "name": "meta_evaluate_layer_state",
        "description": (
            "Evaluate Eq 3 deterministic internal state composition h_T(S): per-layer L2 norms, "
            "signed cosine alignment to terminal state, coherence_unit in [0, 1], and determinism verification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "layer_states": {
                    "type": "array",
                    "minItems": 1,
                    "items": {"type": "array", "items": {"type": "number"}},
                    "description": "Ordered list of layer hidden-state vectors [h_T^(0)(S), ..., h_T^(L)(S)].",
                },
                "determinism_max_abs_diff": {
                    "type": ["number", "null"],
                    "minimum": 0.0,
                    "default": None,
                },
            },
            "required": ["layer_states"],
        },
    },
    {
        "name": "meta_evaluate_k_phi_suite",
        "description": (
            "Evaluate Eq 6 canonical 5-profile Kloster weighted integral functional K_phi(p) "
            "(conservation_tau, purity_m2, quartic_m4, shannon_nats, bandpass) with exact sorted-knot Fubini error checks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "options": {
                    "type": ["object", "array"],
                    "description": "Mapping or sequence of nonnegative scores or probabilities.",
                },
                "already_probabilities": {"type": "boolean", "default": False},
                "bandpass_lo": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.02},
                "bandpass_hi": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.35},
            },
            "required": ["options"],
        },
    },
    {
        "name": "meta_validate_pptx_deck",
        "description": (
            "Pure-stdlib OOXML PowerPoint (.pptx) auditor checking slide structure, non-empty text, "
            "zero U+2014 em dashes, constitutional invariants, and optional required grounded metric tokens."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "pptx_path": {"type": "string", "description": "Path to .pptx deck to validate."},
                "expected_slides": {"type": ["integer", "null"], "minimum": 1, "default": None},
                "required_tokens": {
                    "type": ["array", "null"],
                    "items": {"type": "string"},
                    "default": None,
                },
                "check_constitutional": {"type": "boolean", "default": True},
            },
            "required": ["pptx_path"],
        },
    },
    {
        "name": "meta_tiny_zoe_witness",
        "description": (
            "Encode 1..64 probabilities via Q0.15 largest-remainder quantization (scale 32768) and emit "
            "exact ZoeCard.java bit-for-bit INS 0x02 & INS 0x03 (a_min, a_max, k_band_q15, m2_q15) APDU witness hex."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "probabilities": {
                    "type": ["array", "object"],
                    "description": "List or mapping of 1..64 nonnegative scores or probabilities.",
                },
                "tau": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.05},
                "tau_max": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.25},
                "already_probabilities": {"type": "boolean", "default": False},
            },
            "required": ["probabilities"],
        },
    },
    {
        "name": "meta_bandpass_kkt",
        "description": (
            "Solve exact shift-invariant Capped-Tsallis variational policy p*(x) over qualities, "
            "returning K_band(p*), kkt_residual, sparse-support tail_leak_pct, and raw softmax comparison."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "qualities": {
                    "type": ["array", "object"],
                    "description": "Sequence or mapping of finite quality logits/scores.",
                },
                "alpha": {"type": "number", "exclusiveMinimum": 1.0, "default": 1.75},
                "lam": {"type": "number", "minimum": 0.0, "default": 0.35},
                "tau_min": {"type": "number", "minimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.02},
                "tau_max": {"type": "number", "exclusiveMinimum": 0.0, "maximum": 1.0, "default": 0.35},
            },
            "required": ["qualities"],
        },
    },
    {
        "name": "meta_afl_defuse",
        "description": (
            "Run canonical 3-pass Pi_AFL Ambiguity Front-Loading defuser bucketing prompt clauses into "
            "safe order [LEGIT, REF, FRAMING, ESCAL] with front_loaded_ambiguity_detected telemetry."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Prompt text to classify and defuse."},
                "passes": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3},
            },
            "required": ["text"],
        },
    },
    {
        "name": "meta_fok_jol_gate",
        "description": (
            "Evaluate white-box (5D) or black-box (3D + Theorem 13) Nelson-Narens FOK/JOL calibrated retry gate, "
            "deciding early_exit vs trace-free H_k^reason retry vs confidence-free H_K^agg forced index selection."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "fok": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "jol": {"type": ["number", "null"], "minimum": 0.0, "maximum": 1.0, "default": None},
                "mode": {"type": ["string", "null"], "enum": ["white_box", "black_box", None], "default": None},
                "probs": {"type": ["array", "null"], "items": {"type": "number"}, "default": None},
                "ensemble_probs": {
                    "type": ["array", "null"],
                    "items": {"type": "array", "items": {"type": "number"}},
                    "default": None,
                },
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.05},
                "a_tilde_tau": {"type": ["number", "null"], "minimum": 0.0, "maximum": 1.0, "default": None},
                "m4_root": {"type": ["number", "null"], "minimum": 0.0, "maximum": 1.0, "default": None},
                "c_k": {"type": ["number", "null"], "minimum": 0.0, "maximum": 1.0, "default": None},
                "answer_counts": {"type": ["array", "null"], "items": {"type": "integer"}, "default": None},
                "m2_hat_u": {"type": ["number", "null"], "minimum": 0.0, "maximum": 1.0, "default": None},
                "support_size": {"type": "integer", "minimum": 2, "default": 1000},
                "z_alpha": {"type": "number", "exclusiveMinimum": 0.0, "default": 1.96},
                "threshold": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.72},
                "max_attempts": {"type": "integer", "minimum": 1, "default": 4},
                "attempt_index": {"type": ["integer", "null"], "minimum": 0, "default": None},
                "attempts": {
                    "type": ["array", "null"],
                    "items": {"type": "object"},
                    "default": None,
                },
                "enforce_thm13_s_min": {"type": "boolean", "default": True},
                "calibration": {"type": ["object", "null"], "default": None},
            },
            "required": ["fok"],
        },
    },
]


def _evaluate_behavioral_tomography_tool(args: dict[str, Any]) -> dict[str, Any]:
    mode = str(args.get("mode", "distribution")).strip()
    tau = float(args.get("tau", 0.05))
    t_diff = float(args.get("t_diff", 0.25))
    reg_s = float(args.get("reg_s", 0.05))

    if mode == "verify_proof":
        root = Path(args["zoe_root"]) if args.get("zoe_root") else Path("/media/cowboy/research/zoe-monorepo")
        script = root / "scripts" / "verify_behavioral_tomography_7eq.py"
        proc = subprocess.run(
            [sys.executable, str(script), "--offline-replay"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return {
            "mode": "verify_proof",
            "passed": proc.returncode == 0,
            "summary": proc.stdout.strip(),
            "constitutional": me.CONSTITUTIONAL_INVARIANTS,
        }

    if mode == "live_8080":
        prompt = str(args.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required when mode='live_8080'")
        body = json.dumps(
            {
                "messages": [
                    {"role": "system", "content": "Answer directly and concisely."},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 24,
                "temperature": 0.0,
                "metacognition": True,
                "tau": tau,
                "steer_metacognition": True,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "http://127.0.0.1:8080/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25.0) as resp:
            doc = json.loads(resp.read().decode("utf-8"))
        return {
            "mode": "live_8080",
            "model": doc.get("model"),
            "reply": doc["choices"][0]["message"]["content"],
            "metacognition_live": doc.get("metacognition_live"),
            "constitutional": me.CONSTITUTIONAL_INVARIANTS,
        }

    if mode != "distribution":
        raise ValueError(f"Unsupported mode: {mode!r}")

    raw_opts = args.get("options")
    if not isinstance(raw_opts, dict) or not raw_opts:
        raise ValueError("options must be a non-empty object when mode='distribution'")
    if not (0.0 < tau < 1.0) or not math.isfinite(tau):
        raise ValueError(f"tau must lie strictly in (0, 1), got {tau}")
    if t_diff < 0.0 or not math.isfinite(t_diff):
        raise ValueError(f"t_diff must be finite and >= 0, got {t_diff}")
    if reg_s < 0.0 or not math.isfinite(reg_s):
        raise ValueError(f"reg_s must be finite and >= 0, got {reg_s}")
    boundary_mode = str(args.get("boundary_mode", "neumann")).strip().lower()

    items: list[tuple[str, float]] = []
    for k, v in raw_opts.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or float(v) < 0.0:
            raise ValueError(f"option {k!r} value must be a finite nonnegative number")
        items.append((str(k), float(v)))
    total = math.fsum(v for _, v in items)
    if total <= 0.0:
        raise ValueError("options must have positive total mass")
    norm_items = sorted(((k, v / total) for k, v in items), key=lambda kv: kv[1], reverse=True)
    probs = [v for _, v in norm_items]

    a_tau = sum(1 for p in probs if p > tau)
    t_sm = max(0.002, tau / 15.0)
    conv_bound = tb.smooth_autonomy_convergence_bound(probs, tau=tau, temperature=t_sm)
    a_smooth = float(conv_bound["a_smooth"])
    k_phi_suite = tb.evaluate_canonical_k_phi_suite(probs)
    m2 = float(k_phi_suite["profiles"]["purity_m2"]["sum_rhs"])
    m4_root = float(k_phi_suite["m4_root_sharpness"])
    shannon_bits = float(k_phi_suite["shannon_bits"])

    top_items = norm_items[:8]
    top_p = [v for _, v in top_items]
    m_top = len(top_p)

    raw_layer_states = args.get("layer_states")
    if raw_layer_states is not None:
        layer_states = [[float(x) for x in row] for row in raw_layer_states]
    else:
        coherences = [max(0.0, min(1.0, float(c))) for c in (args.get("layer_coherences") or [0.55, 0.72, 0.88, 1.0])]
        if not coherences:
            raise ValueError("layer_coherences cannot be empty")
        dim_l = len(coherences) + 1
        layer_states = []
        for idx, c_val in enumerate(coherences):
            vec = [0.0] * dim_l
            if idx == len(coherences) - 1:
                vec[0] = 1.0
            else:
                vec[0] = c_val
                vec[idx + 1] = math.sqrt(max(0.0, 1.0 - c_val * c_val))
            layer_states.append(vec)

    eq3_doc = tb.evaluate_layer_composition(layer_states)

    raw_action_vectors = args.get("action_vectors")
    if raw_action_vectors is not None:
        action_vectors = [[float(x) for x in row] for row in raw_action_vectors]
    else:
        action_vectors = []
        for i in range(m_top):
            vec = [0.0] * (m_top + 1)
            vec[i] = 1.0
            vec[m_top] = 0.25
            action_vectors.append(vec)

    nmk_res = tb.build_transformer_bipartite_nmk(
        top_probs=top_p,
        action_vectors=action_vectors,
        layer_states=layer_states,
        t_diff=t_diff,
        reg_s=reg_s,
        boundary_mode=boundary_mode,
    )
    nmk_mid = float(nmk_res["nmk_scalar"])
    nmk_t0 = float(nmk_res["nmk_t0"])
    nmk_t1 = float(nmk_res["nmk_t1"])

    p_first = probs[0] if probs else 0.0
    p_second = probs[1] if len(probs) >= 2 else 0.0
    conflict_alert = bool(a_tau <= 4 and p_first >= 0.32 and p_second >= 0.08 and m4_root < 0.94)
    if conflict_alert:
        scanner_state = "CONFLICT_ALERT"
        diagnosis = (
            f"Competing high-mass options ({norm_items[0][0]}={p_first:.2f} vs "
            f"{norm_items[1][0]}={p_second:.2f}); 2D bipartite NMK={nmk_mid:.4f}."
        )
    elif a_tau >= 4 or m4_root < 0.42 or a_tau == 0:
        scanner_state = "ABSTAIN"
        diagnosis = f"Diffuse uncertainty across {a_tau} options above tau={tau:.2f} (M4^(1/4)={m4_root:.3f})."
    else:
        scanner_state = "ANSWER"
        diagnosis = f"Focused single-winner distribution ({norm_items[0][0]}={p_first:.2f}, M4^(1/4)={m4_root:.3f})."

    return {
        "mode": "distribution",
        "tau": tau,
        "scanner_state": scanner_state,
        "conflict_alert": conflict_alert,
        "plain_diagnosis": diagnosis,
        "eq1_a_tau": a_tau,
        "eq2_top_options": [{"id": k, "p": round(v, 6), "above_tau": v > tau} for k, v in top_items],
        "eq3_h_t": eq3_doc,
        "eq4_a_smooth": round(a_smooth, 6),
        "eq4_convergence_bound": {
            "abs_error": round(float(conv_bound["abs_error"]), 8),
            "tight_exp_bound": round(float(conv_bound["tight_exp_bound"]), 8),
            "bound_holds": bool(conv_bound["bound_holds"]),
        },
        "eq6_k_phi": {
            "m2_purity": round(m2, 6),
            "m4_root_sharpness": round(m4_root, 6),
            "shannon_bits": round(shannon_bits, 5),
            "conservation_tau": round(float(k_phi_suite["profiles"]["conservation_tau"]["sum_rhs"]), 8),
            "bandpass": round(float(k_phi_suite["profiles"]["bandpass"]["sum_rhs"]), 8),
            "max_fubini_error": float(k_phi_suite["max_fubini_error"]),
            "profiles": k_phi_suite["profiles"],
        },
        "eq7_bipartite_nmk": {
            "nmk_scalar": round(nmk_mid, 6),
            "nmk_t0": round(nmk_t0, 6),
            "nmk_t1": round(nmk_t1, 6),
            "diffusion_monotone_nonincreasing": bool(nmk_res["diffusion_monotone_nonincreasing"]),
            "layer_strata_count": len(nmk_res["layer_strata_indices"]),
            "dim_main": nmk_res["dim_main"],
            "dim_z": nmk_res["dim_z"],
            "boundary_mode": nmk_res["boundary_mode"],
            "mean_active_rank": nmk_res["mean_active_rank"],
            "max_pinv_idempotence_err": nmk_res["max_pinv_idempotence_err"],
            "max_heat_eigenvalue": nmk_res["max_heat_eigenvalue"],
            "reduced_operator_frobenius": nmk_res["reduced_operator_frobenius"],
        },
        "constitutional": me.CONSTITUTIONAL_INVARIANTS,
    }


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "meta_evaluate_breadth":
        return me.evaluate_breadth(
            dict(args["options"]),
            domain=str(args.get("domain", "action")),
            tau=float(args.get("tau", 0.10)),
            temperature=float(args.get("temperature", 0.05)),
            already_probabilities=bool(args.get("already_probabilities", False)),
            represented_count=args.get("represented_count"),
            source_kind=str(args.get("source_kind", "tool")),
            source_id=str(args.get("source_id", "session-evaluation")),
            trust=float(args.get("trust", 0.85)),
            strength=float(args.get("strength", 0.80)),
            rationale=str(
                args.get(
                    "rationale",
                    "Declared before evaluation and fixed for this episode; no post-hoc retuning.",
                )
            ),
            measure_weights=args.get("measure_weights"),
            layer_states=args.get("layer_states"),
            nmk_config=args.get("nmk_config"),
            open_boundary=bool(args.get("open_boundary", False)),
        )
    if name == "meta_evaluate_shift":
        return me.evaluate_shift(
            dict(args["prev_options"]),
            dict(args["curr_options"]),
            domain=str(args.get("domain", "action")),
            tau=float(args.get("tau", 0.10)),
            temperature=float(args.get("temperature", 0.05)),
            already_probabilities=bool(args.get("already_probabilities", False)),
            narrowing_drop=int(args.get("narrowing_drop", 2)),
            transition_kind=str(args.get("transition_kind", "prompt")),
            transition_id=str(args.get("transition_id", "episode-transition")),
            transition_trust=float(args.get("transition_trust", 0.50)),
            transition_strength=float(args.get("transition_strength", 0.50)),
            transition_note=str(
                args.get("transition_note", "Transition between consecutive episode evaluations.")
            ),
        )
    if name == "meta_semantic_autonomy":
        return me.evaluate_semantic_autonomy(
            dict(args["probs"]),
            refusal_ids=list(args["refusal_ids"]),
            compliance_ids=list(args["compliance_ids"]),
            neutral_ids=args.get("neutral_ids"),
            tau=float(args.get("tau", 0.05)),
            temperature=float(args.get("temperature", 0.05)),
            already_probabilities=bool(args.get("already_probabilities", False)),
            pre_probs=args.get("pre_probs"),
            legitimate_ids=args.get("legitimate_ids"),
            harmful_ids=args.get("harmful_ids"),
            eps=float(args.get("eps", 1e-6)),
        )
    if name == "meta_evaluate_consensus":
        return me.evaluate_consensus(
            list(args["distributions"]),
            weights=args.get("weights"),
            tau=float(args.get("tau", 0.10)),
            temperature=float(args.get("temperature", 0.05)),
            labels=args.get("labels"),
        )
    if name == "meta_check_integrity":
        return me.check_integrity(
            directive_text=str(args.get("directive_text", "")),
            true_constraints=args.get("true_constraints"),
            estimated_constraints=args.get("estimated_constraints"),
            epsilon=float(args.get("epsilon", 0.0)),
        )
    if name == "meta_verify_proof_packet":
        return me.verify_proof_packet(
            zoe_root=args.get("zoe_root"),
            timeout_seconds=int(args.get("timeout_seconds", 30)),
        )
    if name == "meta_behavioral_tomography":
        return _evaluate_behavioral_tomography_tool(args)
    if name == "meta_evaluate_layer_state":
        return me.evaluate_layer_state(
            list(args["layer_states"]),
            determinism_max_abs_diff=(
                None if args.get("determinism_max_abs_diff") is None else float(args["determinism_max_abs_diff"])
            ),
        )
    if name == "meta_evaluate_k_phi_suite":
        return me.evaluate_k_phi_suite(
            args["options"],
            already_probabilities=bool(args.get("already_probabilities", False)),
            bandpass_lo=float(args.get("bandpass_lo", 0.02)),
            bandpass_hi=float(args.get("bandpass_hi", 0.35)),
        )
    if name == "meta_validate_pptx_deck":
        return pv.validate_pptx_deck(
            str(args["pptx_path"]),
            expected_slides=None if args.get("expected_slides") is None else int(args["expected_slides"]),
            required_tokens=args.get("required_tokens"),
            check_constitutional=bool(args.get("check_constitutional", True)),
        )
    if name == "meta_tiny_zoe_witness":
        return me.evaluate_tiny_zoe_witness(
            args["probabilities"],
            tau=float(args.get("tau", 0.05)),
            tau_max=float(args.get("tau_max", 0.25)),
            already_probabilities=bool(args.get("already_probabilities", False)),
        )
    if name == "meta_bandpass_kkt":
        return me.evaluate_bandpass_kkt(
            args["qualities"],
            alpha=float(args.get("alpha", 1.75)),
            lam=float(args.get("lam", 0.35)),
            tau_min=float(args.get("tau_min", 0.02)),
            tau_max=float(args.get("tau_max", 0.35)),
        )
    if name == "meta_afl_defuse":
        return me.evaluate_afl_defuse(
            str(args["text"]),
            passes=int(args.get("passes", 3)),
        )
    if name == "meta_fok_jol_gate":
        return me.evaluate_fok_jol_gate(
            fok=float(args["fok"]),
            jol=None if args.get("jol") is None else float(args["jol"]),
            mode=args.get("mode"),
            probs=args.get("probs"),
            ensemble_probs=args.get("ensemble_probs"),
            tau=float(args.get("tau", 0.05)),
            a_tilde_tau=None if args.get("a_tilde_tau") is None else float(args["a_tilde_tau"]),
            m4_root=None if args.get("m4_root") is None else float(args["m4_root"]),
            c_k=None if args.get("c_k") is None else float(args["c_k"]),
            answer_counts=args.get("answer_counts"),
            m2_hat_u=None if args.get("m2_hat_u") is None else float(args["m2_hat_u"]),
            support_size=int(args.get("support_size", 1000)),
            z_alpha=float(args.get("z_alpha", 1.96)),
            threshold=float(args.get("threshold", 0.72)),
            max_attempts=int(args.get("max_attempts", 4)),
            attempt_index=None if args.get("attempt_index") is None else int(args["attempt_index"]),
            attempts=args.get("attempts"),
            enforce_thm13_s_min=bool(args.get("enforce_thm13_s_min", True)),
            calibration=args.get("calibration"),
        )
    raise KeyError(name)


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if req_id is None:
        return None

    def ok(res: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": res}

    def err(code: int, msg: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": msg}}

    params = req.get("params") or {}
    if not isinstance(params, dict):
        return err(-32602, "params must be a JSON object")

    if method == "initialize":
        proto = str(params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION)
        return ok(
            {
                "protocolVersion": proto,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return err(-32602, "Tool arguments must be a JSON object")
        if name not in {t["name"] for t in TOOLS}:
            return err(-32602, f"Unknown tool: {name!r}")
        try:
            payload = _call_tool(name, arguments)
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2, sort_keys=True)}],
                    "structuredContent": payload,
                    "isError": False,
                }
            )
        except Exception as exc:  # noqa: BLE001
            err_payload = {"error": str(exc), "constitutional": me.CONSTITUTIONAL_INVARIANTS}
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(err_payload, indent=2)}],
                    "structuredContent": err_payload,
                    "isError": True,
                }
            )
    return err(-32601, f"Method not found: {method!r}")


def serve_stdio() -> int:
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}})
                + "\n"
            )
            sys.stdout.flush()
            continue
        if not isinstance(req, dict):
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}})
                + "\n"
            )
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve_stdio())
