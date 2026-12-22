"""Pure-stdlib Operational Metacognition white-box control gate.

Computes exact Accessible Volume A_tau(p), zero-log quartic sharpness Phi_4(p),
Shannon entropy H(p) for comparison, Top-K Schur-convex bounds, and Theorem 15
multi-agent Brier consensus disagreement without heavy ML dependencies.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from . import CONSTITUTIONAL_INVARIANTS

DEFAULT_TAU = 0.16
DEFAULT_PHI4_THRESHOLD = 0.60
DEFAULT_DK_THRESHOLD = 0.24


def _normalize(probs: Sequence[float]) -> list[float]:
    cleaned = [float(p) for p in probs if float(p) > 0.0]
    if not cleaned:
        raise ValueError("Probability vector must contain at least one positive value.")
    total = math.fsum(cleaned)
    if total <= 0.0 or not math.isfinite(total):
        raise ValueError("Probability vector sum must be finite and positive.")
    return [p / total for p in cleaned]


def accessible_volume(probs: Sequence[float], tau: float = DEFAULT_TAU) -> int:
    """Count options strictly above probability threshold tau: A_tau(p)."""
    return sum(1 for p in probs if p > tau)


def quartic_sharpness(probs: Sequence[float]) -> float:
    """Zero-log 1-Lipschitz quartic sharpness Phi_4(p) = (sum p_i^4)^(1/4)."""
    m4 = math.fsum(p * p * p * p for p in probs)
    return m4 ** 0.25 if m4 > 0.0 else 0.0


def brier_collision(probs: Sequence[float]) -> float:
    """Second-moment collision mass M_2(p) = sum p_i^2."""
    return math.fsum(p * p for p in probs)


def shannon_entropy_bits(probs: Sequence[float]) -> float:
    """Shannon entropy H(p) in bits for side-by-side comparison."""
    return -math.fsum(p * math.log2(p) for p in probs if p > 0.0)


def topk_bounds(top_probs: Sequence[float], tau: float = DEFAULT_TAU) -> dict[str, Any]:
    """Compute exact Top-K Pigeonhole and Schur-convex bounds over unobserved tail."""
    ordered = sorted((float(p) for p in top_probs if float(p) > 0.0), reverse=True)
    if not ordered:
        raise ValueError("top_probs must contain at least one positive value.")
    top_mass = math.fsum(ordered)
    if top_mass > 1.0 + 1e-9:
        ordered = [p / top_mass for p in ordered]
        top_mass = 1.0
    tail_mass = max(0.0, 1.0 - top_mass)
    min_observed = ordered[-1]
    a_obs = accessible_volume(ordered, tau=tau)

    # Pigeonhole tail elimination: no unobserved token can exceed min_observed or tail_mass.
    exact_at_tau = (min_observed <= tau) or (tail_mass <= tau)
    max_hidden_above = 0 if exact_at_tau else int(tail_mass // tau)
    a_max = a_obs + max_hidden_above

    m4_obs = math.fsum(p ** 4 for p in ordered)
    phi4_min = m4_obs ** 0.25
    # Schur-convex upper bound concentrates tail mass into chunks of size min_observed.
    if tail_mass <= 0.0 or min_observed <= 0.0:
        m4_tail_max = 0.0
    else:
        full_chunks = int(tail_mass // min_observed)
        rem = tail_mass - full_chunks * min_observed
        m4_tail_max = full_chunks * (min_observed ** 4) + (rem ** 4)
    phi4_max = (m4_obs + m4_tail_max) ** 0.25

    return {
        "k_observed": len(ordered),
        "top_mass": round(top_mass, 6),
        "tail_mass": round(tail_mass, 6),
        "exact_at_tau": exact_at_tau,
        "a_tau_min": a_obs,
        "a_tau_max": a_max,
        "phi4_min": round(phi4_min, 6),
        "phi4_max": round(phi4_max, 6),
    }


def theorem15_consensus(p_list: Sequence[Sequence[float]]) -> dict[str, float]:
    """Theorem 15 ground-truth-independent Brier disagreement D_K = mean(M2) - M2(mean_p)."""
    normed = [_normalize(p) for p in p_list]
    width = max(len(p) for p in normed)
    padded = [p + [0.0] * (width - len(p)) for p in normed]
    count = float(len(padded))
    mean_p = [math.fsum(row[i] for row in padded) / count for i in range(width)]
    mean_m2 = math.fsum(brier_collision(row) for row in padded) / count
    m2_mean = brier_collision(mean_p)
    raw_dk = max(0.0, mean_m2 - m2_mean)
    # Normalized disagreement in [0, 1] scaled by maximum pairwise Brier divergence
    norm_dk = min(1.0, raw_dk * 2.0)
    return {
        "mean_m2": round(mean_m2, 6),
        "m2_mean_p": round(m2_mean, 6),
        "brier_disagreement": round(raw_dk, 6),
        "d_k_normalized": round(norm_dk, 6),
    }


def build_preset(name: str) -> tuple[list[float], str]:
    """Return built-in distributions illustrating Accessible Volume vs Shannon entropy."""
    key = name.strip().lower()
    if key == "focused":
        return [0.88, 0.05, 0.04, 0.02, 0.01], "Single clear winner above tau=0.16"
    if key == "tail100k":
        # 85% decisive answer + 15% probability dust spread across 100,000 tail tokens.
        tail_count = 100_000
        tail_p = 0.15 / tail_count
        return [0.85] + [tail_p] * tail_count, (
            "Decisive 85% winner with 15% probability dust across 100,000 tail tokens "
            "(Shannon inflates to ~3.1 bits; A_0.16 stays 1 and Phi_4 stays 0.85)"
        )
    if key == "tie3":
        return [0.34, 0.33, 0.31, 0.02], "Three competing candidates above tau=0.16 (genuine ambiguity)"
    if key == "flat":
        return [0.05] * 20, "Diffuse distribution with zero viable options above tau=0.16"
    raise ValueError(f"Unknown preset '{name}'. Choose from: focused, tail100k, tie3, flat.")


def evaluate_whitebox_gate(
    probs: Sequence[float],
    *,
    tau: float = DEFAULT_TAU,
    phi4_threshold: float = DEFAULT_PHI4_THRESHOLD,
    dk_threshold: float = DEFAULT_DK_THRESHOLD,
    peer_probs: Sequence[float] | None = None,
    top_k_only: bool = False,
) -> dict[str, Any]:
    """Evaluate the 3-invariant Operational Metacognition white-box control gate."""
    if top_k_only:
        bounds = topk_bounds(probs, tau=tau)
        a_tau = int(bounds["a_tau_min"])
        phi4 = float(bounds["phi4_min"])
        h_bits = shannon_entropy_bits(probs)
        m2 = brier_collision(probs)
        p_max = max(probs)
        vocab_size = len(probs)
        dist_for_peer = list(probs)
    else:
        norm = _normalize(probs)
        a_tau = accessible_volume(norm, tau=tau)
        phi4 = quartic_sharpness(norm)
        h_bits = shannon_entropy_bits(norm)
        m2 = brier_collision(norm)
        p_max = max(norm)
        vocab_size = len(norm)
        bounds = topk_bounds(sorted(norm, reverse=True)[:16], tau=tau)
        dist_for_peer = norm

    consensus: dict[str, float] | None = None
    dk_val = 0.0
    if peer_probs is not None:
        consensus = theorem15_consensus([dist_for_peer, peer_probs])
        dk_val = consensus["d_k_normalized"]

    if a_tau == 1 and phi4 >= phi4_threshold and dk_val <= dk_threshold:
        verdict = "COMMIT_LOCAL"
        reason = (
            f"One sharp option above tau={tau:.2f} (A_tau=1, Phi_4={phi4:.4f} >= {phi4_threshold:.2f}, "
            f"D_K={dk_val:.4f} <= {dk_threshold:.2f}). Safe for zero-cost local commit."
        )
    elif a_tau == 0:
        verdict = "ABSTAIN_ESCALATE"
        reason = (
            f"Zero options cleared tau={tau:.2f} (A_tau=0, Phi_4={phi4:.4f}). "
            "Halt local guess and escalate or request grounding."
        )
    else:
        verdict = "DELIBERATE"
        reason = (
            f"Competing alternatives or cross-model disagreement detected "
            f"(A_tau={a_tau}, Phi_4={phi4:.4f}, D_K={dk_val:.4f}). "
            "Trigger cross-family referee or escalate."
        )

    return {
        "verdict": verdict,
        "reason": reason,
        "tau": tau,
        "vocab_size": vocab_size,
        "p_max": round(p_max, 6),
        "a_tau": a_tau,
        "phi4": round(phi4, 6),
        "m2": round(m2, 6),
        "shannon_bits": round(h_bits, 6),
        "topk_bounds": bounds,
        "consensus": consensus,
        "thresholds": {
            "tau": tau,
            "phi4_min": phi4_threshold,
            "dk_max": dk_threshold,
        },
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }
