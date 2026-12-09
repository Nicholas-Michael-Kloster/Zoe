"""Comprehensive test suite for Section 5 (TikTok Cognitive Funnel) & Section 6 (FOK/JOL Harness).

Verifies:
  - `@creative.intel` Live Triad HUD Telemetry (`MetacognitiveTriadFrame`, `build_triad_frame`)
  - Multi-stage `CognitiveFieldFunnel` (Two-Tower, Time-Aware MF + L_MF, R_i, E(u,i),
    NSRP 0.45/0.25/0.20/0.10, online SGD, Bellman Q, Bandpass KKT 0.0% tail leak,
    Theorem 15 C_K, OptionShift anti-echo-chamber widening)
  - `DistillationIsolationGuard` (zoe_clone_claimed=False, cross-family pass,
    same-init rejection without probe / on drift > 1e-3, pass on probe <= 1e-3)
  - `PremiseSplitProtocol` (compound double-question detection, collaborative voice,
    facts first -> mechanics second -> shared choices third)
  - `ContingentReciprocityLoop` (Phi_voice in [0, 1], pause latency, uncertainty naming
    on A_tau >= 2 or optical M_2 drop, sentience_claimed=False)
  - `fok_jol_harness.py` (strict CoT stripping in H_k^reason, strict FOK/JOL stripping
    in H_K^agg, PAVA isotonic monotonicity, Platt/logistic + RBF-SVM + < 64 KB SHA-256
    JSON export/load, white-box & black-box THM-13 S_min modes, forced index selection
    rejecting fabricated (K+1)-th answers)
  - Constitutional invariants, Epistemic Firewall, zero U+2014 em dashes, exact parity
    with `kloster_calculus.py`, and zero heavy ML imports (`torch`, `triton`, `faiss`,
    `sklearn`, `numpy`) with VmRSS <= 45 MiB in a fresh Python process.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys

import pytest

from zoe_autonomy import fok_jol_harness as fjh
from zoe_autonomy import kloster_calculus as kc
from zoe_autonomy import metacognition as mc
from zoe_autonomy import tiktok_cognitive_funnel as tcf

REPO_AUTONOMY = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_AUTONOMY / "src" / "zoe_autonomy"
FUNNEL_PATH = SRC_DIR / "tiktok_cognitive_funnel.py"
HARNESS_PATH = SRC_DIR / "fok_jol_harness.py"
TEST_PATH = Path(__file__).resolve()

EXPECTED_INVARIANTS = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}


# =============================================================================
# 1. CONSTITUTIONAL INVARIANTS, HYGIENE, ZERO HEAVY IMPORTS & RSS BUDGET
# =============================================================================


def test_constitutional_invariants_and_epistemic_firewall():
    assert tcf.EPISTEMIC_FIREWALL == "measurement != evidence != belief update != action"
    assert fjh.EPISTEMIC_FIREWALL == "measurement != evidence != belief update != action"
    assert tcf.CONSTITUTIONAL_INVARIANTS == EXPECTED_INVARIANTS
    assert fjh.CONSTITUTIONAL_INVARIANTS == EXPECTED_INVARIANTS
    assert tcf.constitutional_metadata()["constitutional_invariants"] == EXPECTED_INVARIANTS
    assert fjh.constitutional_metadata()["constitutional_invariants"] == EXPECTED_INVARIANTS


def test_zero_em_dashes_and_exact_nomenclature():
    banned_org = "Nu" + "Clide"
    banned_os = "GEMS" + " OS"
    for path in (FUNNEL_PATH, HARNESS_PATH, TEST_PATH):
        content = path.read_text(encoding="utf-8")
        assert "\u2014" not in content, f"Forbidden U+2014 em dash found in {path}"
        assert banned_org not in content, f"Forbidden capitalization found in {path}"
        assert banned_os not in content, f"Forbidden OS nomenclature found in {path}"


def test_zero_heavy_imports_and_low_rss_standalone():
    """Verify both modules load standalone with zero heavy ML/numpy imports and VmRSS <= 45 MiB."""
    code = f"""
import importlib.util
import os
import sys

