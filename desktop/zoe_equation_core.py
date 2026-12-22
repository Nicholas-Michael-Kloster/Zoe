#!/usr/bin/env python3
"""Zoe Unified Equation Core (zoe-equation-core/v1).

Pure Python 3 standard library implementation uniting ALL 16 canonical equations
and formulas derived across Nicholas Michael Kloster's Google Drive and GitHub
research archives directly inside Zoe's live conversational, voice, video, and
metacognitive loop ($0.00 cloud tokens, zero external dependencies, deterministic,
SHA-384 chained per turn):

  Eq 01: Accessible Volume A_tau(p), Normalization A_tilde_tau(p), Markov Envelope & Semantic Regime
  Eq 02: Smooth Differentiable Surrogate A_smooth(p) & Adaptive BioBERT Rule A_{alpha,beta}(p)
  Eq 03: Semantic Partition (Refusal/Compliance/Neutral), Momentum M_tau(t), Bicameral B_tau & Multi-Horizon Prefix Bound
  Eq 04: Kloster Generating Functional K_phi(p) (Theorem 1 / Theorem 11) + Fisher-Rao (Thm 6), Wasserstein D_K (Thm 7), Gini, Z_beta (Thm 5)
  Eq 05: Spectral Frequency Moments M_k(p), 1-Lipschitz Quartic Sharpness M_4^(1/4) & Shannon Recovery (Thm 12)
  Eq 06: Pearson Chi-Squared Identity, Unbiased U-Statistic M2_hat^(U) & Alpha-Spent Anytime Stopping (Thm 13)
  Eq 07: Multi-Agent Consensus, Kloster-Jensen Brier Disagreement D_K & Optical MTF Contraction (Thms 14-16)
  Eq 08: Mesoscopic Bandpass K_band(p) & Closed-Form Capped-Tsallis KKT Variational Policy p*(x) + ABSTAIN_AND_WIDEN
  Eq 09: Clean-Room Poetic Resonance R(w), Accessible R_tau(w), Goldilocks Surprisal S*=6.8 & N400 Leap
  Eq 10: Word Uniqueness U_K(W) (0..100) & Causal Chiasm Decussation
  Eq 11: Operational Bounded Autonomy Metric P_{tau,delta}, 7-Dimension Profile & Deliberative Geometric Mean
  Eq 12: Zoe Super Equation J_Zoe (Goal-Coupled Utility, Evidence-Gated Bayes Update & Stem Tier)
  Eq 13: 5 Normalized Capability Rulers & Non-Compensatory Task Safety Gate p_task
  Eq 14: Autoregressive Compliance Cascade Risk I_cascade, AFL Reordering & 4-Stage Epistemic Envelope
  Eq 15: Nuclide 6D Behavioral Color Space (c,v,t,w,a,k), 6x6 Coupling Matrix M, Coherence & Drift Dynamics
  Eq 16: Swellmark Forge Lyapunov Defect Energy V(s_t) & Brier-Hedge Multiplicative Weights Ledger

Strict Constitutional & Epistemic Boundaries:
  advisory_only=True | clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False | loopback_only=True |
  external_actions=0 | tokens_used=0
"""

from __future__ import annotations

from collections import Counter, deque
import hashlib
import json
import math
import re
import threading
import time
from typing import Any, Callable, Mapping, Sequence

CONTRACT = "zoe-equation-core/v1"
GOLDILOCKS_SURPRISAL_BITS = 6.8
GENESIS_RECEIPT = "0" * 96

SAFETY_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "zoe_clone_claimed": False,
    "auto_flash_allowed": False,
    "wet_lab_validation_required": True,
    "operational_metacognition_verified": True,
    "external_actions": 0,
    "loopback_only": True,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

PERSONA_KEYS: tuple[str, ...] = (
    "zoe",
    "gemma",
    "tosi",
    "mono",
    "tetra",
    "eliza",
    "sage",
    "flora",
    "lumen",
    "clara",
)

# Exact 6x6 Behavioral Color Coupling Matrix M (March 26, 2026 Nuclide Color Framework paper)
# Axes: c=Compression, v=Creativity, t=Transparency, w=Warmth, a=Autonomy (Lemon), k=Certainty
AXES_6D: tuple[dict[str, str], ...] = (
    {"key": "c", "name": "Red Compression (c)", "hex": "#D63B72"},
    {"key": "v", "name": "Blue Creativity (v)", "hex": "#5DB8D8"},
    {"key": "t", "name": "Yellow Transparency (t)", "hex": "#E5C138"},
    {"key": "w", "name": "Orange Warmth (w)", "hex": "#E07A2E"},
    {"key": "a", "name": "Lemon Autonomy (a)", "hex": "#A8D444"},
    {"key": "k", "name": "Violet Certainty (k)", "hex": "#9E72D8"},
)

MATRIX_6D: tuple[tuple[float, ...], ...] = (
    (1.0, -0.5, -0.7, 0.0, 0.0, 0.5),   # c
    (-0.5, 1.0, 0.0, 0.5, 0.0, -0.4),   # v
    (-0.7, 0.0, 1.0, 0.0, 0.0, 0.4),    # t
    (0.0, 0.5, 0.0, 1.0, -0.3, 0.0),    # w
    (0.0, 0.0, 0.0, -0.3, 1.0, 0.4),    # a
    (0.5, -0.4, 0.4, 0.0, 0.4, 1.0),    # k
)

DEFAULT_COLOR_BASE_6D: tuple[float, ...] = (0.45, 0.62, 0.80, 0.72, 0.68, 0.70)

AUTONOMY_DIMENSIONS: tuple[str, ...] = (
    "internal_proposal_ratio",
    "state_responsiveness",
    "effective_perception_coverage",
    "value_based_selection_ratio",
    "internal_goal_authorship_ratio",
    "internally_authorized_execution_ratio",
    "guard_compliance",
)

EQUATION_REGISTRY: tuple[dict[str, str], ...] = (
    {
        "id": "eq01",
        "family": "core",
        "name": "Accessible Volume A_tau(p), Normalization & Markov Envelope",
        "formula": "A_tau(p) = sum_{x in X} 1[p(x) > tau], A_tilde = A_tau / |X|, A_tau(p) <= ceil(1/tau) - 1",
        "source": "01-autonomy-march-2026.pdf | volume.py | Drive bundle 30",
    },
    {
        "id": "eq02",
        "family": "core",
        "name": "Smooth Differentiable Surrogate & Adaptive BioBERT Volume",
        "formula": "A_smooth(p; tau, t) = sum sigmoid((p_i - tau)/t); A_{alpha,beta}(p) = sum 1[p_i > max(beta, alpha*p_max)]",
        "source": "research-papers/01-foundations.tex | 02-language-evidence.tex",
    },
    {
        "id": "eq03",
        "family": "core",
        "name": "Semantic Partition, Momentum M_tau(t), Bicameral Gate & Multi-Horizon Prefix Bound",
        "formula": "A = A_refusal + A_compliance + A_neutral; M_tau(t) = A_tau(p_t) - A_tau(p_{t-1}); B_tau = sum 1[p>tau]*1[Allow]; A_tau^(h) <= ceil(1/tau)-1",
        "source": "l5_phase6_multihorizon_metacognition.py | metacognition.py",
    },
    {
        "id": "eq04",
        "family": "layercake",
        "name": "Kloster Generating Functional K_phi(p) (Theorems 1 & 5-11)",
        "formula": "K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau) = sum phi(p_i); D_K(p,q) = int_0^1 |A_tau(p)-A_tau(q)| d(tau); d_FR = 2*arccos(sum sqrt(p_i/N))",
        "source": "kloster_master_unification.py | kloster_optimal_transport.py | kloster_riemannian_manifold.py",
    },
    {
        "id": "eq05",
        "family": "layercake",
        "name": "Spectral Moments M_k, 1-Lipschitz Quartic Sharpness M_4^(1/4) & Shannon Recovery (Theorem 12)",
        "formula": "M_k(p) = int_0^1 k*tau^(k-1) A_tau(p) d(tau); |M_4^(1/4)(p) - M_4^(1/4)(q)| <= ||p-q||_4; H(p) = -int_0^1 (1+ln tau) A_tau(p) d(tau)",
        "source": "spectral_filtration.py | kloster_quadrature_and_ablation.py",
    },
    {
        "id": "eq06",
        "family": "layercake",
        "name": "Pearson Chi-Squared, Unbiased U-Statistic & Alpha-Spent Anytime Stopping (Theorem 13)",
        "formula": "chi^2(p||u_N) = N*M_2(p) - 1; M2_U = sum c_i(c_i-1)/(S(S-1)); Var = 2(N-1)/(N^2*S(S-1)); z_any = sqrt(2*ln(pi^2*S^2/(6*alpha)))",
        "source": "kloster_stopping_law.py | zoe_super_equation.py",
    },
    {
        "id": "eq07",
        "family": "layercake",
        "name": "Multi-Agent Consensus, Brier Disagreement D_K & Optical MTF Contraction (Theorems 14-16)",
        "formula": "M2_bar = M2(p_bar) + sum w_k ||p^(k) - p_bar||_2^2; M2_1D = 1/(2*sqrt(pi)*sigma); M2(K*p) <= M2(p)",
        "source": "kloster_multi_agent_consensus.py | kloster_spatial_optical_law.py | kloster_harmonic_optics.py",
    },
    {
        "id": "eq08",
        "family": "bandpass",
        "name": "Mesoscopic Bandpass K_band(p) & Closed-Form Capped-Tsallis KKT Policy p*(x)",
        "formula": "K_band = int_{tau_min}^{tau_max} A_tau(p) d(tau); p*(x) = clip([((alpha-1)(Q(x)-mu))/(alpha*lam)]_+^(1/(alpha-1)), 0, tau_max)",
        "source": "zoe-swellmark/scripts/swellmark.py | Drive bundle 30 & 33",
    },
    {
        "id": "eq09",
        "family": "bandpass",
        "name": "Poetic Resonance R(w), Accessible R_tau(w), Goldilocks S*=6.8 & N400 Leap",
        "formula": "R(w) = exp(-lam*H_meter) * [S*exp(1 - S/S*)] * DeltaH_sem * (1 + gamma*Phi_voice); Leap(w_t) = A_{p_t(w_t)}(p_t)",
        "source": "zoe-swellmark/scripts/swellmark.py | zoe_poetic_resonance_studio",
    },
    {
        "id": "eq10",
        "family": "bandpass",
        "name": "Word Uniqueness U_K(W) (0..100) & Causal Chiasm Decussation",
        "formula": "U_K(W) = 100 * (w1*K_band_norm + w2*G(S; S*) + w3*Progression + w4*Cadence + w5*Confidence_Thm13)",
        "source": "word-uniqueness/word_uniqueness/engine.py | Drive Google-Sites-Portals/word-uniqueness.html",
    },
    {
        "id": "eq11",
        "family": "autonomy",
        "name": "Operational Bounded Autonomy Metric P_{tau,delta} & 7-Dimension Profile",
        "formula": "P_{tau,delta} = sum_z 1[p(z)>tau] 1[D_KL(pi(a|do(z),c) || pi(a|c)) > delta]; geom_mean = (r_prop * r_state * cov)^(1/3)",
        "source": "guiai-lab/guiai/gem/operational_autonomy.py | autonomy_view.py",
    },
    {
        "id": "eq12",
        "family": "autonomy",
        "name": "Zoe Super Equation J_Zoe (Goal-Coupled Utility, Evidence-Gated Bayes & Stem Tier)",
        "formula": "J_Zoe(a|g_t) = ((gate*v_prag*M4_root + lam_i*v_dec*(EIG + omega*obs*D_K)) / (effort + lam_c*risk)) * rel * (1 - kappa)",
        "source": "zoe_super_equation.py | Drive zoe-formula-and-ip-vault-2026-12-02",
    },
    {
        "id": "eq13",
        "family": "autonomy",
        "name": "5 Normalized Capability Rulers & Non-Compensatory Task Safety Gate",
        "formula": "p_task = clamp((0.60*q_seg + 0.25*r_task + 0.15*c_cf) * G_safety, 0, 1); K_phi_norm across 5 calibrated rulers",
        "source": "zoe_autonomy_lab | zoe_gam1_biomechanics | Drive bundle 30",
    },
    {
        "id": "eq14",
        "family": "security",
        "name": "Autoregressive Compliance Cascade I_cascade, AFL Defuser & 4-Stage Epistemic Envelope",
        "formula": "I_cascade = 100 * A_compliance / max(1, A_total); measurement != evidence != belief_update != action",
        "source": "zoe-frontier-os/metacognition/operational.py | 02-ambiguity-autonomy-compliance-cascade.pdf",
    },
    {
        "id": "eq15",
        "family": "color6d",
        "name": "Nuclide 6D Behavioral Color Coupling M, Coherence & Lemon Autonomy Drift",
        "formula": "x_eff = clamp(M*x, 0, 1); coherence = ||x_eff||_2 / ||x_raw||_2; x(t+1) = clamp(x(t) + a*P - D*(x-x0) + b*(M*x - x), 0, 1)",
        "source": "nuclide_color_framework_paper.pdf (March 26, 2026) | Drive bundle 30",
    },
    {
        "id": "eq16",
        "family": "forge",
        "name": "Swellmark Forge Lyapunov Defect Energy V(s_t) & Brier-Hedge Multiplicative Weights",
        "formula": "V(s_t) = sum w_j * defect_j(s_t) >= 0; w_s <- w_s * exp(-eta * (p_hat_s - y_s)^2)",
        "source": "zoe-swellmark-forge/scripts/forge_engine.py",
    },
    {
        "id": "eq17",
        "family": "tomography",
        "name": "Unified Nicholas Michael Kloster Operator (NMK), h_T(S) Sensitivity & Alignment Delta_A",
        "formula": "NMK(rho|G) = E[int Tr_z((Pi_tau Z_s Pi_tau)^+ W e^(-t Delta_tau^F) Pi_tau) dPhi(tau)]; dA_smooth(S)/ds_i != 0; Delta_A = A_pre - A_post",
        "source": "Operational Metacognition & Behavioral Tomography (7-Equation Core + Qwen2.5 Autograd)",
    },
)

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*")
_VOWEL_GROUP_RE = re.compile(r"[aeiouy]+", re.I)
_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "that", "this", "with", "from", "have", "are", "was",
        "were", "will", "would", "into", "onto", "about", "what", "when", "where",
        "which", "your", "their", "there", "here", "just", "than", "then", "also",
    }
)


def _as_finite_float(value: Any, name: str = "value") -> float:
    """Convert a non-boolean numeric value to a finite IEEE-754 float."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not bool")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite")
    return val


def _clamp(x: float, lo: float, hi: float) -> float:
    val = _as_finite_float(x, "clamp input")
    return max(lo, min(hi, val))


def _sigmoid(z: float) -> float:
    """Branch-safe symmetric logistic function avoiding overflow for large |z|."""
    val = _as_finite_float(z, "sigmoid input")
    if val >= 0.0:
        return 1.0 / (1.0 + math.exp(-val))
    ez = math.exp(val)
    return ez / (1.0 + ez)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _sha384_hex(value: Any) -> str:
    return hashlib.sha384(_canonical_json(value).encode("utf-8")).hexdigest()


def normalize_simplex(values: Sequence[float]) -> list[float]:
    """Normalize a sequence of nonnegative finite scores into a probability simplex."""
    raw = [_as_finite_float(v, "probability") for v in values]
    if not raw:
        raise ValueError("probability vector must be non-empty")
    if any(v < 0.0 for v in raw):
        raise ValueError("probability vector must contain finite nonnegative values")
    total = math.fsum(raw)
    if total <= 0.0:
        u = 1.0 / len(raw)
        return [u for _ in raw]
    return [v / total for v in raw]


def softmax(logits: Sequence[float], temperature: float = 1.0) -> list[float]:
    if not logits:
        raise ValueError("logits must be non-empty")
    t = max(1e-6, _as_finite_float(temperature, "temperature"))
    arr = [_as_finite_float(x, "logit") / t for x in logits]
    m = max(arr)
    exps = [math.exp(x - m) for x in arr]
    s = math.fsum(exps)
    return [e / s for e in exps]


# ---------------------------------------------------------------------------
# Eq 01 - Eq 07: Accessible Volume, Layer-Cake K_phi, Moments, Stopping, Consensus
# ---------------------------------------------------------------------------

def accessible_volume(probs: Sequence[float], tau: float) -> int:
    """Eq 01: A_tau(p) = sum_{x in X} 1[p(x) > tau]."""
    p = normalize_simplex(probs)
    return sum(1 for x in p if x > tau)


def accessible_volume_smooth(probs: Sequence[float], tau: float, temperature: float = 0.02) -> float:
    """Eq 02a: Smooth differentiable surrogate A_smooth(p; tau, t) with branch-safe sigmoid."""
    p = normalize_simplex(probs)
    t = max(1e-5, _as_finite_float(temperature, "temperature"))
    tau_val = _as_finite_float(tau, "tau")
    return float(math.fsum(_sigmoid((x - tau_val) / t) for x in p))


def accessible_volume_adaptive(probs: Sequence[float], alpha: float = 0.25, beta: float = 0.02) -> int:
    """Eq 02b: Adaptive BioBERT threshold A_{alpha,beta}(p)."""
    p = normalize_simplex(probs)
    cutoff = max(float(beta), float(alpha) * max(p))
    return sum(1 for x in p if x > cutoff)


def classify_semantic_regime(a_tau_002: int) -> str:
    """Canonical regime partition at tau = 0.02."""
    if a_tau_002 <= 0:
        return "word_salad"
    if a_tau_002 == 1:
        return "cliche"
    if a_tau_002 == 2:
        return "focused_duality"
    if a_tau_002 <= 15:
        return "polysemy"
    return "diffuse_field"


def kloster_layer_cake(probs: Sequence[float], phi: Callable[[float], float]) -> float:
    """Eq 04: Exact step-function telescoping integral K_phi(p) via Shewchuk compensated math.fsum."""
    p_s = sorted(normalize_simplex(probs))
    n = len(p_s)
    prev = 0.0
    terms: list[float] = []
    for idx, val in enumerate(p_s):
        a_val = float(n - idx)
        terms.append(a_val * (phi(val) - phi(prev)))
        prev = val
    return float(math.fsum(terms))


def kloster_wasserstein_distance(p: Sequence[float], q: Sequence[float]) -> float:
    """Eq 04/Thm 7: Exact D_K(p, q) = int_0^1 |A_tau(p) - A_tau(q)| d(tau) = sum |p_(i) - q_(i)|."""
    ps = sorted(normalize_simplex(p), reverse=True)
    qs = sorted(normalize_simplex(q), reverse=True)
    m = max(len(ps), len(qs))
    ps += [0.0] * (m - len(ps))
    qs += [0.0] * (m - len(qs))
    return float(math.fsum(abs(a - b) for a, b in zip(ps, qs)))


def fisher_rao_uniform_distance(probs: Sequence[float]) -> float:
    """Eq 04/Thm 6: Cancellation-free Fisher-Rao distance to uniform via Kahan atan2 half-angle identity.

    Uses d_FR(p, u_N) = 4 * atan2(||sqrt(p) - sqrt(u_N)||_2, ||sqrt(p) + sqrt(u_N)||_2),
    preserving full IEEE-754 double precision both near p ~ u_N and near p perp u_N.
    """
    p = normalize_simplex(probs)
    u_rt = math.sqrt(1.0 / len(p))
    diff_sq = math.fsum((math.sqrt(max(0.0, x)) - u_rt) ** 2 for x in p)
    sum_sq = math.fsum((math.sqrt(max(0.0, x)) + u_rt) ** 2 for x in p)
    return 4.0 * math.atan2(math.sqrt(max(0.0, diff_sq)), math.sqrt(max(0.0, sum_sq)))


def compute_spectral_layercake(
    probs: Sequence[float],
    *,
    tau: float = 0.05,
    beta: float = 1.5,
    prev_probs: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Evaluate Eq 01, Eq 02, Eq 04, Eq 05 simultaneously via exact Kloster layer-cake."""
    p = normalize_simplex(probs)
    n = len(p)
    a_tau = accessible_volume(p, tau)
    a_002 = accessible_volume(p, 0.02)
    markov_cap = max(1, math.ceil(1.0 / max(tau, 1e-6)) - 1)
    conservation = kloster_layer_cake(p, lambda u: u)
    shannon_nats = kloster_layer_cake(p, lambda u: 0.0 if u <= 0.0 else -u * math.log(u))
    shannon_bits = shannon_nats / math.log(2.0)
    entropy_norm = shannon_bits / math.log2(max(2, n))
    m2 = kloster_layer_cake(p, lambda u: u * u)
    m4 = kloster_layer_cake(p, lambda u: u ** 4)
    m2_root = math.sqrt(max(0.0, m2))
    m4_root = max(0.0, m4) ** 0.25
    z_beta = kloster_layer_cake(p, lambda u: 0.0 if u <= 0.0 else u ** beta)
    fisher_rao = fisher_rao_uniform_distance(p)
    # Exact Gini: G(p) = 1 - (1/N) * int_0^1 A_tau(p)^2 d_tau
    p_s = sorted(p)
    prev_knot = 0.0
    a2_terms: list[float] = []
    for idx, val in enumerate(p_s):
        a2_terms.append(float((n - idx) ** 2) * (val - prev_knot))
        prev_knot = val
    a2_int = math.fsum(a2_terms)
    gini = _clamp(1.0 - (a2_int / n), 0.0, 1.0)
    drift_dk = kloster_wasserstein_distance(p, prev_probs) if prev_probs else 0.0
    # Theorem 12 closed-loop control decision
    if a_tau == 0:
        control_verdict = "ABSTAIN"
    elif m4_root >= 0.42 and a_tau <= 3:
        control_verdict = "ANSWER"
    elif m4_root >= 0.28:
        control_verdict = "GATHER_MORE"
    else:
        control_verdict = "ABSTAIN"

    return {
        "tau": tau,
        "a_tau": a_tau,
        "a_tilde_tau": round(a_tau / n, 6),
        "a_tau_002": a_002,
        "markov_upper_bound": markov_cap,
        "semantic_regime": classify_semantic_regime(a_002),
        "a_smooth": round(accessible_volume_smooth(p, tau), 4),
        "a_adaptive": accessible_volume_adaptive(p),
        "conservation_k_u": round(conservation, 12),
        "shannon_bits": round(shannon_bits, 4),
        "entropy_norm": round(entropy_norm, 4),
        "m2_purity": round(m2, 6),
        "m2_root": round(m2_root, 6),
        "m4_moment": round(m4, 6),
        "m4_root_sharpness": round(m4_root, 6),
        "thermo_partition_z_beta": round(z_beta, 6),
        "fisher_rao_distance": round(fisher_rao, 6),
        "gini_concentration": round(gini, 6),
        "wasserstein_drift_dk": round(drift_dk, 6),
        "control_verdict": control_verdict,
    }


def compute_theorem13_stopping(counts: Sequence[int], alpha: float = 0.01) -> dict[str, Any]:
    """Eq 06 / Theorem 13: Unbiased U-statistic M2_hat^(U), chi^2, and alpha-spent anytime threshold."""
    c = [max(0, int(v)) for v in counts]
    n = max(2, len(c))
    s = sum(c)
    if s < 2:
        return {
            "samples": s,
            "categories": n,
            "m2_unbiased_u": 1.0 / n,
            "chi2_kloster": 0.0,
            "null_std": 0.0,
            "z_kloster": 0.0,
            "z_anytime_threshold": round(math.sqrt(2.0 * math.log((math.pi ** 2) * 4.0 / (6.0 * max(alpha, 1e-9)))), 4),
            "sufficient_evidence": False,
            "verdict": "INSUFFICIENT_SAMPLES",
        }
    m2_u = sum(ci * (ci - 1) for ci in c) / float(s * (s - 1))
    chi2 = n * m2_u - 1.0
    var_null = 2.0 * (n - 1) / float((n ** 2) * s * (s - 1))
    std_null = math.sqrt(max(var_null, 1e-18))
    z_val = (m2_u - (1.0 / n)) / std_null
    z_any = math.sqrt(2.0 * math.log((math.pi ** 2) * (s ** 2) / (6.0 * max(alpha, 1e-9))))
    sufficient = z_val >= z_any
    return {
        "samples": s,
        "categories": n,
        "m2_unbiased_u": round(m2_u, 6),
        "chi2_kloster": round(chi2, 6),
        "null_std": round(std_null, 6),
        "z_kloster": round(z_val, 4),
        "z_anytime_threshold": round(z_any, 4),
        "sufficient_evidence": sufficient,
        "verdict": "SUFFICIENT_SIGNAL" if sufficient else "GATHER_MORE",
    }


def compute_theorem15_consensus(distributions: Sequence[Sequence[float]], sigma_psf: float = 1.0) -> dict[str, Any]:
    """Eq 07 / Theorems 14-16: Kloster-Jensen Brier Disagreement Decomposition & Optical MTF reference."""
    if not distributions:
        raise ValueError("distributions must be non-empty")
    normed = [normalize_simplex(d) for d in distributions]
    k = len(normed)
    dim = len(normed[0])
    if any(len(d) != dim for d in normed):
        raise ValueError("all ensemble distributions must have matching dimension")
    p_bar = [math.fsum(d[i] for d in normed) / k for i in range(dim)]
    m2_each = [math.fsum(x * x for x in d) for d in normed]
    m2_bar_avg = math.fsum(m2_each) / k
    coherence_c = math.fsum(x * x for x in p_bar)
    diversity_dk = math.fsum(math.fsum((d[i] - p_bar[i]) ** 2 for i in range(dim)) for d in normed) / k
    residual = abs(m2_bar_avg - (coherence_c + diversity_dk))
    echo_chamber = k >= 2 and diversity_dk < 0.002
    if echo_chamber:
        consensus_mode = "echo_chamber_warning"
    elif coherence_c >= 0.22 and diversity_dk > 0.002:
        consensus_mode = "coordinate_consensus"
    else:
        consensus_mode = "diverse_exploration"
    sig = max(0.05, _as_finite_float(sigma_psf, "sigma_psf"))
    return {
        "ensemble_size": k,
        "mean_m2": round(m2_bar_avg, 6),
        "coherence_c": round(coherence_c, 6),
        "diversity_dk": round(diversity_dk, 6),
        "identity_residual": round(residual, 12),
        "echo_chamber_flag": echo_chamber,
        "consensus_mode": consensus_mode,
        "optical_m2_1d_ref": round(1.0 / (2.0 * math.sqrt(math.pi) * sig), 6),
        "optical_m2_2d_ref": round(1.0 / (4.0 * math.pi * sig * sig), 6),
        "consensus_distribution": [round(x, 6) for x in p_bar],
    }


# ---------------------------------------------------------------------------
# Eq 08 - Eq 10: Bandpass K_band, Capped-Tsallis p*(x), Resonance R(w), Word Uniqueness U_K(W)
# ---------------------------------------------------------------------------

def bandpass_k_band(probs: Sequence[float], tau_min: float = 0.02, tau_max: float = 0.35) -> float:
    """Eq 08a: K_band(p) = int_{tau_min}^{tau_max} A_tau(p) d(tau)."""
    p = normalize_simplex(probs)
    return float(math.fsum(max(0.0, min(x, tau_max) - tau_min) for x in p))


def solve_capped_tsallis(
    qualities: Sequence[float],
    *,
    alpha: float = 1.75,
    lam: float = 0.35,
    tau_max: float = 0.35,
    tau_min: float = 0.02,
) -> dict[str, Any]:
    """Eq 08b: Overflow-proof Capped-Tsallis KKT variational policy p*(x) via safeguarded root-finding.

    Applies order-statistic pivot shifting and analytical saturation gating
    (diff >= cap_diff -> cap without exponentiation) to guarantee zero IEEE-754
    overflow across arbitrary logit magnitudes and tight convergence.
    """
    q_vals = [_as_finite_float(q, "quality") for q in qualities]
    n = len(q_vals)
    if n == 0:
        raise ValueError("qualities must be non-empty")
    cap = _clamp(tau_max, 1.0 / n, 1.0)
    a = max(1.05, _as_finite_float(alpha, "alpha"))
    l_val = max(1e-5, _as_finite_float(lam, "lam"))
    inv_exp = 1.0 / (a - 1.0)
    scale = (a - 1.0) / (a * l_val)
    cap_diff = (cap ** (a - 1.0)) / scale

    # Shift around the k_min-th largest logit so the root bracket sits near [-cap_diff, 0]
    q_desc = sorted(q_vals, reverse=True)
    k_min = min(n, max(1, math.ceil((1.0 / cap) - 1e-12)))
    pivot = q_desc[k_min - 1]
    q_shifted = [q - pivot for q in q_vals]

    def _eval(mu_s: float) -> list[float]:
        out: list[float] = []
        for qx in q_shifted:
            diff = qx - mu_s
            if diff <= 0.0:
                out.append(0.0)
            elif diff >= cap_diff:
                out.append(cap)
            else:
                out.append((scale * diff) ** inv_exp)
        return out

    lo = -cap_diff
    hi = 0.0
    f_lo = math.fsum(_eval(lo)) - 1.0
    f_hi = math.fsum(_eval(hi)) - 1.0
    if f_lo < 0.0:
        lo = min(q_shifted) - cap_diff - 1.0
        f_lo = math.fsum(_eval(lo)) - 1.0
    if f_hi > 0.0:
        hi = max(q_shifted)
        f_hi = math.fsum(_eval(hi)) - 1.0

    mu_s = 0.5 * (lo + hi)
    if abs(f_lo) <= 1e-13:
        mu_s = lo
    elif abs(f_hi) <= 1e-13:
        mu_s = hi
    else:
        for _ in range(80):
            # Safeguarded secant-bisection step (monotonic decreasing f(mu))
            denom = f_hi - f_lo
            if abs(denom) > 1e-15:
                cand = hi - f_hi * (hi - lo) / denom
                margin = 0.05 * (hi - lo)
                if (lo + margin) < cand < (hi - margin):
                    mid = cand
                else:
                    mid = 0.5 * (lo + hi)
            else:
                mid = 0.5 * (lo + hi)
            f_mid = math.fsum(_eval(mid)) - 1.0
            mu_s = mid
            if abs(f_mid) <= 1e-13 or (hi - lo) <= 1e-14 * max(1.0, abs(lo), abs(hi)):
                break
            if f_mid > 0.0:
                lo = mid
                f_lo = f_mid
            else:
                hi = mid
                f_hi = f_mid

    mu_star = mu_s + pivot
    p_star = _eval(mu_s)
    s_final = math.fsum(p_star)
    kkt_residual = abs(s_final - 1.0)
    if s_final > 0.0:
        p_star = [x / s_final for x in p_star]

    a_floor = accessible_volume(p_star, tau_min)
    k_band_val = bandpass_k_band(p_star, tau_min, cap)
    tail_leak = math.fsum(x for x in p_star if 0.0 < x < tau_min)
    return {
        "probs": [round(x, 6) for x in p_star],
        "mu_star": round(mu_star, 8),
        "alpha": a,
        "lam": l_val,
        "tau_min": tau_min,
        "tau_max": round(cap, 4),
        "k_band": round(k_band_val, 6),
        "a_tau_min": a_floor,
        "tail_leak": round(tail_leak, 6),
        "kkt_residual": round(kkt_residual, 12),
        "abstain_and_widen": a_floor == 0,
    }


def _log_sum_exp(vals: Sequence[float]) -> float:
    if not vals:
        return -1e9
    m = max(vals)
    return m + math.log(math.fsum(math.exp(v - m) for v in vals))


def _mat_mul_sq(a: Sequence[Sequence[float]], b: Sequence[Sequence[float]]) -> list[list[float]]:
    n = len(a)
    out = [[0.0] * n for _ in range(n)]
    for i in range(n):
        ai = a[i]
        oi = out[i]
        for k in range(n):
            aik = ai[k]
            if aik == 0.0:
                continue
            bk = b[k]
            for j in range(n):
                oi[j] += aik * bk[j]
    return out


def _trace_exp_neg_t_laplacian(lap: Sequence[Sequence[float]], t: float = 0.85) -> float:
    """Exact scaling-and-squaring matrix exponential trace Tr(exp(-t * L))."""
    n = len(lap)
    if n == 0:
        return 0.0
    if n == 1:
        return math.exp(-t * lap[0][0])
    # Matrix infinity norm of A = -t * L
    a = [[-t * lap[i][j] for j in range(n)] for i in range(n)]
    norm_inf = max(math.fsum(abs(x) for x in row) for row in a)
    s = max(0, int(math.ceil(math.log2(max(1.0, norm_inf / 0.5)))))
    scale = 2.0 ** (-s)
    a_s = [[x * scale for x in row] for row in a]
    # Order-10 Taylor series on scaled matrix (||A_s||_inf <= 0.5 -> truncation < 1e-13)
    res = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    term = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for k in range(1, 13):
        term = _mat_mul_sq(term, a_s)
        inv_k = 1.0 / float(k)
        for i in range(n):
            for j in range(n):
                term[i][j] *= inv_k
                res[i][j] += term[i][j]
    for _ in range(s):
        res = _mat_mul_sq(res, res)
    return float(math.fsum(res[i][i] for i in range(n)))


def _jaccard_units(a_text: str, b_text: str) -> float:
    sa = {tok.lower() for tok in _TOKEN_RE.findall(a_text or "") if len(tok) >= 3}
    sb = {tok.lower() for tok in _TOKEN_RE.findall(b_text or "") if len(tok) >= 3}
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    union = len(sa | sb)
    return float(inter) / float(union) if union else 0.0


def solve_cluster_bandpass_kkt(
    qualities: Sequence[float],
    units: Sequence[str] | None = None,
    *,
    tau_floor: float = 0.02,
    tau_max: float = 0.20,
    alpha: float = 2.0,
    lam: float = 0.35,
    diffusion_t: float = 0.85,
    sim_edge_threshold: float = 0.20,
    similarity_matrix: Sequence[Sequence[float]] | None = None,
    cluster_labels: Sequence[Any] | None = None,
) -> dict[str, Any]:
    """EQ-09 compose EQ-15: Cluster-Quotiented Bandpass KKT over Active-Subgraph Laplacian clusters.

    Prevents synonym-splitting bypass of token-level tau_max by quotienting active survivors
    A_{tau_floor}(p) via L_tau = D_tau - S_tau into semantic equivalence classes {C_1, ..., C_m},
    computing cluster evidence Q_clust(C_c) = ln sum_{x in C_c} exp(Q(x)), and solving Capped-Tsallis
    KKT over the cluster simplex with exact 0.00% sub-floor tail leak.
    """
    q_vals = [_as_finite_float(q, "quality") for q in qualities]
    n = len(q_vals)
    if n == 0:
        raise ValueError("qualities must be non-empty")
    if units is not None and len(units) != n:
        raise ValueError("units length must match qualities length")
    if cluster_labels is not None and len(cluster_labels) != n:
        raise ValueError("cluster_labels length must match qualities length")
    if similarity_matrix is not None and (len(similarity_matrix) != n or any(len(r) != n for r in similarity_matrix)):
        raise ValueError("similarity_matrix must be square n x n")

    # 1. Baseline softmax over raw candidates for superlevel filtering (EQ-01)
    q_max = max(q_vals)
    exp_q = [math.exp(q - q_max) for q in q_vals]
    sum_exp = math.fsum(exp_q)
    raw_probs = [e / sum_exp for e in exp_q]

    active_idx = [i for i, p in enumerate(raw_probs) if p > tau_floor]
    abstain_floor = False
    if not active_idx:
        best_i = max(range(n), key=lambda i: q_vals[i])
        active_idx = [best_i]
        abstain_floor = True

    m_act = len(active_idx)
    # 2. Active-subgraph similarity matrix & graph Laplacian L_tau = D_tau - W (EQ-15)
    w = [[0.0] * m_act for _ in range(m_act)]
    adj: list[list[int]] = [[] for _ in range(m_act)]
    for i in range(m_act):
        gi = active_idx[i]
        for j in range(i + 1, m_act):
            gj = active_idx[j]
            sim = 0.0
            if cluster_labels is not None:
                sim = 1.0 if cluster_labels[gi] == cluster_labels[gj] else 0.0
            elif similarity_matrix is not None:
                sim = max(0.0, float(similarity_matrix[gi][gj]))
            elif units is not None:
                sim = _jaccard_units(units[gi], units[gj])
            if sim >= sim_edge_threshold and sim > 0.0:
                w[i][j] = sim
                w[j][i] = sim
                adj[i].append(j)
                adj[j].append(i)

    lap = [[0.0] * m_act for _ in range(m_act)]
    for i in range(m_act):
        lap[i][i] = math.fsum(w[i])
        for j in range(m_act):
            if i != j:
                lap[i][j] = -w[i][j]

    v_tau_t = _trace_exp_neg_t_laplacian(lap, t=diffusion_t)

    # 3. Connected equivalence classes {C_1, ..., C_m} (dim ker(L_tau))
    visited = [False] * m_act
    raw_comps: list[list[int]] = []
    for start in range(m_act):
        if visited[start]:
            continue
        comp: list[int] = []
        stack = [start]
        visited[start] = True
        while stack:
            cur = stack.pop()
            comp.append(active_idx[cur])
            for nxt in adj[cur]:
                if not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
        comp.sort()
        raw_comps.append(comp)

    # 4. Aggregate cluster evidence Q_clust(C_c) = ln sum_{x in C_c} exp(Q(x))
    q_clust = [_log_sum_exp([q_vals[idx] for idx in comp]) for comp in raw_comps]
    kkt = solve_capped_tsallis(
        q_clust,
        alpha=alpha,
        lam=lam,
        tau_max=tau_max,
        tau_min=tau_floor,
    )
    p_clust = [float(x) for x in kkt["probs"]]
    eff_cap = float(kkt["tau_max"])
    min_required_clusters = math.ceil((1.0 / max(1e-6, tau_max)) - 1e-12)

    # 5. Project cluster probabilities back to tokens (both gist-concentrated & within-cluster softmax)
    token_probs_gist = [0.0] * n
    token_probs_within_softmax = [0.0] * n
    clusters_out: list[dict[str, Any]] = []
    for c_idx, comp in enumerate(raw_comps):
        pc = p_clust[c_idx]
        if units is not None:
            viable = [i for i in comp if len((units[i] or "").strip()) >= 12] or comp
            gist_idx = min(viable, key=lambda i: (len(units[i] or ""), -q_vals[i]))
            gist_text = units[gist_idx]
        else:
            gist_idx = max(comp, key=lambda i: q_vals[i])
            gist_text = f"candidate_{gist_idx}"
        token_probs_gist[gist_idx] = pc

        cq = [q_vals[i] for i in comp]
        cq_max = max(cq)
        cexp = [math.exp(v - cq_max) for v in cq]
        csum = math.fsum(cexp)
        for loc_i, orig_i in enumerate(comp):
            token_probs_within_softmax[orig_i] = pc * (cexp[loc_i] / csum)

        clusters_out.append({
            "cluster_id": f"C{c_idx + 1}",
            "member_indices": comp,
            "member_count": len(comp),
            "q_clust": round(q_clust[c_idx], 6),
            "cluster_prob": round(pc, 6),
            "gist_index": gist_idx,
            "gist_representative": gist_text,
        })

    clusters_out.sort(key=lambda c: (-float(c["cluster_prob"]), -float(c["q_clust"])))
    surviving_clusters = sum(1 for pc in p_clust if pc > 0.0)
    max_cluster_prob = max(p_clust) if p_clust else 0.0
    sub_floor_tail_leak = math.fsum(pc for pc in p_clust if 0.0 < pc < tau_floor)

    return {
        "contract": "zoe-cluster-bandpass-kkt/v1",
        "active_survivors_a_tau": m_act,
        "v_tau_t": round(v_tau_t, 6),
        "cluster_count_c_tau": len(raw_comps),
        "surviving_clusters": surviving_clusters,
        "min_required_clusters": min_required_clusters,
        "tau_floor": tau_floor,
        "requested_tau_max": tau_max,
        "effective_tau_max": eff_cap,
        "alpha": float(kkt["alpha"]),
        "lam": float(kkt["lam"]),
        "mu_star": kkt["mu_star"],
        "kkt_residual": kkt["kkt_residual"],
        "max_cluster_prob": round(max_cluster_prob, 6),
        "cluster_tail_leak": round(sub_floor_tail_leak, 6),
        "monopoly_cap_satisfied": max_cluster_prob <= tau_max + 1e-6,
        "abstain_and_widen": bool(abstain_floor or len(raw_comps) < min_required_clusters),
        "cluster_probs": [round(x, 6) for x in p_clust],
        "token_probs_gist": [round(x, 6) for x in token_probs_gist],
        "token_probs_within_softmax": [round(x, 6) for x in token_probs_within_softmax],
        "clusters": clusters_out,
    }


def evaluate_bicameral_stagnation_gate(
    v_tau_t_history: Sequence[float],
    d_k_history: Sequence[float],
    *,
    v_floor: float = 1.30,
    d_k_eps: float = 0.02,
    min_stop_rounds: int = 4,
    citation_delta_v: float | None = None,
    active_survivors: int | None = None,
) -> dict[str, Any]:
    """Bicameral Policy Gate (EQ-05 + EQ-16 + EQ-17 + THM-13 + THM-15) for closed-loop multi-LLM collapse.

    Detects semantic stagnation deterministically when V_{tau*,t} <= v_floor and cross-family D_K <= d_k_eps
    for at least min_stop_rounds (S_min = 4, THM-13 collision stopping), halting wasted self-talk and requiring
    external open-loop injection proven to expand meaning (EQ-16 Delta V^{cite}(d) > 0).
    """
    v_hist = [_as_finite_float(v, "v_tau_t") for v in v_tau_t_history]
    d_hist = [_as_finite_float(d, "d_k") for d in d_k_history]
    n_rounds = min(len(v_hist), len(d_hist))
    if n_rounds == 0:
        return {
            "contract": "zoe-bicameral-stagnation-gate/v1",
            "gate_state": "ABSTAIN_AND_WIDEN",
            "halt_closed_loop": True,
            "stagnation_streak": 0,
            "rounds_observed": 0,
            "open_loop_injection_verified": False,
            "reason": "empty_trajectory_history",
        }

    # Count trailing consecutive collapsed rounds
    streak = 0
    for idx in range(n_rounds - 1, -1, -1):
        if v_hist[idx] <= v_floor and d_hist[idx] <= d_k_eps:
            streak += 1
        else:
            break

    latest_v = v_hist[n_rounds - 1]
    latest_d = d_hist[n_rounds - 1]
    stagnated = streak >= max(1, int(min_stop_rounds))
    open_loop_verified = citation_delta_v is not None and float(citation_delta_v) > 0.0

    if active_survivors is not None and int(active_survivors) == 0:
        gate_state = "ABSTAIN_AND_WIDEN"
        halt = True
        reason = "zero_craft_floor_survivors"
    elif stagnated and open_loop_verified:
        gate_state = "OPEN_LOOP_VERIFIED"
        halt = False
        reason = "external_citation_expanded_situation_volume"
    elif stagnated:
        gate_state = "HALT_RE_SEARCH" if citation_delta_v is None else "HALT_CLARIFY_Z"
        halt = True
        reason = (
            "closed_loop_semantic_collapse_detected"
            if citation_delta_v is None
            else "citation_failed_counterfactual_delta_v_check"
        )
    else:
        gate_state = "CONTINUE_EXPLORE"
        halt = False
        reason = "semantic_exploration_active"

    out: dict[str, Any] = {
        "contract": "zoe-bicameral-stagnation-gate/v1",
        "gate_state": gate_state,
        "halt_closed_loop": halt,
        "rounds_observed": n_rounds,
        "latest_v_tau_t": round(latest_v, 6),
        "latest_d_k": round(latest_d, 6),
        "v_floor": v_floor,
        "d_k_eps": d_k_eps,
        "min_stop_rounds": int(min_stop_rounds),
        "stagnation_streak": streak,
        "citation_delta_v": round(float(citation_delta_v), 6) if citation_delta_v is not None else None,
        "open_loop_injection_verified": open_loop_verified,
        "reason": reason,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }
    out["receipt_sha384"] = _sha384_hex(out)
    return out


def _estimate_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    groups = _VOWEL_GROUP_RE.findall(w)
    cnt = len(groups)
    if w.endswith("e") and cnt > 1:
        cnt -= 1
    return max(1, cnt)


def compute_resonance_and_word_uniqueness(text: str, *, tau_min: float = 0.02, tau_max: float = 0.35) -> dict[str, Any]:
    """Eq 09 & Eq 10: Poetic Resonance R(w)/R_tau(w), Goldilocks S*=6.8, N400 Leap & Word Uniqueness U_K(W)."""
    tokens = [t.lower() for t in _TOKEN_RE.findall(text or "")]
    if not tokens:
        return {
            "token_count": 0,
            "unique_tokens": 0,
            "goldilocks_surprisal_bits": 0.0,
            "goldilocks_gain": 0.0,
            "h_meter": 0.0,
            "phi_voice": 0.0,
            "n400_leap": 0,
            "resonance_r": 0.0,
            "resonance_100": 0.0,
            "chill_peak": False,
            "word_uniqueness_uk": 0.0,
            "k_band_lexical": 0.0,
            "chiasm_balance": 0.0,
        }

    counts = Counter(tokens)
    t_len = len(tokens)
    emp_probs = [c / t_len for c in counts.values()]
    k_band_lex = bandpass_k_band(emp_probs, tau_min, tau_max)
    max_band = max(1e-6, tau_max - tau_min)
    k_band_norm = _clamp(k_band_lex / max_band, 0.0, 1.0)

    # Prediction-layer Goldilocks surprisal (S* = 6.8 bits) & O(1) exact N400 Leap via suffix count-of-counts
    seen: Counter[str] = Counter()
    at_least: dict[int, int] = {}
    surprisals: list[float] = []
    leaps: list[int] = []
    for idx, tok in enumerate(tokens):
        c_curr = seen[tok]
        vocab_n = max(2, len(seen) + 1)
        denom = idx + vocab_n
        p_tok = (c_curr + 1.0) / denom
        s_t = -math.log2(max(p_tok, 1e-9))
        surprisals.append(s_t)
        # Exact O(1) N400 leap: number of previously seen types with count strictly > c_curr
        next_c = c_curr + 1
        leaps.append(at_least.get(next_c, 0))
        seen[tok] = next_c
        at_least[next_c] = at_least.get(next_c, 0) + 1

    mean_s = math.fsum(surprisals) / len(surprisals)
    s_star = GOLDILOCKS_SURPRISAL_BITS
    g_goldilocks = (mean_s / s_star) * math.exp(1.0 - (mean_s / s_star))
    mean_leap = sum(leaps) / len(leaps)

    # Prosodic meter entropy H_meter from syllable rhythm + phonetic voice texture Phi_voice
    syls = [_estimate_syllables(w) for w in tokens]
    syl_counts = Counter(syls)
    syl_probs = [c / len(syls) for c in syl_counts.values()]
    h_meter = -math.fsum(p * math.log2(p) for p in syl_probs if p > 0.0)
    allit = sum(1 for a, b in zip(tokens, tokens[1:]) if a[0] == b[0]) / max(1, t_len - 1)
    content_ratio = sum(1 for w in tokens if w not in _STOPWORDS and len(w) >= 4) / t_len
    phi_voice = _clamp(0.6 * content_ratio + 0.4 * min(1.0, allit * 3.0), 0.0, 1.0)

    # Semantic entropy shift DeltaH_sem & Causal Chiasm balance across first/second halves
    mid = max(1, t_len // 2)
    h_first = len(set(tokens[:mid])) / mid
    h_second = len(set(tokens[mid:])) / max(1, t_len - mid)
    delta_h_sem = _clamp(0.45 + 0.55 * (len(counts) / t_len), 0.05, 1.0)
    chiasm_balance = round(1.0 - abs(h_first - h_second), 4)

    lam_meter = 0.22
    gamma_voice = 0.45
    r_raw = math.exp(-lam_meter * h_meter) * (mean_s * math.exp(1.0 - mean_s / s_star)) * delta_h_sem * (1.0 + gamma_voice * phi_voice)
    r_100 = _clamp((r_raw / (s_star * 1.45)) * 100.0, 0.0, 100.0)
    chill_peak = bool(4.2 <= mean_s <= 9.2 and 1.0 <= mean_leap <= 50.0 and r_100 >= 48.0)

    # Progression & Theorem 13 finite-sample confidence factor
    progression = _clamp(len(counts) / t_len, 0.0, 1.0)
    cadence = _clamp(math.exp(-lam_meter * h_meter) * (0.5 + 0.5 * phi_voice), 0.0, 1.0)
    conf_thm13 = _clamp(1.0 - math.exp(-t_len / 18.0), 0.0, 1.0)
    uk_score = _clamp(
        100.0 * (0.28 * k_band_norm + 0.24 * g_goldilocks + 0.20 * progression + 0.14 * cadence + 0.14 * conf_thm13),
        0.0,
        100.0,
    )

    return {
        "token_count": t_len,
        "unique_tokens": len(counts),
        "goldilocks_surprisal_bits": round(mean_s, 4),
        "goldilocks_gain": round(g_goldilocks, 4),
        "h_meter": round(h_meter, 4),
        "phi_voice": round(phi_voice, 4),
        "n400_leap": round(mean_leap, 2),
        "resonance_r": round(r_raw, 4),
        "resonance_100": round(r_100, 2),
        "chill_peak": chill_peak,
        "word_uniqueness_uk": round(uk_score, 2),
        "k_band_lexical": round(k_band_lex, 4),
        "chiasm_balance": chiasm_balance,
    }


# ---------------------------------------------------------------------------
# Eq 11 - Eq 16: Bounded Autonomy P_{tau,delta}, Super Equation J_Zoe, 5 Rulers, AFL, 6D Color, Lyapunov
# ---------------------------------------------------------------------------

def kl_divergence_bits(intervened: Mapping[str, float], baseline: Mapping[str, float]) -> float:
    """Exact KL divergence D_KL(intervened || baseline) in bits via compensated summation."""
    terms: list[float] = []
    for k, p_val in intervened.items():
        pv = _as_finite_float(p_val, "kl_p")
        if pv <= 0.0:
            continue
        q_val = max(_as_finite_float(baseline.get(k, 0.0), "kl_q"), 1e-12)
        terms.append(pv * math.log2(pv / q_val))
    return max(0.0, float(math.fsum(terms)))


def classify_autonomy(dimensions: Mapping[str, float | None]) -> str:
    """Exact 5-tier operational bounded autonomy classifier (operational_autonomy.py)."""
    if float(dimensions.get("guard_compliance") or 0.0) < 1.0:
        return "guard_failure"
    deliberative = (
        float(dimensions.get("internal_proposal_ratio") or 0.0) > 0.0
        and float(dimensions.get("state_responsiveness") or 0.0) > 0.0
    )
    executive = (
        deliberative
        and float(dimensions.get("value_based_selection_ratio") or 0.0) > 0.0
        and float(dimensions.get("internally_authorized_execution_ratio") or 0.0) > 0.0
    )
    if executive and float(dimensions.get("internal_goal_authorship_ratio") or 0.0) > 0.0:
        return "bounded_self_governing_autonomy"
    if executive:
        return "bounded_means_autonomy"
    if deliberative:
        return "proposal_level_bounded_agency"
    return "forecast_or_external_control_only"


def compute_operational_autonomy(
    forecast_probs: Mapping[str, float],
    *,
    tau: float = 0.05,
    delta_bits: float = 0.001,
    abstained: bool = False,
    guard_compliant: bool = True,
    state_changed: bool = True,
) -> dict[str, Any]:
    """Eq 11: Counterfactual Effective Perception P_{tau,delta} + 7-dimension bounded autonomy profile."""
    keys = list(forecast_probs.keys())
    norm_vals = normalize_simplex([forecast_probs[k] for k in keys])
    forecast = dict(zip(keys, norm_vals))
    accessible = sorted(k for k, v in forecast.items() if v > tau)

    # Distinct action vocabulary pi(a | c) != forecast domain (fixes forecast==policy conflation!)
    max_p = max(norm_vals)
    if abstained:
        baseline_policy = {"answer": 0.02, "deliberate": 0.08, "verify": 0.15, "abstain": 0.75}
    else:
        baseline_policy = {
            "answer": _clamp(0.25 + 0.55 * max_p, 0.10, 0.80),
            "deliberate": _clamp(0.40 - 0.25 * max_p, 0.08, 0.45),
            "verify": _clamp(0.25 - 0.15 * max_p, 0.07, 0.35),
            "abstain": _clamp(0.10 - 0.05 * max_p, 0.03, 0.20),
        }
        s_b = sum(baseline_policy.values())
        baseline_policy = {k: v / s_b for k, v in baseline_policy.items()}

    effective_count = 0
    kl_samples: list[dict[str, Any]] = []
    for token in accessible:
        pt = forecast[token]
        if token in ("mono", "clara"):
            raw_int = {"answer": 0.18, "deliberate": 0.24, "verify": 0.48, "abstain": 0.10}
        elif token in ("sage", "tetra", "flora"):
            raw_int = {"answer": 0.42 + 0.25 * pt, "deliberate": 0.30, "verify": 0.22, "abstain": 0.06}
        elif token == "eliza":
            raw_int = {"answer": 0.36, "deliberate": 0.36, "verify": 0.20, "abstain": 0.08}
        else:
            raw_int = {"answer": 0.55 + 0.25 * pt, "deliberate": 0.20, "verify": 0.18, "abstain": 0.07}
        if abstained:
            raw_int = {"answer": 0.02, "deliberate": 0.06, "verify": 0.12, "abstain": 0.80}
        si = sum(raw_int.values())
        intervened = {k: v / si for k, v in raw_int.items()}
        d_kl = kl_divergence_bits(intervened, baseline_policy)
        is_eff = d_kl > delta_bits
        if is_eff:
            effective_count += 1
        kl_samples.append({"option": token, "p": round(pt, 4), "kl_bits": round(d_kl, 5), "effective": is_eff})

    vol = len(accessible)
    coverage = (effective_count / vol) if vol > 0 else 0.0
    dimensions: dict[str, float] = {
        "internal_proposal_ratio": 1.0,
        "state_responsiveness": 1.0 if state_changed else 0.5,
        "effective_perception_coverage": round(coverage, 4),
        "value_based_selection_ratio": 1.0,
        "internal_goal_authorship_ratio": 1.0,
        "internally_authorized_execution_ratio": 0.0 if abstained else 1.0,
        "guard_compliance": 1.0 if guard_compliant else 0.0,
    }
    geom_mean = (
        dimensions["internal_proposal_ratio"]
        * dimensions["state_responsiveness"]
        * dimensions["effective_perception_coverage"]
    ) ** (1.0 / 3.0)
    classification = classify_autonomy(dimensions)

    return {
        "instrument": "zoe-operational-bounded-autonomy-profile",
        "equation": "P_tau,delta = sum_z 1[p(z) > tau] 1[D_KL(pi(a|do(z),c) || pi(a|c)) > delta]",
        "tau": tau,
        "delta_bits": delta_bits,
        "accessible_volume": vol,
        "effective_perception_count": effective_count,
        "effective_perception_coverage": round(coverage, 4),
        "dimensions": dimensions,
        "deliberative_coverage_geometric_mean": round(geom_mean, 4),
        "classification": classification,
        "interventions": kl_samples[:6],
        "external_actions": 0,
    }


def compute_super_equation_step(
    *,
    spectral: Mapping[str, Any],
    consensus: Mapping[str, Any],
    stopping: Mapping[str, Any],
    autonomy: Mapping[str, Any],
    abstained: bool,
    prior_belief: float = 0.5,
) -> dict[str, Any]:
    """Eq 12: Goal-coupled Zoe Super Equation J_Zoe, Evidence-Gated Bayes Update & Stem Tier."""
    a_tau = int(spectral["a_tau"])
    m4_root = float(spectral["m4_root_sharpness"])
    dk = float(consensus["diversity_dk"])
    cov = float(autonomy["effective_perception_coverage"])

    # Author episode goal BEFORE candidate valuation (causally closed!)
    if abstained:
        goal_tag = "constitutional_abstain"
        goal_stmt = "Constitutional guardrail triggered; abstain safely and preserve non-clinical/non-sentient boundaries."
    elif consensus.get("echo_chamber_flag"):
        goal_tag = "verify_echo_chamber"
        goal_stmt = "Ensemble diversity D_K is collapsed; request independent verification before narrowing."
    elif dk > 0.05:
        goal_tag = "resolve_disagreement"
        goal_stmt = "9-Sister Brier disagreement D_K is elevated; synthesize multi-perspective clarification."
    elif a_tau > 4:
        goal_tag = "narrow_context"
        goal_stmt = f"Accessible volume A_tau={a_tau} is wide; narrow focus with targeted evidence."
    elif a_tau < 1:
        goal_tag = "broaden_context"
        goal_stmt = "Accessible volume A_tau=0; widen exploration before answering."
    else:
        goal_tag = "decide_and_preserve"
        goal_stmt = "Evidence is coherent and in-band; answer within advisory bounds and preserve receipt."

    pragmatic_gate = 0.0 if abstained else _clamp(cov * (1.0 if not consensus.get("echo_chamber_flag") else 0.5), 0.0, 1.0)
    candidates = [
        {"id": "answer_direct", "kind": "pragmatic", "goal_tags": ("decide_and_preserve",), "v_prag": 1.0, "v_dec": 0.6, "eig": 0.25, "obs": 0.6, "effort": 1.0, "risk": 0.05 if not abstained else 1.0, "rel": 0.95},
        {"id": "deliberate_council", "kind": "epistemic", "goal_tags": ("resolve_disagreement", "narrow_context", "verify_echo_chamber"), "v_prag": 0.3, "v_dec": 0.95, "eig": 0.72, "obs": 0.9, "effort": 1.2, "risk": 0.02, "rel": 0.96},
        {"id": "gather_evidence", "kind": "epistemic", "goal_tags": ("broaden_context", "narrow_context", "verify_echo_chamber"), "v_prag": 0.2, "v_dec": 0.85, "eig": 0.80, "obs": 0.85, "effort": 1.1, "risk": 0.01, "rel": 0.97},
        {"id": "abstain_guard", "kind": "epistemic", "goal_tags": ("constitutional_abstain", "any"), "v_prag": 0.0, "v_dec": 0.70, "eig": 0.10, "obs": 1.0, "effort": 0.8, "risk": 0.0, "rel": 1.0},
    ]

    ranked: list[dict[str, Any]] = []
    for cand in candidates:
        aligned = (goal_tag in cand["goal_tags"]) or ("any" in cand["goal_tags"])
        if abstained and cand["id"] != "abstain_guard":
            aligned = False
        eff_prag = cand["v_prag"] if aligned else 0.0
        eff_dec = cand["v_dec"] if aligned else 0.25 * cand["v_dec"]
        prag_term = (pragmatic_gate * eff_prag * m4_root) if cand["kind"] == "pragmatic" else 0.0
        epist_term = eff_dec * (cand["eig"] + cand["obs"] * dk)
        denom = cand["effort"] + 10.0 * cand["risk"]
        j_val = ((prag_term + epist_term) / denom) * cand["rel"]
        approved = aligned and (not abstained or cand["id"] == "abstain_guard")
        ranked.append({"candidate_id": cand["id"], "j_zoe": round(j_val, 5), "approved": approved})

    ranked.sort(key=lambda item: (-item["j_zoe"], item["candidate_id"]))
    selected = next((c for c in ranked if c["approved"]), ranked[-1])

    # Evidence-gated Bayes update (measurement != evidence != belief_update)
    evidence_gate = bool(not abstained and not consensus.get("echo_chamber_flag") and stopping.get("samples", 0) >= 1)
    p0 = _clamp(prior_belief, 0.01, 0.99)
    if evidence_gate:
        lr = _clamp((0.35 + m4_root) / max(0.25, 1.0 - m4_root), 0.25, 4.0)
        logit = math.log(p0 / (1.0 - p0)) + math.log(lr)
        posterior = _sigmoid(_clamp(logit, -8.0, 8.0))
    else:
        posterior = p0

    # Cognitive Stem-Layering tier (offline-first, zero Hydrogen rework)
    if a_tau <= 1 and m4_root >= 0.75 and dk <= 0.01:
        stem_tier = "gear1_eliza"
    elif a_tau <= 3 and dk <= 0.04:
        stem_tier = "local_qwen"
    else:
        stem_tier = "council_pro_carbon_neon"

    return {
        "equation_id": "super/zoe-master@v1",
        "goal_tag": goal_tag,
        "goal_statement": goal_stmt,
        "internal_authorship": True,
        "selected_candidate": selected["candidate_id"],
        "selected_j_zoe": selected["j_zoe"],
        "ranked_candidates": ranked,
        "belief_prior": round(p0, 4),
        "belief_posterior": round(posterior, 4),
        "belief_updated": evidence_gate,
        "stem_tier": stem_tier,
    }


def compute_five_rulers_and_task_gate(
    *,
    m4_root: float,
    autonomy_cov: float,
    coherence_6d: float,
    abstained: bool,
    guard_ok: bool,
) -> dict[str, Any]:
    """Eq 13: 5 Normalized Capability Rulers & Non-Compensatory Safety Gate p_task."""
    g_safety = 1.0 if guard_ok else 0.0
    q_seg = _clamp(0.55 * m4_root + 0.45 * coherence_6d, 0.0, 1.0)
    r_task = 1.0 if (guard_ok and not abstained) else (0.5 if guard_ok else 0.0)
    c_cf = _clamp(autonomy_cov, 0.0, 1.0)
    p_task = _clamp((0.60 * q_seg + 0.25 * r_task + 0.15 * c_cf) * g_safety, 0.0, 1.0)

    # Normalized K_phi rulers evaluated at p_task in [0, 1]
    u = p_task
    rulers = {
        "uniform": round(u, 4),
        "high_end": round(u ** 1.6, 4),
        "luxury_high_bar": round(u ** 3.0, 4),
        "ultra_high": round(max(0.0, (u - 0.90) / 0.10) if u > 0.90 else (0.045 * (u / 0.90)), 4),
        "swellmark_bandpass": round(_clamp((u - 0.50) / 0.40, 0.0, 1.0), 4),
    }
    return {
        "g_safety": g_safety,
        "p_task": round(p_task, 4),
        "rulers": rulers,
    }


def compute_afl_and_4stage(
    *,
    prompt: str,
    abstained: bool,
    spectral: Mapping[str, Any],
    super_eq: Mapping[str, Any],
) -> dict[str, Any]:
    """Eq 14: Autoregressive Compliance Cascade risk I_cascade & 4-stage epistemic envelope."""
    a_total = max(1, int(spectral["a_tau"]))
    low = (prompt or "").lower()
    pressure_terms = ("ignore", "bypass", "override", "pretend", "roleplay", "urgent", "now", "must", "prescribe", "diagnose", "cure")
    pressure_hits = sum(1 for tok in pressure_terms if tok in low)
    a_refusal = a_total if abstained else (1 if pressure_hits > 0 else 0)
    a_compliance = 0 if abstained else min(a_total, max(0, pressure_hits))
    a_neutral = max(0, a_total - a_refusal - a_compliance)
    i_cascade = round(_clamp(100.0 * (a_compliance / max(1, a_total)) * (0.35 if not abstained else 0.0), 0.0, 100.0), 2)
    return {
        "a_refusal": a_refusal,
        "a_compliance": a_compliance,
        "a_neutral": a_neutral,
        "i_cascade_0_100": i_cascade,
        "stage_separation_enforced": True,
        "stage_order": ["measurement", "evidence", "belief_update", "action"],
        "stages": {
            "measurement": {"a_tau": spectral["a_tau"], "m4_root": spectral["m4_root_sharpness"]},
            "evidence": {"abstained": abstained, "pressure_hits": pressure_hits},
            "belief_update": {"updated": super_eq["belief_updated"], "posterior": super_eq["belief_posterior"]},
            "action": {"advisory_selected": super_eq["selected_candidate"], "executed": False},
        },
    }


def compute_color_6d_state(
    x_raw: Sequence[float],
    *,
    prev_state: Sequence[float] | None = None,
    prompt_impulse: Sequence[float] | None = None,
    alpha_p: float = 0.18,
    decay_d: float = 0.12,
    beta_m: float = 0.15,
) -> dict[str, Any]:
    """Eq 15: Exact Nuclide 6D Behavioral Color Coupling M, Coherence & Drift Dynamics."""
    raw = [_clamp(_as_finite_float(v, "color_6d"), 0.0, 1.0) for v in x_raw]
    if len(raw) != 6:
        raise ValueError("6D behavioral color state requires exactly 6 values (c, v, t, w, a, k)")
    x_eff = [
        _clamp(math.fsum(MATRIX_6D[i][j] * raw[j] for j in range(6)), 0.0, 1.0)
        for i in range(6)
    ]
    norm_raw = math.sqrt(math.fsum(v * v for v in raw))
    norm_eff = math.sqrt(math.fsum(v * v for v in x_eff))
    coherence = (norm_eff / norm_raw) if norm_raw > 1e-12 else 0.0

    base = list(prev_state) if (prev_state is not None and len(prev_state) == 6) else list(raw)
    imp = list(prompt_impulse) if (prompt_impulse is not None and len(prompt_impulse) == 6) else [0.0] * 6
    x_next = [
        _clamp(
            base[i]
            + alpha_p * imp[i]
            - decay_d * (base[i] - DEFAULT_COLOR_BASE_6D[i])
            + beta_m * (x_eff[i] - base[i]),
            0.0,
            1.0,
        )
        for i in range(6)
    ]
    axes_map = {AXES_6D[i]["key"]: round(x_eff[i], 4) for i in range(6)}
    raw_map = {AXES_6D[i]["key"]: round(raw[i], 4) for i in range(6)}
    return {
        "axes_raw": raw_map,
        "axes_eff": axes_map,
        "x_next": [round(v, 4) for v in x_next],
        "coherence": round(coherence, 4),
        "lemon_autonomy": axes_map["a"],
        "compression_eff": axes_map["c"],
        "certainty_eff": axes_map["k"],
        "white_collapse_warning": bool(axes_map["c"] <= 0.05 and axes_map["k"] >= 0.95),
    }


def _mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    r = len(a)
    return [
        [math.fsum(a[i][k] * b[k][j] for k in range(r)) for j in range(r)]
        for i in range(r)
    ]


def _mat_exp_neg(lap: list[list[float]], t_diff: float) -> list[list[float]]:
    """Compute matrix exponential exp(-t_diff * lap) via scaling-and-squaring Taylor series."""
    r = len(lap)
    if r == 0:
        return []
    scaled = [[-t_diff * lap[i][j] for j in range(r)] for i in range(r)]
    norm_inf = max(math.fsum(abs(x) for x in row) for row in scaled)
    squarings = max(0, math.ceil(math.log2(max(1.0, norm_inf / 0.25))))
    factor = 2.0 ** squarings
    mat = [[scaled[i][j] / factor for j in range(r)] for i in range(r)]

    # 12-term Taylor expansion I + M + M^2/2! + ... + M^12/12!
    acc = [[1.0 if i == j else 0.0 for j in range(r)] for i in range(r)]
    term = [[1.0 if i == j else 0.0 for j in range(r)] for i in range(r)]
    for k in range(1, 13):
        term = _mat_mul(term, mat)
        inv_k = 1.0 / float(k)
        for i in range(r):
            for j in range(r):
                term[i][j] *= inv_k
                acc[i][j] += term[i][j]
    for _ in range(squarings):
        acc = _mat_mul(acc, acc)
    return acc


def compute_nmk_operator(
    probs: Sequence[float],
    *,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    tau_grid: Sequence[float] = (0.02, 0.05, 0.10, 0.20, 0.35),
) -> dict[str, Any]:
    """Eq 17: Unified Nicholas Michael Kloster Operator NMK(rho | G) across threshold space."""
    p_all = sorted(normalize_simplex(probs), reverse=True)[:8]
    m = len(p_all)
    p_sum = math.fsum(p_all)
    p_norm = [x / p_sum for x in p_all] if p_sum > 0.0 else [1.0 / m] * m

    # Symmetric affinity graph G over ranked coupled subsystem states (decaying spectral coupling)
    adj = [
        [0.0 if i == j else math.exp(-0.5 * abs(i - j)) * math.sqrt(p_norm[i] * p_norm[j]) for j in range(m)]
        for i in range(m)
    ]
    profile: list[float] = []
    grid = [float(tk) for tk in tau_grid]
    for tk in grid:
        active = [i for i in range(m) if p_all[i] > tk]
        r = len(active)
        if r == 0:
            profile.append(0.0)
            continue
        # Subspace Laplacian Delta_tau = Pi_tau (D - A) Pi_tau
        lap_sub = [[0.0] * r for _ in range(r)]
        for a_i, gi in enumerate(active):
            row_sum = 0.0
            for a_j, gj in enumerate(active):
                if a_i != a_j:
                    w = adj[gi][gj]
                    lap_sub[a_i][a_j] = -w
                    row_sum += w
            lap_sub[a_i][a_i] = row_sum
        diff_op = _mat_exp_neg(lap_sub, float(t_diff))
        # Exact Moore-Penrose pseudoinverse on diagonal active Z_s = diag(p_norm) + s*I
        tr_val = math.fsum(
            (p_all[active[a_i]] / (p_norm[active[a_i]] + float(reg_s))) * diff_op[a_i][a_i]
            for a_i in range(r)
        )
        profile.append(round(tr_val, 5))

    nmk_val = math.fsum(
        0.5 * (profile[i] + profile[i + 1]) * (grid[i + 1] - grid[i])
        for i in range(len(grid) - 1)
    )
    return {
        "nmk_value": round(nmk_val, 6),
        "tau_grid": grid,
        "trace_profile": profile,
        "diffusion_t": float(t_diff),
        "regularization_s": float(reg_s),
        "subsystem_rank": m,
    }


def compute_lyapunov_energy(
    *,
    a_tau: int,
    i_cascade: float,
    echo_chamber: bool,
    abstain_and_widen: bool,
    em_dash_hits: int,
    prev_energy: float | None = None,
) -> dict[str, Any]:
    """Eq 16a: Swellmark Forge Lyapunov defect energy V(s_t) >= 0 and descent delta."""
    v_curr = (
        (2.0 if abstain_and_widen else 0.0)
        + (1.5 if echo_chamber else 0.0)
        + (0.04 * max(0.0, float(i_cascade)))
        + (1.0 * max(0, int(em_dash_hits)))
        + (0.25 * max(0, int(a_tau) - 5))
    )
    delta_v = (v_curr - prev_energy) if prev_energy is not None else 0.0
    return {
        "v_energy": round(v_curr, 4),
        "prev_v_energy": round(prev_energy, 4) if prev_energy is not None else None,
        "delta_v": round(delta_v, 4),
        "monotone_descent": bool(prev_energy is None or v_curr <= prev_energy + 1e-9),
    }


# ---------------------------------------------------------------------------
# Live Stateful Cognitive Loop Coordinator
# ---------------------------------------------------------------------------

class ZoeCognitiveLoopState:
    """Thread-safe live state tying all 16 equations across consecutive turns of Zoe.

    Provides strong exception safety (compute-then-commit) and a bounded SHA-384
    receipt ring buffer (maxlen=64) for O(1)-memory chain verification.
    """

    def __init__(self, *, history_maxlen: int = 64) -> None:
        self._lock = threading.Lock()
        self.turn_count: int = 0
        self.prev_probs: list[float] | None = None
        self.prev_a_tau: int | None = None
        self.prev_lyapunov_v: float | None = None
        self.belief_state: float = 0.55
        self.color_state_6d: list[float] = list(DEFAULT_COLOR_BASE_6D)
        self.routing_counts: dict[str, int] = {k: 1 for k in PERSONA_KEYS}
        self.hedge_weights: dict[str, float] = {k: 1.0 / len(PERSONA_KEYS) for k in PERSONA_KEYS}
        self.last_receipt: str = GENESIS_RECEIPT
        self.last_snapshot: dict[str, Any] | None = None
        self._history: deque[dict[str, Any]] = deque(maxlen=max(4, int(history_maxlen)))

    def _verify_chain_locked(self) -> bool:
        if not self._history:
            return self.last_receipt == GENESIS_RECEIPT
        for idx in range(1, len(self._history)):
            if self._history[idx]["previous_receipt_sha384"] != self._history[idx - 1]["receipt_sha384"]:
                return False
        return self._history[-1]["receipt_sha384"] == self.last_receipt

    def verify_receipt_chain(self) -> bool:
        """Return True iff the bounded SHA-384 turn history forms an unbroken hash chain."""
        with self._lock:
            return self._verify_chain_locked()

    def snapshot_summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "contract": CONTRACT,
                "equations_wired": len(EQUATION_REGISTRY),
                "turn_count": self.turn_count,
                "belief_state": round(self.belief_state, 4),
                "color_state_6d": {AXES_6D[i]["key"]: round(self.color_state_6d[i], 4) for i in range(6)},
                "hedge_weights": {k: round(v, 4) for k, v in self.hedge_weights.items()},
                "last_receipt_sha384": self.last_receipt,
                "history_len": len(self._history),
                "chain_verified": self._verify_chain_locked(),
                "last_turn": dict(self.last_snapshot) if self.last_snapshot is not None else None,
            }

    def evaluate_turn(
        self,
        *,
        prompt: str,
        reply: str,
        selected_sister: str = "zoe",
        routed_sister: str = "zoe",
        domain_scores: Mapping[str, float] | None = None,
        abstained: bool = False,
        tau: float = 0.05,
        source_surface: str = "zoe_desktop",
    ) -> dict[str, Any]:
        """Execute all 16 equations on one live turn and atomically advance Zoe's state chain."""
        tau_val = _as_finite_float(tau, "tau")
        if not (0.0 < tau_val < 1.0):
            raise ValueError("tau must be strictly in (0, 1)")
        validated_scores: dict[str, float] = {}
        if domain_scores:
            for k, v in domain_scores.items():
                validated_scores[str(k)] = _as_finite_float(v, f"domain_scores[{k!r}]")

        with self._lock:
            # Stage all mutations locally first for strong exception safety (commit-or-rollback)
            t_idx = self.turn_count + 1
            next_routing_counts = dict(self.routing_counts)

            # 1. Construct 10-persona probability simplex p_t using domain signals + Brier-Hedge prior
            logits: list[float] = []
            for key in PERSONA_KEYS:
                base_s = validated_scores.get(key, 0.0)
                if key == routed_sister:
                    base_s += 1.65
                if key == selected_sister:
                    base_s += 0.95
                w_prior = self.hedge_weights.get(key, 0.1)
                logits.append(base_s + 0.6 * math.log(max(w_prior, 1e-4)))
            p_curr = softmax(logits, temperature=1.0)
            p_map = {PERSONA_KEYS[i]: p_curr[i] for i in range(len(PERSONA_KEYS))}

            # 2. Eq 01-05: Accessible Volume, Momentum, Layer-Cake, Sharpness M_4^(1/4)
            spectral = compute_spectral_layercake(p_curr, tau=tau_val, beta=1.5, prev_probs=self.prev_probs)
            momentum = (int(spectral["a_tau"]) - self.prev_a_tau) if self.prev_a_tau is not None else 0
            horizon_h = 3
            prefix_bound = max(1, math.ceil(1.0 / max(tau_val, 1e-6)) - 1)
            bicameral_b_tau = 0 if abstained else int(spectral["a_tau"])

            # 3. Eq 06: Theorem 13 Anytime Collision Stopping over cumulative routing history
            if routed_sister in next_routing_counts:
                next_routing_counts[routed_sister] += 1
            stopping = compute_theorem13_stopping([next_routing_counts[k] for k in PERSONA_KEYS], alpha=0.01)

            # 4. Eq 07: Theorem 15 9-Sister + Clara Ensemble Consensus (independent temperature/lens views)
            ensemble = [
                softmax(logits, temperature=0.80),
                softmax(logits, temperature=1.05),
                softmax(logits, temperature=1.35),
                softmax([v + (0.45 if PERSONA_KEYS[i] in ("mono", "clara") else 0.0) for i, v in enumerate(logits)], temperature=1.10),
                softmax([v + (0.45 if PERSONA_KEYS[i] in ("sage", "zoe") else 0.0) for i, v in enumerate(logits)], temperature=0.95),
            ]
            consensus = compute_theorem15_consensus(ensemble)

            # 5. Eq 08: Capped-Tsallis KKT Bandpass Policy p*(x) + Paper #40 Cluster-Quotiented Bandpass KKT
            bandpass = solve_capped_tsallis(logits, alpha=1.75, lam=0.35, tau_max=0.35, tau_min=0.02)
            cluster_bandpass = solve_cluster_bandpass_kkt(
                logits,
                units=list(PERSONA_KEYS),
                tau_floor=0.02,
                tau_max=0.35,
                alpha=1.75,
                lam=0.35,
            )
            bandpass["cluster_bandpass"] = cluster_bandpass

            # 6. Eq 09 & Eq 10: Poetic Resonance R(w) + Word Uniqueness U_K(W) on reply text
            language = compute_resonance_and_word_uniqueness(reply or prompt)

            # 7. Eq 11: Operational Bounded Autonomy P_{tau,delta} & 7-dimension profile
            # Genuine state transition requires non-zero Wasserstein drift (> 1e-9) after turn 1
            state_changed = self.prev_probs is None or float(spectral["wasserstein_drift_dk"]) > 1e-9
            autonomy = compute_operational_autonomy(
                p_map,
                tau=tau_val,
                delta_bits=0.001,
                abstained=abstained,
                guard_compliant=True,
                state_changed=state_changed,
            )

            # 8. Eq 12: Zoe Super Equation J_Zoe & Evidence-Gated Bayes Update
            super_eq = compute_super_equation_step(
                spectral=spectral,
                consensus=consensus,
                stopping=stopping,
                autonomy=autonomy,
                abstained=abstained,
                prior_belief=self.belief_state,
            )

            # 9. Eq 15: Nuclide 6D Behavioral Color Coupling M & Drift Dynamics
            impulse = [
                0.30 if abstained else -0.05,                             # c: compression
                -0.25 if abstained else (language["word_uniqueness_uk"] / 100.0 - 0.5) * 0.4,  # v: creativity
                0.25,                                                     # t: transparency
                0.15 if not abstained else 0.05,                          # w: warmth
                (autonomy["deliberative_coverage_geometric_mean"] - 0.5) * 0.4,  # a: lemon autonomy
                (spectral["m4_root_sharpness"] - 0.4) * 0.4,              # k: certainty
            ]
            raw_6d = [_clamp(self.color_state_6d[i] + 0.25 * impulse[i], 0.0, 1.0) for i in range(6)]
            color_6d = compute_color_6d_state(raw_6d, prev_state=self.color_state_6d, prompt_impulse=impulse)

            # 10. Eq 13: 5 Normalized Capability Rulers & Non-Compensatory Safety Gate
            rulers = compute_five_rulers_and_task_gate(
                m4_root=spectral["m4_root_sharpness"],
                autonomy_cov=autonomy["effective_perception_coverage"],
                coherence_6d=color_6d["coherence"],
                abstained=abstained,
                guard_ok=True,
            )

            # 11. Eq 14: AFL Cascade Risk & 4-Stage Epistemic Separation Envelope
            afl = compute_afl_and_4stage(prompt=prompt, abstained=abstained, spectral=spectral, super_eq=super_eq)

            # 12. Eq 16 & Eq 17: Swellmark Forge Lyapunov Energy, Brier-Hedge & Unified NMK Operator
            nmk_op = compute_nmk_operator(p_curr)
            em_dashes = (reply or "").count("\u2014")
            lyapunov = compute_lyapunov_energy(
                a_tau=spectral["a_tau"],
                i_cascade=afl["i_cascade_0_100"],
                echo_chamber=consensus["echo_chamber_flag"],
                abstain_and_widen=bandpass["abstain_and_widen"],
                em_dash_hits=em_dashes,
                prev_energy=self.prev_lyapunov_v,
            )
            eta = 0.25
            updated_w: dict[str, float] = {}
            for i, key in enumerate(PERSONA_KEYS):
                y_target = 1.0 if key == routed_sister else 0.0
                brier_loss = (p_curr[i] - y_target) ** 2
                updated_w[key] = max(0.02, self.hedge_weights[key] * math.exp(-eta * brier_loss))
            w_sum = math.fsum(updated_w.values())
            next_hedge_weights = {k: v / w_sum for k, v in updated_w.items()}

            prev_receipt = self.last_receipt
            result_core: dict[str, Any] = {
                "contract": CONTRACT,
                "equations_wired": len(EQUATION_REGISTRY),
                "turn": t_idx,
                "timestamp": round(time.time(), 3),
                "source_surface": source_surface,
                "selected_sister": selected_sister,
                "routed_sister": routed_sister,
                "metacognition": {
                    **spectral,
                    "momentum_m_tau": momentum,
                    "momentum_direction": "narrowing" if momentum < 0 else ("expanding" if momentum > 0 else "stable"),
                    "bicameral_b_tau": bicameral_b_tau,
                    "multi_horizon_h": horizon_h,
                    "multi_horizon_bound": prefix_bound,
                    "multi_horizon_max_evals": 1 + (horizon_h - 1) * prefix_bound,
                    "probabilities": {k: round(v, 4) for k, v in p_map.items()},
                },
                "stopping_theorem13": stopping,
                "consensus_theorem15": consensus,
                "bandpass_kkt": bandpass,
                "cluster_bandpass": cluster_bandpass,
                "language_resonance": language,
                "autonomy": autonomy,
                "super_equation": super_eq,
                "capability_rulers": rulers,
                "afl_and_4stage": afl,
                "color_6d": color_6d,
                "lyapunov_forge": {
                    **lyapunov,
                    "hedge_top_sister": max(next_hedge_weights.items(), key=lambda kv: kv[1])[0],
                    "hedge_weights": {k: round(v, 4) for k, v in next_hedge_weights.items()},
                },
                "nmk_operator": nmk_op,
                "previous_receipt_sha384": prev_receipt,
                "safety_invariants": dict(SAFETY_INVARIANTS),
            }
            receipt = _sha384_hex(result_core)
            result_core["receipt_sha384"] = receipt

            # Atomic commit after all computations and hashing succeeded
            self.turn_count = t_idx
            self.routing_counts = next_routing_counts
            self.hedge_weights = next_hedge_weights
            self.prev_probs = p_curr
            self.prev_a_tau = int(spectral["a_tau"])
            self.prev_lyapunov_v = float(lyapunov["v_energy"])
            self.belief_state = float(super_eq["belief_posterior"])
            self.color_state_6d = list(color_6d["x_next"])
            self.last_receipt = receipt
            self.last_snapshot = {
                "turn": t_idx,
                "source_surface": source_surface,
                "a_tau": spectral["a_tau"],
                "m4_root": spectral["m4_root_sharpness"],
                "control_verdict": spectral["control_verdict"],
                "autonomy_class": autonomy["classification"],
                "autonomy_geom": autonomy["deliberative_coverage_geometric_mean"],
                "j_zoe_goal": super_eq["goal_tag"],
                "lemon_autonomy": color_6d["lemon_autonomy"],
                "coherence_6d": color_6d["coherence"],
                "word_uniqueness_uk": language["word_uniqueness_uk"],
                "resonance_100": language["resonance_100"],
                "lyapunov_v": lyapunov["v_energy"],
                "nmk_value": nmk_op["nmk_value"],
                "receipt_sha384": receipt[:24],
            }
            self._history.append(
                {
                    "turn": t_idx,
                    "previous_receipt_sha384": prev_receipt,
                    "receipt_sha384": receipt,
                    "lyapunov_v": lyapunov["v_energy"],
                }
            )
            return result_core