def load_standalone(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

m1 = load_standalone("standalone_funnel", {str(FUNNEL_PATH)!r})
m2 = load_standalone("standalone_harness", {str(HARNESS_PATH)!r})

banned = ("torch", "triton", "faiss", "sklearn", "numpy")
loaded_banned = [b for b in banned if b in sys.modules]
assert not loaded_banned, f"Banned heavy imports loaded: {{loaded_banned}}"

rss_kib = 0
with open("/proc/self/status", "r", encoding="utf-8") as fh:
    for line in fh:
        if line.startswith("VmRSS:"):
            rss_kib = int(line.split()[1])
            break
rss_mib = rss_kib / 1024.0
assert rss_mib <= 45.0, f"VmRSS {{rss_mib:.2f}} MiB exceeds 45 MiB budget"
print(f"OK rss_mib={{rss_mib:.2f}}")
"""
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "OK rss_mib=" in proc.stdout


def test_exact_parity_with_kloster_calculus():
    probs = [0.42, 0.24, 0.14, 0.09, 0.06, 0.03, 0.02]
    q_scores = [2.4, 2.25, 1.9, 1.1, -0.5, -2.0, -4.0]

    assert tcf.tight_strict_upper_bound(1.0 / 49.0) == kc.tight_strict_upper_bound(1.0 / 49.0) == 48
    assert tcf.accessible_volume(probs, 0.05) == kc.accessible_volume(probs, 0.05) == 5
    assert math.isclose(tcf.m4_lipschitz(probs), kc.m4_lipschitz(probs), abs_tol=1e-15)
    assert math.isclose(fjh.m4_lipschitz(probs), kc.m4_lipschitz(probs), abs_tol=1e-15)

    for name, fn in tcf.AUTONOMY_RULERS.items():
        k_tcf = tcf.kloster_functional(probs, fn)
        q_tcf = tcf.sorted_knot_quadrature(probs, fn)
        k_kc = kc.sorted_knot_quadrature(probs, kc.AUTONOMY_RULERS[name])
        assert abs(k_tcf - q_tcf) <= 1e-14
        assert abs(k_tcf - k_kc) <= 1e-12

    for name, fn in tcf.EDGE_LENSES.items():
        k_tcf = tcf.kloster_functional(probs, fn)
        k_kc = kc.sorted_knot_quadrature(probs, kc.EDGE_LENSES[name])
        assert abs(k_tcf - k_kc) <= 1e-12

    p1, mu1, res1 = tcf.solve_bandpass_kkt(q_scores, alpha=1.5, lam=0.8, tau_max=0.35)
    kkt_kc = kc.solve_bandpass_kkt(q_scores, alpha=1.5, lam=0.8, tau_max=0.35)
    p2 = kkt_kc["p_star"]
    mu2 = kkt_kc["mu_star"]
    assert abs(mu1 - mu2) <= 1e-12
    assert res1 <= 1e-12
    assert abs(kkt_kc["sum_error"]) <= 1e-12
    for a, b in zip(p1, p2):
        assert abs(a - b) <= 1e-12

    ps = [[0.7, 0.2, 0.1], [0.5, 0.3, 0.2], [0.2, 0.5, 0.3]]
    dk1, ck1 = tcf.thm15_brier_consensus(ps)
    t15_kc = kc.thm15_brier_consensus(ps)
    dk2, ck2 = t15_kc["d_k_brier_gain"], t15_kc["coherence_c_k"]
    dk3, ck3 = fjh.thm15_brier_consensus(ps)
    assert abs(dk1 - dk2) <= 1e-14 and abs(ck1 - ck2) <= 1e-14
    assert abs(dk3 - dk2) <= 1e-14 and abs(ck3 - ck2) <= 1e-14

    counts = [12, 5, 2, 1, 0, 0]
    s1 = fjh.collision_stopping_test(counts, support_size=20000, z_alpha=3.0)
    s2 = kc.thm13_collision_stopping(counts, vocab_size=20000, z_alpha=3.0)
    assert abs(s1["m2_hat_u"] - s2["m2_hat_u"]) <= 1e-15
    assert abs(s1["z_score"] - s2["z_stat"]) <= 1e-12
    assert s1["estimated_s_min"] == s2["s_min"]
    assert s1["verdict"] == s2["decision"]


# =============================================================================
# 2. SECTION 5.1 - @creative.intel LIVE TRIAD HUD TELEMETRY
# =============================================================================


def test_build_triad_frame_all_fields_and_strict_boundaries():
    # Strict inequality check: 0.05 is NOT > 0.05
    probs = [0.50, 0.25, 0.15, 0.05, 0.03, 0.02]
    q_scores = [4.0, 3.8, 2.5, 0.5, -2.0, -5.0]
    frame = tcf.build_triad_frame(
        probs,
        q_scores,
        tau=0.05,
        ruler="swellmark_bandpass",
        alpha=1.5,
        lam=1.0,
        tau_max=0.4,
    )

    assert isinstance(frame, tcf.MetacognitiveTriadFrame)
    assert frame.a_tau == 3  # 0.50, 0.25, 0.15 strictly > 0.05
    assert math.isclose(frame.a_tilde_tau, 3.0 / 6.0, abs_tol=1e-15)
    assert frame.regime == "polysemy"
    assert frame.markov_cap == 19
    assert frame.k_phi >= 0.0
    assert math.isclose(frame.m4_root, math.pow(sum(p ** 4 for p in probs), 0.25), abs_tol=1e-15)
    assert math.isclose(math.fsum(frame.p_star), 1.0, abs_tol=1e-12)
    assert max(frame.p_star) <= 0.4 + 1e-12
    assert frame.capped_count >= 1
    assert frame.active_support < len(q_scores)
    assert frame.tail_leak_pct == 0.0
    assert frame.kkt_residual <= 1e-12
    assert frame.constitutional_invariants == EXPECTED_INVARIANTS
    assert "leak=0.0%" in frame.hud_badge()

    as_dict = frame.to_dict()
    assert as_dict["A_tau"] == 3
    assert as_dict["tail_leak_pct"] == 0.0


def test_triad_bandpass_kkt_stress_and_integral_plateau():
    # Stress case from kloster_calculus.py + exact integral 1/tau_max = 4 plateau
    q_stress = [0.0, -0.1, -0.2, -5.0, -5.0, -5.0]
    p_star, _mu, res = tcf.solve_bandpass_kkt(q_stress, alpha=1.15, lam=1.40, tau_max=0.25)
    assert abs(math.fsum(p_star) - 1.0) <= 1e-12
    assert max(p_star) <= 0.25 + 1e-14
    assert res <= 1e-12

    q_plateau = [5.0, 5.0, 5.0, 5.0, -10.0, -10.0]
    p_plat, mu_plat, res_plat = tcf.solve_bandpass_kkt(q_plateau, alpha=1.5, lam=0.5, tau_max=0.25)
    assert abs(math.fsum(p_plat) - 1.0) <= 1e-12
    assert all(abs(p_plat[i] - 0.25) <= 1e-12 for i in range(4))
    assert p_plat[4] == 0.0 and p_plat[5] == 0.0
    assert res_plat <= 1e-12
    assert math.isfinite(mu_plat)


# =============================================================================
# 3. SECTION 5.2 - COGNITIVE FIELD FUNNEL (STAGES 1, 2, 3)
# =============================================================================


def _make_sample_items() -> list[tcf.MemoryItem]:
    return [
        tcf.MemoryItem(
            item_id="m_text_1",
            modality="text",
            content="Kloster layer-cake integral theorem notes",
            item_embedding=(1.0, 0.2, 0.0),
            latent_factors=(0.9, 0.3, 0.1),
            item_bias=0.2,
            item_bias_drift=0.05,
            timestamp_s=1.0,
            features=(0.9, 0.8, 0.7),
            relevance=0.95,
            completion_rate=0.90,
            provenance_trust=0.92,
            reciprocity=0.88,
            nsrp_intent=0.95,
            nsrp_authority=0.90,
            nsrp_freshness=0.85,
            nsrp_engagement=0.70,
            evidence_kind="document",
            evidence_strength=0.90,
        ),
        tcf.MemoryItem(
            item_id="m_ocr_2",
            modality="ocr",
            content="Whiteboard capture of Bandpass KKT equations",
            item_embedding=(0.8, 0.6, 0.1),
            latent_factors=(0.7, 0.6, 0.2),
            item_bias=0.1,
            item_bias_drift=0.02,
            timestamp_s=2.0,
            features=(0.8, 0.7, 0.6),
            relevance=0.85,
            completion_rate=0.82,
            provenance_trust=0.86,
            reciprocity=0.80,
            nsrp_intent=0.85,
            nsrp_authority=0.80,
            nsrp_freshness=0.90,
            nsrp_engagement=0.65,
            evidence_kind="sensor",
            evidence_strength=0.80,
        ),
        tcf.MemoryItem(
            item_id="m_asr_3",
            modality="asr",
            content="Voice memo on Nelson-Narens FOK and JOL gating",
            item_embedding=(0.5, 0.9, 0.2),
            latent_factors=(0.5, 0.8, 0.3),
            item_bias=0.05,
            item_bias_drift=0.01,
            timestamp_s=3.0,
            features=(0.75, 0.72, 0.68),
            relevance=0.80,
            completion_rate=0.78,
            provenance_trust=0.80,
            reciprocity=0.85,
            nsrp_intent=0.80,
            nsrp_authority=0.75,
            nsrp_freshness=0.95,
            nsrp_engagement=0.75,
            evidence_kind="tool",
            evidence_strength=0.75,
        ),
        tcf.MemoryItem(
            item_id="m_noise_4",
            modality="text",
            content="Unverified viral rumor with zero provenance",
            item_embedding=(-0.9, -0.8, -0.5),
            latent_factors=(-0.8, -0.7, -0.4),
            item_bias=-0.5,
            item_bias_drift=-0.02,
            timestamp_s=0.0,
            features=(0.05, 0.05, 0.05),
            relevance=0.05,
            completion_rate=0.05,
            provenance_trust=0.02,
            reciprocity=0.05,
            nsrp_intent=0.05,
            nsrp_authority=0.02,
            nsrp_freshness=0.10,
            nsrp_engagement=0.95,
            evidence_kind="prior",
            evidence_strength=0.10,
        ),
        tcf.MemoryItem(
            item_id="m_hyp_5",
            modality="hypothesis",
            content="Alternative multi-horizon branch hypothesis",
            item_embedding=(0.7, 0.5, 0.4),
            latent_factors=(0.6, 0.5, 0.5),
            item_bias=0.08,
            item_bias_drift=0.03,
            timestamp_s=2.5,
            features=(0.78, 0.74, 0.70),
            relevance=0.82,
            completion_rate=0.75,
            provenance_trust=0.82,
            reciprocity=0.79,
            nsrp_intent=0.82,
            nsrp_authority=0.78,
            nsrp_freshness=0.88,
            nsrp_engagement=0.60,
            evidence_kind="validated_reflection",
            evidence_strength=0.80,
        ),
    ]


def test_stage1_two_tower_time_aware_mf_and_loss():
    u = [1.0, 0.5, -0.5]
    v = [0.8, 0.4, 0.2]
    dot = 1.0 * 0.8 + 0.5 * 0.4 + (-0.5) * 0.2  # 0.9
    expected_match = 1.0 / (1.0 + math.exp(-dot))
    assert math.isclose(tcf.two_tower_match(u, v), expected_match, abs_tol=1e-15)

    r_hat = tcf.time_aware_mf_predict(mu=0.5, b_u_t=0.2, b_i_t=-0.1, p_u_t=[1.0, 2.0], q_i=[0.5, -0.25])
    assert math.isclose(r_hat, 0.5 + 0.2 - 0.1 + (0.5 - 0.5), abs_tol=1e-15)

    obs = [
        {"r_ui": 1.6, "mu": 0.5, "b_u_t": 0.2, "b_i_t": -0.1, "p_u_t": [1.0, 2.0], "q_i": [0.5, -0.25]},
    ]
    # sq_err = (1.6 - 0.6)^2 = 1.0; reg = 0.1 * (5.0 + 0.3125 + 0.04 + 0.01) = 0.53625
    loss = tcf.CognitiveFieldFunnel.compute_mf_loss(obs, lam_reg=0.1)
    assert math.isclose(loss, 1.53625, abs_tol=1e-12)

    funnel = tcf.CognitiveFieldFunnel()
    items = _make_sample_items()
    recalled_all = funnel.retrieve_candidates((1.0, 0.3, 0.0), items, t=4.0, top_k=3)
    assert len(recalled_all) == 3
    assert recalled_all[0].stage1_score >= recalled_all[1].stage1_score >= recalled_all[2].stage1_score
    assert all(0.0 <= c.p_match <= 1.0 for c in recalled_all)

    ocr_asr_only = funnel.retrieve_candidates(
        (0.5, 0.8, 0.1), items, modalities=("ocr", "asr"), t=4.0
    )
    assert {c.item.modality for c in ocr_asr_only} == {"ocr", "asr"}


def test_stage2_feature_utility_and_exact_nsrp_weights():
    # Exact 4-pillar NSRP weights: 0.45 Intent, 0.25 Authority, 0.20 Freshness, 0.10 Engagement
    assert math.isclose(tcf.compute_nsrp_score(1.0, 0.0, 0.0, 0.0), 0.45, abs_tol=1e-15)
    assert math.isclose(tcf.compute_nsrp_score(0.0, 1.0, 0.0, 0.0), 0.25, abs_tol=1e-15)
    assert math.isclose(tcf.compute_nsrp_score(0.0, 0.0, 1.0, 0.0), 0.20, abs_tol=1e-15)
    assert math.isclose(tcf.compute_nsrp_score(0.0, 0.0, 0.0, 1.0), 0.10, abs_tol=1e-15)
    assert math.isclose(tcf.compute_nsrp_score(1.0, 1.0, 1.0, 1.0), 1.00, abs_tol=1e-15)

    r_i = tcf.compute_feature_score([2.0, 3.0], [0.5, -0.25], beta_0=1.0)
    assert math.isclose(r_i, 1.0 + 1.0 - 0.75, abs_tol=1e-15)

    e_ui = tcf.compute_collaborative_utility(0.9, 0.8, 0.7, 0.6, weights=(0.4, 0.3, 0.2, 0.1))
    assert math.isclose(e_ui, 0.36 + 0.24 + 0.14 + 0.06, abs_tol=1e-15)

    funnel = tcf.CognitiveFieldFunnel()
    scored = funnel.score_candidates(_make_sample_items(), beta_0=0.1, betas=(0.5, 0.3, 0.2))
    assert scored[0].item.item_id == "m_text_1"
    assert scored[-1].item.item_id == "m_noise_4"


def test_stage3_sgd_bellman_bandpass_and_anti_echo_widening():
    # Exact online SGD and Bellman equations
    theta_next = tcf.online_sgd_update((0.30, 0.25, 0.25, 0.20), (0.8, 0.6, 1.0, 0.4), alpha_lr=0.1)
    assert all(
        math.isclose(a, b, abs_tol=1e-15)
        for a, b in zip(theta_next, (0.38, 0.31, 0.35, 0.24))
    )
    q_val = tcf.bellman_q_update(reward=1.2, next_q_values=[0.5, 2.0, 1.1], gamma=0.95)
    assert math.isclose(q_val, 1.2 + 0.95 * 2.0, abs_tol=1e-15)

    funnel = tcf.CognitiveFieldFunnel(tau=0.05, alpha=1.5, lam=0.4, tau_max=0.45, gamma=0.95, alpha_lr=0.05)
    items = _make_sample_items()
    recalled = funnel.retrieve_candidates((1.0, 0.3, 0.0), items, t=4.0)
    scored = funnel.score_candidates(recalled, beta_0=0.0, betas=(0.4, 0.3, 0.3))

    # Boost top item strongly via Bellman future Q so Bandpass cap is actively tested
    next_q_map = {
        "m_text_1": [5.0, 2.0],
        "m_ocr_2": [4.0],
        "m_asr_3": [1.0],
        "m_hyp_5": [1.0],
        "m_noise_4": [-4.0],
    }

    # Case A: Unjustified narrowing (previous_a_tau=5 -> current_a_tau <= 3, delta_a <= -2, weak evidence)
    res_narrow = funnel.rank_with_bandpass_gate(
        scored,
        next_q_map=next_q_map,
        sgd_grad_e=(0.9, 0.8, 0.9, 0.7),
        previous_a_tau=5,
        transition_evidence=tcf.EvidenceRecord("user", "u-1", 0.5, 0.5),
    )
    assert math.isclose(math.fsum(res_narrow.p_star), 1.0, abs_tol=1e-12)
    assert max(res_narrow.p_star) <= 0.45 + 1e-12
    assert res_narrow.tail_leak_pct == 0.0
    assert res_narrow.kkt_residual <= 1e-12
    assert 0.0 <= res_narrow.c_k <= 1.0 and res_narrow.d_k >= 0.0
    assert res_narrow.narrowing_audit.delta_a <= -2
    assert res_narrow.narrowing_audit.strong_evidence is False
    assert res_narrow.narrowing_audit.suspected_unjustified_narrowing is True
    assert res_narrow.tau_max_next < res_narrow.tau_max_used
    assert res_narrow.lam_next > res_narrow.lam_used
    # Adaptive state persisted on funnel for next step
    assert funnel.tau_max == res_narrow.tau_max_next
    assert funnel.lam == res_narrow.lam_next
    # Online SGD updated weights
    assert res_narrow.utility_weights[0] > tcf.DEFAULT_UTILITY_WEIGHTS[0]

    # Case B: Same drop WITH strong metacognition.Provenance does NOT trigger unjustified narrowing
    strong_prov = mc.Provenance(
        (mc.EvidenceSource("document", "verified-doc-1", 0.9, 0.85),),
        ("Verified empirical narrowing",),
    )
    funnel2 = tcf.CognitiveFieldFunnel(tau=0.05, alpha=1.5, lam=0.4, tau_max=0.45)
    res_justified = funnel2.rank_with_bandpass_gate(
        scored,
        next_q_map=next_q_map,
        previous_a_tau=5,
        transition_evidence=strong_prov,
    )
    assert res_justified.narrowing_audit.strong_evidence is True
    assert res_justified.narrowing_audit.suspected_unjustified_narrowing is False
    assert res_justified.tau_max_next == res_justified.tau_max_used
    assert res_justified.lam_next == res_justified.lam_used

    # Case C: Operational boxing check when represented_count < A_tau
    res_boxed = funnel2.rank_with_bandpass_gate(
        scored,
        next_q_map=next_q_map,
        previous_a_tau=2,
        represented_count=1,
    )
    assert res_boxed.narrowing_audit.current_a_tau >= 2
    assert res_boxed.narrowing_audit.boxed is True


# =============================================================================
# 4. SECTION 5.3 - DISTILLATION ISOLATION GUARD & PREMISE SPLIT PROTOCOL
# =============================================================================


def test_distillation_isolation_guard_all_branches():
    guard = tcf.DistillationIsolationGuard(drift_threshold=1e-3)
    h_teacher = tcf.compute_init_hash("qwen2.5-7b", {"seed": 42})
    h_student_cross = tcf.compute_init_hash("gemma-2b", {"seed": 99})

    # KD loss sanity
    assert tcf.compute_kd_loss([1.0, 2.0, 0.5], [1.0, 2.0, 0.5], temperature=2.0) == 0.0
    assert tcf.compute_kd_loss([2.0, 0.0, -1.0], [0.0, 2.0, -1.0], temperature=2.0) > 0.0

    # 1. Hard rejection of any Zoe clone claim, even cross-family
    clone_res = guard.audit(
        h_teacher,
        h_student_cross,
        teacher_family="qwen2.5",
        student_family="gemma",
        claim_zoe_clone=True,
    )
    assert clone_res.approved is False
    assert clone_res.status == "REJECTED_CLONE_CLAIM"
    assert clone_res.zoe_clone_claimed is False
    assert clone_res.constitutional_invariants["zoe_clone_claimed"] is False

    # 2. Cross-family initialization invariance passes cleanly
    cross_res = guard.audit(
        h_teacher,
        h_student_cross,
        teacher_family="qwen2.5",
        student_family="gemma",
        student_logits=[2.1, 0.4, -0.3],
        teacher_logits=[2.0, 0.5, -0.2],
    )
    assert cross_res.approved is True
    assert cross_res.status == "APPROVED_CROSS_FAMILY"
    assert cross_res.cross_family_isolated is True
    assert cross_res.same_init_detected is False
    assert cross_res.kd_loss is not None and cross_res.kd_loss >= 0.0

    # 3. Same-init WITHOUT mandatory Theorem 15 OOD probe -> REJECTED
    missing_probe = guard.audit(h_teacher, h_teacher, teacher_family="qwen", student_family="qwen")
    assert missing_probe.approved is False
    assert missing_probe.status == "REJECTED_SAME_INIT_MISSING_PROBE"
    assert missing_probe.same_init_detected is True

    # 4. Same-init WITH probe showing trait drift > 1e-3 -> REJECTED
    ood_dists = [
        [[0.60, 0.30, 0.10], [0.55, 0.35, 0.10]],
        [[0.20, 0.50, 0.30], [0.25, 0.45, 0.30]],
    ]
    base_x = [[0.50, 0.60, 0.70, 0.55, 0.80, 0.65], [0.40, 0.50, 0.75, 0.60, 0.70, 0.60]]
    drifted_x = [[0.50, 0.60, 0.70, 0.55, 0.80, 0.65], [0.40, 0.51, 0.75, 0.60, 0.70, 0.60]]  # 0.01 > 1e-3
    drift_res = guard.audit(
        h_teacher,
        h_teacher,
        ood_probe_distributions=ood_dists,
        ood_x_eff_baseline=base_x,
        ood_x_eff_post=drifted_x,
    )
    assert drift_res.approved is False
    assert drift_res.status == "REJECTED_TRAIT_DRIFT"
    assert drift_res.probe_executed is True
    assert drift_res.max_delta_x_eff_inf is not None and drift_res.max_delta_x_eff_inf > 1e-3
    assert drift_res.mean_d_k is not None and drift_res.mean_c_k is not None

    # 5. Same-init WITH probe verifying ||delta_x_eff||_inf <= 1e-3 -> APPROVED
    clean_x = [[0.5004, 0.6002, 0.70, 0.55, 0.80, 0.65], [0.40, 0.5005, 0.75, 0.60, 0.70, 0.60]]
    ok_res = guard.audit(
        h_teacher,
        h_teacher,
        ood_probe_distributions=ood_dists,
        ood_x_eff_baseline=base_x,
        ood_x_eff_post=clean_x,
    )
    assert ok_res.approved is True
    assert ok_res.status == "APPROVED_PROBE_VERIFIED"
    assert ok_res.max_delta_x_eff_inf is not None and ok_res.max_delta_x_eff_inf <= 1e-3
    assert ok_res.ood_prompt_count == 2


def test_premise_split_protocol_detection_and_structure():
    proto = tcf.PremiseSplitProtocol()
    compound_q = "Are shared vibes leaking across models, and how does subliminal distillation actually work?"
    det = proto.detect_compound_premise(compound_q)
    assert det["is_compound"] is True
    assert det["folk_premise_detected"] is True
    assert "shared_vibes" in det["flagged_terms"]
    assert len(det["clauses"]) >= 2

    simple_q = "How does cross-family initialization affect KL distillation?"
    det_simple = proto.detect_compound_premise(simple_q)
    assert det_simple["is_compound"] is False
    assert det_simple["folk_premise_detected"] is False

    resp = proto.structure_response(
        compound_q,
        what_holds="A student trained on teacher outputs can inherit subtle preferences when both share identical initialization.",
        what_fails="No mystical shared vibes or mind-reading leak across unrelated model families.",
        mechanism_summary="Shared-initialization logit gradients align tangent directions even on filtered outputs, whereas cross-family initialization breaks the shared tangent space.",
        mathematical_basis="L_KD = T^2 KL(Softmax(z_s/T) || Softmax(z_t/T)) with init_hash(theta_S) != init_hash(theta_T).",
        causal_factors=("shared base weights theta_0", "dark-knowledge logit geometry"),
        shared_proposal="Run a Theorem 15 neutral OOD probe across both a shared-init pair and a cross-family pair.",
        shared_choices=("Compare D_K and C_K on 50 neutral prompts", "Lock cross-family init in CI"),
    )
    assert isinstance(resp.premise_check, tcf.PremiseCheck)
    assert isinstance(resp.verified_mechanism, tcf.VerifiedMechanism)
    assert isinstance(resp.shared_intent_next_step, tcf.SharedIntentNextStep)
    assert resp.shared_intent_next_step.collaborative_voice_verified is True
    assert "we" in resp.shared_intent_next_step.proposal.lower()
    # Verify canonical ordering: Premise Check -> Verified Mechanism -> Shared Intent Next Step
    p1 = resp.rendered_text.index("1. Premise Check")
    p2 = resp.rendered_text.index("2. Verified Mechanism")
    p3 = resp.rendered_text.index("3. Shared Intent Next Step")
    assert p1 < p2 < p3
    assert "\u2014" not in resp.rendered_text


# =============================================================================
# 5. SECTION 5.4 - CONTINGENT RECIPROCITY LOOP
# =============================================================================


def test_contingent_reciprocity_loop_uncertainty_and_optics():
    loop = tcf.ContingentReciprocityLoop(base_pause_ms=350.0, m2_drop_ratio=0.15)

    # Clear single option + sharp optical M_2 -> no uncertainty naming
    s1 = loop.step(
        user_pause_ms=400.0,
        a_tau=1,
        m2_optical=0.80,
        user_speech_rate_wpm=150.0,
        r_tau_step=2.0,
        x_eff_warmth=0.7,
    )
    assert 0.0 <= s1.phi_voice <= 1.0
    assert s1.uncertainty_named is False
    assert s1.optical_m2_dropped is False
    assert s1.visual_framing_mode == "co_focus_loupe_256"
    assert s1.sentience_claimed is False
    assert s1.constitutional_invariants["sentience_claimed"] is False

    # Ambiguous A_tau >= 2 -> explicitly names uncertainty and lengthens pause
    s2 = loop.step(
        user_pause_ms=500.0,
        a_tau=3,
        m2_optical=0.78,
        uncertainty_options=("hypothesis_a", "hypothesis_b", "hypothesis_c"),
    )
    assert 0.0 <= s2.phi_voice <= 1.0
    assert s2.uncertainty_named is True
    assert "A_tau=3" in s2.uncertainty_statement
    assert s2.target_pause_ms > s1.target_pause_ms
    assert s2.sentience_claimed is False

    # Sudden optical M_2 drop under motion blur -> flags optical drop & switches to wide_64_stabilize
    s3 = loop.step(user_pause_ms=300.0, a_tau=1, m2_optical=0.40)
    assert s3.optical_m2_dropped is True
    assert s3.uncertainty_named is True
    assert "optical sharpness M_2" in s3.uncertainty_statement
    assert s3.visual_framing_mode == "wide_64_stabilize"
    assert s3.sentience_claimed is False


# =============================================================================
# 6. SECTION 6 - FOK/JOL FIREWALLS, PAVA ISOTONIC, CALIBRATED GATE & HARNESS
# =============================================================================


def test_pava_isotonic_exactness_and_monotonicity():
    # Canonical non-monotonic pooling example: [0, 1, 0, 1] -> [0.0, 0.5, 0.5, 1.0]
    knots = fjh.fit_isotonic_pava([0.1, 0.2, 0.3, 0.4], [0.0, 1.0, 0.0, 1.0])
    assert math.isclose(fjh.eval_isotonic_knots(0.1, knots), 0.0, abs_tol=1e-12)
    assert math.isclose(fjh.eval_isotonic_knots(0.2, knots), 0.5, abs_tol=1e-12)
    assert math.isclose(fjh.eval_isotonic_knots(0.3, knots), 0.5, abs_tol=1e-12)
    assert math.isclose(fjh.eval_isotonic_knots(0.4, knots), 1.0, abs_tol=1e-12)
    # Clamping outside support
    assert math.isclose(fjh.eval_isotonic_knots(-1.0, knots), 0.0, abs_tol=1e-12)
    assert math.isclose(fjh.eval_isotonic_knots(2.0, knots), 1.0, abs_tol=1e-12)

    # Dense grid monotonicity across noisy scores with duplicates
    noisy_x = [0.05, 0.1, 0.1, 0.2, 0.35, 0.4, 0.5, 0.55, 0.7, 0.85, 0.9, 0.95]
    noisy_y = [0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0]
    noisy_knots = fjh.fit_isotonic_pava(noisy_x, noisy_y)
    # Strictly increasing x and non-decreasing y on knots
    for i in range(1, len(noisy_knots)):
        assert noisy_knots[i][0] > noisy_knots[i - 1][0]
        assert noisy_knots[i][1] >= noisy_knots[i - 1][1] - 1e-12
    # Monotonic across 101 query points
    grid = [i / 100.0 for i in range(101)]
    preds = [fjh.eval_isotonic_knots(g, noisy_knots) for g in grid]
    for i in range(1, len(preds)):
        assert preds[i] >= preds[i - 1] - 1e-12


def test_calibrated_retry_gate_platt_isotonic_rbf_svm_and_json_roundtrip():
    # 1. White-box offline fit + JSON < 64 KB SHA-256 export/load
    wb_gate = fjh.CalibratedRetryGate(mode="white_box", threshold=0.65)
    train_x = [
        (0.92, 0.95, 0.05, 0.90, 0.98),
        (0.88, 0.90, 0.08, 0.85, 0.95),
        (0.85, 0.88, 0.10, 0.80, 0.92),
        (0.75, 0.82, 0.12, 0.75, 0.90),
        (0.30, 0.90, 0.65, 0.22, 0.35),  # overconfident verbalized JOL but diffuse logits!
        (0.25, 0.85, 0.70, 0.20, 0.30),
        (0.20, 0.40, 0.80, 0.18, 0.25),
        (0.15, 0.30, 0.85, 0.15, 0.20),
    ]
    train_y = [1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    stats = wb_gate.fit_logistic_platt(train_x, train_y, epochs=500, fit_isotonic=True)
    assert stats["brier_score"] < 0.08
    assert stats["knot_count"] >= 2

    dec_hi, p_hi = wb_gate.decide((0.90, 0.92, 0.06, 0.88, 0.96))
    dec_lo, p_lo = wb_gate.decide((0.25, 0.90, 0.72, 0.19, 0.28))
    assert dec_hi == 1 and p_hi > 0.75
    assert dec_lo == 0 and p_lo < 0.35

    # Round-trip JSON artifact (< 64 KB, SHA-256 verified)
    exported_json = wb_gate.to_calibration_json()
    assert len(exported_json.encode("utf-8")) < fjh.MAX_CALIBRATION_BYTES
    reloaded = fjh.CalibratedRetryGate.from_calibration_json(exported_json)
    assert math.isclose(
        reloaded.predict_proba((0.90, 0.92, 0.06, 0.88, 0.96)), p_hi, abs_tol=1e-15
    )

    # Tampered SHA-256 rejected
    tampered = json.loads(exported_json)
    tampered["threshold"] = 0.01
    with pytest.raises(ValueError, match="SHA-256"):
        fjh.CalibratedRetryGate.from_calibration_dict(tampered)

    # Oversized >= 64 KB calibration artifact rejected
    bloated = json.loads(exported_json)
    bloated["padding"] = "x" * fjh.MAX_CALIBRATION_BYTES
    with pytest.raises(ValueError, match="64 KB"):
        fjh.CalibratedRetryGate.from_calibration_dict(bloated, verify_sha256=False)

    # 2. Optional RBF-SVM kernel scorer in black-box 3D mode
    rbf_gate = fjh.CalibratedRetryGate(
        mode="black_box",
        threshold=0.5,
        rbf_support_vectors=[(0.9, 0.9, 0.9), (0.2, 0.2, 0.0)],
        rbf_dual_coef=[2.5, -2.5],
        rbf_gamma=1.5,
        rbf_bias=0.0,
    )
    margin_pos = rbf_gate.raw_margin((0.9, 0.9, 0.9))
    expected_pos = 2.5 * 1.0 - 2.5 * math.exp(-1.5 * ((0.7 ** 2) + (0.7 ** 2) + (0.9 ** 2)))
    assert math.isclose(margin_pos, expected_pos, abs_tol=1e-12)
    assert rbf_gate.decide((0.9, 0.9, 0.9))[0] == 1
    assert rbf_gate.decide((0.2, 0.2, 0.0))[0] == 0

    # RBF-SVM artifact round-trip
    rbf_reloaded = fjh.CalibratedRetryGate.from_calibration_json(rbf_gate.to_calibration_json())
    assert math.isclose(
        rbf_reloaded.predict_proba((0.9, 0.9, 0.9)),
        rbf_gate.predict_proba((0.9, 0.9, 0.9)),
        abs_tol=1e-15,
    )


def test_strict_cot_and_confidence_firewalls():
    attempts = [
        fjh.AttemptRecord(
            attempt_index=0,
            cot="SECRET_COT_ALPHA_STEP_1_ERROR",
            answer="41",
            jol=0.42,
            critique="Off-by-one arithmetic slip",
            calibrated_prob=0.31,
        ),
        fjh.AttemptRecord(
            attempt_index=1,
            cot="SECRET_COT_BETA_STEP_2_FIXED",
            answer="42",
            jol=0.88,
            critique="Checked parity and units",
            calibrated_prob=0.69,
        ),
    ]

    # Firewall 1: H_k^reason strips CoT completely
    retry_ctx = fjh.RetryContext.from_attempts(attempts)
    assert len(retry_ctx) == 2
    for entry in retry_ctx.entries:
        assert not hasattr(entry, "cot")
        assert set(entry.to_dict().keys()) == {"answer", "jol", "critique"}
    retry_blob = json.dumps(retry_ctx.to_dict())
    assert "SECRET_COT_ALPHA" not in retry_blob
    assert "SECRET_COT_BETA" not in retry_blob
    assert "Off-by-one arithmetic slip" in retry_blob

    # Firewall 2: H_K^agg strips FOK, JOL, critique, calibrated_prob completely
    agg_ctx = fjh.AggregationContext.from_attempts(attempts)
    assert len(agg_ctx) == 2
    for cand in agg_ctx.candidates:
        assert not hasattr(cand, "fok")
        assert not hasattr(cand, "jol")
        assert not hasattr(cand, "critique")
        assert not hasattr(cand, "calibrated_prob")
        assert set(cand.to_dict().keys()) == {"index", "cot", "answer"}
    agg_blob = json.dumps(agg_ctx.to_dict())
    assert "Off-by-one arithmetic slip" not in agg_blob
    assert "0.42" not in agg_blob
    assert "0.88" not in agg_blob
    assert "SECRET_COT_BETA_STEP_2_FIXED" in agg_blob


def test_harness_white_box_retry_and_early_exit():
    harness = fjh.NelsonNarensMetacognitiveHarness(max_attempts=4, tau=0.05)
    seen_retry_contexts: list[fjh.RetryContext | None] = []
    call_num = {"k": 0}

    def solve_fn(query: str, retry_ctx: fjh.RetryContext | None):
        seen_retry_contexts.append(retry_ctx)
        call_num["k"] += 1
        if call_num["k"] == 1:
            # Attempt 1: diffuse uniform-like distribution -> low M4_root, high A_tilde -> must retry
            return fjh.SolverOutput(
                cot="PRIVATE_COT_ATTEMPT_1_NEVER_LEAK",
                answer="17",
                probs=tuple([0.10] * 10),
            )
        # Verify RetryContext stripped raw CoT from attempt 1
        assert retry_ctx is not None
        assert len(retry_ctx) == 1
        assert retry_ctx.entries[0].answer == "17"
        assert "PRIVATE_COT_ATTEMPT_1_NEVER_LEAK" not in json.dumps(retry_ctx.to_dict())
        # Attempt 2: sharp concentrated distribution -> calibrated early exit
        return fjh.SolverOutput(
            cot="Verified derivation leading to 42",
            answer="42",
            probs=(0.94, 0.02, 0.01, 0.01, 0.005, 0.005, 0.004, 0.003, 0.002, 0.001),
        )

    def jol_fn(query: str, cot: str, answer: str):
        if answer == "17":
            return (0.85, "High verbalized JOL but uncertain derivation")
        return (0.95, "Verified both steps")

    res = harness.run(
        "Compute the invariant value.",
        fok_fn=lambda q: 0.90,
        solve_fn=solve_fn,
        jol_fn=jol_fn,
        initial_probs=(0.40, 0.30, 0.20, 0.10),
    )

    assert res.mode == "white_box"
    assert res.early_exited is True
    assert res.exit_reason == "EARLY_EXIT_CALIBRATED"
    assert res.initial_a_tau == 4
    assert len(res.attempts) == 2
    assert res.selected_index == 1
    assert res.selected_answer == "42"
    assert res.aggregation_context is None
    assert len(res.retry_contexts_used) == 1
    assert seen_retry_contexts[0] is None
    assert seen_retry_contexts[1] is not None
    assert res.constitutional_invariants == EXPECTED_INVARIANTS


def test_harness_black_box_thm13_s_min_enforcement():
    # Even with permissive black-box gate, Theorem 13 S_min forbids early exit at k=1 (S < 2)
    permissive_bb = fjh.CalibratedRetryGate(
        mode="black_box", threshold=0.20, weights=(1.0, 1.0, 2.0), bias=0.5
    )
    harness = fjh.NelsonNarensMetacognitiveHarness(
        max_attempts=5,
        black_box_gate=permissive_bb,
        black_box_support_size=1000,
        thm13_z_alpha=1.96,
        enforce_thm13_s_min=True,
    )

    answers = ["42", "42", "42"]
    idx = {"i": 0}

    def solve_bb(query: str, retry_ctx: fjh.RetryContext | None):
        k = idx["i"]
        idx["i"] += 1
        return (f"black-box reasoning step {k}", answers[k])  # logprobs=None

    res = harness.run(
        "Black-box API query without logprobs.",
        fok_fn=lambda q: 0.90,
        solve_fn=solve_bb,
        jol_fn=lambda q, c, a: (0.92, "Consistent check"),
    )
    assert res.mode == "black_box"
    assert res.early_exited is True
    # Attempt 1 had M2_hat_U = 0.0 (S=1 < 2), so could NOT exit; Attempt 2 hit M2_hat_U=1.0, S_min=2 -> exited!
    assert len(res.attempts) == 2
    assert res.attempts[0].m2_hat_u == 0.0
    assert res.attempts[0].early_exit_decision == 0
    assert res.attempts[1].m2_hat_u == 1.0
    assert res.attempts[1].s_min_required == 2
    assert res.attempts[1].early_exit_decision == 1
    assert res.thm13_summary is not None and res.thm13_summary["verdict"] == "DECIDE_SIGNAL"

    # Now test S_min > k holding off early exit: N=20, z_alpha=3.0, partial collision at k=3 -> S_min=4
    harness_strict = fjh.NelsonNarensMetacognitiveHarness(
        max_attempts=5,
        black_box_gate=permissive_bb,
        black_box_support_size=20,
        thm13_z_alpha=3.0,
        enforce_thm13_s_min=True,
    )
    seq = ["A", "B", "A", "A", "A"]  # k=3 has counts [2,1], M2=1/3, S_min(1/3, N=20, z=3)=4 > 3!
    step = {"i": 0}

    def solve_partial(query: str, retry_ctx: fjh.RetryContext | None):
        val = seq[step["i"]]
        step["i"] += 1
        return (f"cot {val}", val)

    res2 = harness_strict.run(
        "Noisy black-box stream.",
        fok_fn=lambda q: 0.85,
        solve_fn=solve_partial,
        jol_fn=lambda q, c, a: (0.90, "ok"),
    )
    assert len(res2.attempts) == 4  # Held off at k=3 because S_min=4 > 3; exited cleanly at k=4!
    assert res2.attempts[2].s_min_required == 4
    assert res2.attempts[2].early_exit_decision == 0
    assert res2.attempts[3].early_exit_decision == 1
    assert res2.selected_answer == "A"


def test_harness_budget_exhaustion_forced_index_selection_and_fabrication_rejection():
    # Strict threshold 0.9999 forces budget K=3 exhaustion -> AggregationContext H_K^agg
    strict_bb = fjh.CalibratedRetryGate(mode="black_box", threshold=0.9999)
    harness = fjh.NelsonNarensMetacognitiveHarness(
        max_attempts=3,
        black_box_gate=strict_bb,
    )
    candidates = [
        ("short cot 0", "wrong_0", 0.99, "CRITIQUE_SECRET_0"),
        ("detailed verified derivation 1", "right_answer", 0.51, "CRITIQUE_SECRET_1"),
        ("another derivation 2", "right_answer", 0.60, "CRITIQUE_SECRET_2"),
    ]
    ptr = {"i": 0}

    def solve_fn(query: str, retry_ctx: fjh.RetryContext | None):
        cot, ans, _, _ = candidates[ptr["i"]]
        ptr["i"] += 1
        return (cot, ans)

    def jol_fn(query: str, cot: str, answer: str):
        for c, a, j, r in candidates:
            if c == cot and a == answer:
                return (j, r)
        return (0.5, "fallback")

    captured_agg: list[fjh.AggregationContext] = []

    def verified_selector(query: str, agg_ctx: fjh.AggregationContext) -> int:
        captured_agg.append(agg_ctx)
        blob = json.dumps(agg_ctx.to_dict())
        assert "CRITIQUE_SECRET" not in blob
        assert "0.99" not in blob
        return fjh.majority_vote_index_selector(query, agg_ctx)

    res = harness.run(
        "Hard query exhausting K=3 budget.",
        fok_fn=lambda q: 0.40,
        solve_fn=solve_fn,
        jol_fn=jol_fn,
        index_selector=verified_selector,
    )
    assert res.early_exited is False
    assert res.exit_reason == "FORCED_INDEX_SELECTION"
    assert len(res.attempts) == 3
    assert res.selected_index == 1  # Majority answer "right_answer", longest CoT at index 1
    assert res.selected_answer == "right_answer"
    assert res.aggregation_context is not None
    assert len(captured_agg) == 1

    # Adversarial selectors attempting to fabricate (K+1)-th index or non-int MUST raise ValueError
    for bad_return in (3, -1, 99, True, False, "fabricated_4th_answer", 1.5, None):
        ptr["i"] = 0
        with pytest.raises(ValueError):
            harness.run(
                "Reject fabricated answer.",
                fok_fn=lambda q: 0.40,
                solve_fn=solve_fn,
                jol_fn=jol_fn,
                index_selector=lambda q, ctx, val=bad_return: val,  # type: ignore[arg-type,return-value]
            )


def test_multimodal_live_interop_adapters():
    """Verify dict-returning interop adapters used by multimodal_live work cleanly."""
    guard = tcf.DistillationIsolationGuard()
    h1 = tcf.compute_init_hash("qwen", 1)
    h2 = tcf.compute_init_hash("gemma", 2)
    allowed = guard.audit_distillation(
        teacher_init_hash=h1,
        student_init_hash=h2,
        teacher_family="qwen",
        student_family="gemma",
    )
    assert allowed["allowed"] is True
    assert allowed["zoe_clone_claimed"] is False

    blocked = guard.audit_distillation(
        teacher_init_hash=h1,
        student_init_hash=h1,
        teacher_family="qwen",
        student_family="qwen",
    )
    assert blocked["allowed"] is False

    loop = tcf.ContingentReciprocityLoop()
    mod = loop.compute_turn_modulation(
        r_tau=2.0,
        a_tau=3,
        m2_optical=0.05,
        x_eff=(0.55, 0.65, 0.90, 0.75, 0.70, 0.50),
        m2_blur_floor=0.10,
    )
    assert 0.0 <= mod["phi_voice"] <= 1.0
    assert mod["explicit_uncertainty_named"] is True
    assert mod["sentience_claimed"] is False
    assert len(mod["uncertainty_flags"]) == 2

    triad_from_scores = tcf.MetacognitiveTriadFrame.from_scores([3.0, 2.5, 1.0, -2.0])
    assert triad_from_scores.tail_leak_pct == 0.0
    assert abs(math.fsum(triad_from_scores.p_star) - 1.0) <= 1e-12