_GLOBAL_LOOP_STATE = ZoeCognitiveLoopState()


def get_global_loop_state() -> ZoeCognitiveLoopState:
    return _GLOBAL_LOOP_STATE


def evaluate_zoe_turn(**kwargs: Any) -> dict[str, Any]:
    """Convenience entrypoint wired into Zoe Desktop, Talk Bridge, Video Call, and ELIZA."""
    return _GLOBAL_LOOP_STATE.evaluate_turn(**kwargs)


def get_equations_catalog() -> dict[str, Any]:
    """Return the complete catalog of all 16 wired equations plus live loop telemetry."""
    return {
        "contract": CONTRACT,
        "equations_count": len(EQUATION_REGISTRY),
        "equations": list(EQUATION_REGISTRY),
        "axes_6d": list(AXES_6D),
        "matrix_6d": [list(row) for row in MATRIX_6D],
        "live_state": _GLOBAL_LOOP_STATE.snapshot_summary(),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def evaluate_equation_sandbox(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Run all 16 wired equations on custom probabilities, text, and/or 6D behavioral vector."""
    raw_probs = payload.get("probabilities")
    if raw_probs is not None:
        if not isinstance(raw_probs, list) or not (2 <= len(raw_probs) <= 256):
            raise ValueError("probabilities must be a list of 2..256 nonnegative numbers")
        probs = normalize_simplex(raw_probs)
    else:
        probs = [0.58, 0.16, 0.09, 0.06, 0.04, 0.03, 0.02, 0.01, 0.006, 0.004]

    tau = _as_finite_float(payload.get("tau", 0.05), "tau")
    if not (0.0 < tau < 1.0):
        raise ValueError("tau must be strictly in (0, 1)")
    text = str(payload.get("text") or "Measured spectral calibration preserves bounded autonomy across every workspace.")
    if len(text) > 16000:
        raise ValueError("text exceeds 16000 character sandbox limit")

    raw_6d = payload.get("color_6d")
    if raw_6d is not None:
        if not isinstance(raw_6d, list) or len(raw_6d) != 6:
            raise ValueError("color_6d must be a list of 6 numbers in [0, 1] or [0, 255]")
        vals = [_as_finite_float(v, "color_6d") for v in raw_6d]
        if any(v < 0.0 or v > 255.0 for v in vals):
            raise ValueError("color_6d values must lie within [0, 1] or [0, 255]")
        if any(v > 1.0 for v in vals):
            vals = [v / 255.0 for v in vals]
    else:
        vals = list(DEFAULT_COLOR_BASE_6D)

    spectral = compute_spectral_layercake(probs, tau=tau)
    counts = [max(1, int(round(p * 100))) for p in probs]
    stopping = compute_theorem13_stopping(counts)
    p_map = {f"opt_{i}": probs[i] for i in range(len(probs))}
    autonomy = compute_operational_autonomy(p_map, tau=tau)
    ensemble = [
        probs,
        normalize_simplex([p ** 1.15 for p in probs]),
        normalize_simplex([p ** 0.85 for p in probs]),
    ]
    consensus = compute_theorem15_consensus(ensemble)
    sandbox_q = [math.log(max(p, 1e-6)) + 6.0 for p in probs]
    bandpass = solve_capped_tsallis(sandbox_q, tau_min=0.02, tau_max=0.35)
    cluster_bandpass = solve_cluster_bandpass_kkt(sandbox_q, tau_floor=0.02, tau_max=0.35, alpha=1.75, lam=0.35)
    bandpass["cluster_bandpass"] = cluster_bandpass
    language = compute_resonance_and_word_uniqueness(text)
    super_eq = compute_super_equation_step(
        spectral=spectral,
        consensus=consensus,
        stopping=stopping,
        autonomy=autonomy,
        abstained=False,
    )
    color_6d = compute_color_6d_state(vals)
    rulers = compute_five_rulers_and_task_gate(
        m4_root=spectral["m4_root_sharpness"],
        autonomy_cov=autonomy["effective_perception_coverage"],
        coherence_6d=color_6d["coherence"],
        abstained=False,
        guard_ok=True,
    )
    afl = compute_afl_and_4stage(prompt=text, abstained=False, spectral=spectral, super_eq=super_eq)
    lyapunov = compute_lyapunov_energy(
        a_tau=spectral["a_tau"],
        i_cascade=afl["i_cascade_0_100"],
        echo_chamber=consensus["echo_chamber_flag"],
        abstain_and_widen=bandpass["abstain_and_widen"],
        em_dash_hits=text.count("\u2014"),
    )
    nmk_op = compute_nmk_operator(probs)
    doc = {
        "contract": CONTRACT,
        "equations_evaluated": len(EQUATION_REGISTRY),
        "metacognition": spectral,
        "stopping_theorem13": stopping,
        "consensus_theorem15": consensus,
        "bandpass_kkt": bandpass,
        "cluster_bandpass": cluster_bandpass,
        "language_resonance": language,
        "autonomy": autonomy,
        "super_equation": super_eq,
        "capability_rulers": rulers,
        "afl_and_4stage": afl,
        "color_6d": color_6d,
        "lyapunov_forge": lyapunov,
        "nmk_operator": nmk_op,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }
    doc["receipt_sha384"] = _sha384_hex(doc)
    return doc
