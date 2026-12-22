"""Pure-stdlib Operational Metacognition white-box control gate and Paper #40 bandpass engine.

Computes exact Accessible Volume A_tau(p), zero-log quartic sharpness Phi_4(p),
Shannon entropy H(p) for comparison, Top-K Pigeonhole & Schur-convex bounds,
Theorem 15 multi-agent Brier consensus disagreement, SHA-256-verified
IsotonicRbfCalibrator confidence, and Paper #40 Cluster-Quotiented Bandpass KKT,
Theorem 4 Clone Amplification, and EQ-05 Bicameral Stagnation Gate.
"""

from __future__ import annotations

import bisect
import hashlib
import hmac
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from . import CONSTITUTIONAL_INVARIANTS

DEFAULT_TAU = 0.16
DEFAULT_PHI4_THRESHOLD = 0.60
DEFAULT_DK_THRESHOLD = 0.24
DEFAULT_VOCAB_SIZE = 151_936

CALIBRATION_SCHEMA = "zoe-metacog-calibration/v1"
MAX_CALIBRATION_BYTES = 65536
EPISTEMIC_FIREWALL = "measurement != evidence != belief update != action"


def _validate_non_negative_probs(probs: Sequence[float]) -> list[float]:
    parsed: list[float] = []
    for raw in probs:
        if isinstance(raw, bool):
            raise ValueError("Probability entries must be numeric floats, not booleans.")
        val = float(raw)
        if not math.isfinite(val):
            raise ValueError("Probability entries must be finite numbers.")
        if val < 0.0:
            raise ValueError("Probabilities must be non-negative (pass exp(logprob) for logprobs)")
        parsed.append(val)
    return parsed


def _normalize(probs: Sequence[float]) -> list[float]:
    parsed = _validate_non_negative_probs(probs)
    if not any(p > 0.0 for p in parsed):
        raise ValueError("Probability vector must contain at least one positive value.")
    total = math.fsum(parsed)
    if total <= 0.0 or not math.isfinite(total):
        raise ValueError("Probability vector sum must be finite and positive.")
    return [p / total for p in parsed]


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


def topk_bounds(
    top_probs: Sequence[float],
    tau: float = DEFAULT_TAU,
    vocab_size: int = DEFAULT_VOCAB_SIZE,
) -> dict[str, Any]:
    """Compute exact Top-K Pigeonhole and Schur-convex bounds over unobserved tail."""
    parsed = _validate_non_negative_probs(top_probs)
    ordered = sorted((p for p in parsed if p > 0.0), reverse=True)
    if not ordered:
        raise ValueError("top_probs must contain at least one positive value.")
    k = len(ordered)
    eff_vocab = max(k, int(vocab_size))
    rem_slots = max(0, eff_vocab - k)

    top_mass = math.fsum(ordered)
    if top_mass > 1.0:
        ordered = [p / top_mass for p in ordered]
        top_mass = 1.0
    tail_mass = 0.0 if rem_slots == 0 else max(0.0, 1.0 - top_mass)
    min_observed = ordered[-1]
    a_obs = accessible_volume(ordered, tau=tau)

    # Pigeonhole tail elimination with IEEE-754 boundary tolerance:
    # no unobserved token can exceed min(min_observed, tail_mass).
    cap = min(min_observed, tail_mass)
    if tau <= 0.0:
        max_hidden_above = rem_slots if tail_mass > 0.0 else 0
        exact_at_tau = max_hidden_above == 0
    elif rem_slots == 0 or tau >= 1.0 or cap <= tau + 1e-12:
        max_hidden_above = 0
        exact_at_tau = True
    else:
        max_hidden_above = min(rem_slots, max(0, math.ceil(tail_mass / tau - 1e-12) - 1))
        exact_at_tau = max_hidden_above == 0
    a_max = a_obs + max_hidden_above

    m4_obs = math.fsum(p ** 4 for p in ordered)
    if rem_slots > 0 and tail_mass > 0.0:
        m4_tail_min = (tail_mass ** 4) / (float(rem_slots) ** 3)
    else:
        m4_tail_min = 0.0
    phi4_min = (m4_obs + m4_tail_min) ** 0.25

    # Schur-convex upper bound concentrates tail mass into chunks of size min(min_observed, tail_mass).
    if tail_mass <= 0.0 or cap <= 0.0 or rem_slots == 0:
        m4_tail_max = 0.0
    else:
        full_chunks = int(tail_mass // cap)
        if full_chunks >= rem_slots:
            m4_tail_max = m4_tail_min
        else:
            rem = max(0.0, tail_mass - full_chunks * cap)
            m4_tail_max = float(full_chunks) * (cap ** 4) + (rem ** 4)
    phi4_max = max(phi4_min, (m4_obs + m4_tail_max) ** 0.25)

    return {
        "k_observed": k,
        "vocab_size": eff_vocab,
        "top_mass": round(top_mass, 6),
        "tail_mass": round(tail_mass, 6),
        "exact_at_tau": exact_at_tau,
        "a_tau_min": a_obs,
        "a_tau_max": a_max,
        "phi4_min": round(phi4_min, 6),
        "phi4_max": round(phi4_max, 6),
    }


def theorem15_consensus(p_list: Sequence[Sequence[float]]) -> dict[str, Any]:
    """Theorem 15 ground-truth-independent Brier disagreement D_K = mean(M2) - M2(mean_p)."""
    if not p_list:
        raise ValueError("p_list must contain at least one probability distribution.")
    normed = [_normalize(p) for p in p_list]
    width = max(len(p) for p in normed)
    padded = [p + [0.0] * (width - len(p)) for p in normed]
    k_models = len(padded)
    count = float(k_models)
    mean_p = [math.fsum(row[i] for row in padded) / count for i in range(width)]
    mean_m2 = math.fsum(brier_collision(row) for row in padded) / count
    m2_mean = brier_collision(mean_p)
    raw_dk = max(0.0, mean_m2 - m2_mean)
    # Exact simplex maximum raw_dk across K models is (K - 1) / K; scale by K / (K - 1) into [0, 1].
    scale = (float(k_models) / float(k_models - 1)) if k_models >= 2 else 0.0
    norm_dk = min(1.0, raw_dk * scale)
    return {
        "model_count": k_models,
        "mean_m2": round(mean_m2, 6),
        "m2_mean_p": round(m2_mean, 6),
        "brier_disagreement": round(raw_dk, 6),
        "d_k_normalized": round(norm_dk, 6),
    }


def _stable_sigmoid(x: float) -> float:
    if x >= 35.0:
        return 1.0 / (1.0 + math.exp(-35.0))
    if x <= -35.0:
        return 1.0 / (1.0 + math.exp(35.0))
    if x >= 0.0:
        return 1.0 / (1.0 + math.exp(-x))
    ex = math.exp(x)
    return ex / (1.0 + ex)


def _compute_calibration_payload_sha256(payload: Mapping[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "payload_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def default_calibration_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "metacog_calibration.v1.json"


class IsotonicRbfCalibrator:
    """Pure-stdlib SHA-256-verified RBF-SVM + Platt sigmoid + PAVA isotonic calibrator."""

    def __init__(self, payload: Mapping[str, Any], *, verify_sha256: bool = True) -> None:
        if not isinstance(payload, Mapping):
            raise ValueError("Calibration payload must be a JSON mapping.")
        if payload.get("schema") != CALIBRATION_SCHEMA:
            raise ValueError(f"Unsupported calibration schema {payload.get('schema')!r}.")
        declared_hash = payload.get("payload_sha256")
        if not isinstance(declared_hash, str) or len(declared_hash) != 64:
            raise ValueError("Calibration payload must include a 64-hex payload_sha256.")
        computed_hash = _compute_calibration_payload_sha256(payload)
        if verify_sha256 and not hmac.compare_digest(declared_hash.lower(), computed_hash):
            raise ValueError("Calibration payload SHA-256 verification failed.")

        f_names = payload.get("feature_names")
        if not isinstance(f_names, list) or not f_names:
            raise ValueError("Calibration payload must define non-empty feature_names.")
        self.feature_names: tuple[str, ...] = tuple(str(x) for x in f_names)
        self.n_features: int = len(self.feature_names)
        raw_mean = payload.get("feature_mean", [0.0] * self.n_features)
        raw_scale = payload.get("feature_scale", [1.0] * self.n_features)
        self._mean: tuple[float, ...] = tuple(float(m) for m in raw_mean)
        self._inv_scale: tuple[float, ...] = tuple(1.0 / float(s) for s in raw_scale)

        platt = payload["platt"]
        self.platt_a: float = float(platt["a"])
        self.platt_b: float = float(platt["b"])

        rbf = payload["rbf_svm"]
        self.gamma: float = float(rbf["gamma"])
        self.bias: float = float(rbf["bias"])
        self._neg_gamma: float = -self.gamma
        self._sv_terms: tuple[tuple[float, tuple[float, ...]], ...] = tuple(
            (float(e["alpha"]) * float(e["y"]), tuple(float(v) for v in e["sv"]))
            for e in rbf["support_vectors"]
        )

        raw_knots = payload["isotonic_knots"]
        self._knot_xs: tuple[float, ...] = tuple(float(pair[0]) for pair in raw_knots)
        self._knot_ys: tuple[float, ...] = tuple(float(pair[1]) for pair in raw_knots)
        self._n_knots: int = len(self._knot_xs)
        self.decision_threshold: float = float(payload.get("decision_threshold", 0.5))
        self.schema: str = CALIBRATION_SCHEMA
        self.payload_sha256: str = computed_hash

    @classmethod
    def from_json_file(cls, path: str | Path | None = None, *, verify_sha256: bool = True) -> "IsotonicRbfCalibrator":
        target = default_calibration_path() if path is None else Path(path)
        raw_bytes = target.read_bytes()
        if len(raw_bytes) >= MAX_CALIBRATION_BYTES:
            raise ValueError(f"Calibration artifact exceeds 64 KB ceiling: {len(raw_bytes)} bytes.")
        return cls(json.loads(raw_bytes.decode("utf-8")), verify_sha256=verify_sha256)

    def decision_function(self, z_vec: Sequence[float]) -> float:
        if len(z_vec) != self.n_features:
            raise ValueError(f"Expected {self.n_features}-D feature vector, got {len(z_vec)}-D.")
        x = tuple((float(z_vec[d]) - self._mean[d]) * self._inv_scale[d] for d in range(self.n_features))
        total = self.bias
        for coef, sv in self._sv_terms:
            sq = sum((x[d] - sv[d]) * (x[d] - sv[d]) for d in range(self.n_features))
            total += coef * math.exp(self._neg_gamma * sq)
        return total

    def _apply_isotonic(self, p_platt: float) -> float:
        xs = self._knot_xs
        ys = self._knot_ys
        if p_platt <= xs[0]:
            return ys[0]
        last = self._n_knots - 1
        if p_platt >= xs[last]:
            return ys[last]
        idx = bisect.bisect_right(xs, p_platt)
        x0, x1 = xs[idx - 1], xs[idx]
        y0, y1 = ys[idx - 1], ys[idx]
        span = x1 - x0
        if span <= 1e-15:
            return y1
        val = y0 + ((p_platt - x0) / span) * (y1 - y0)
        return min(1.0, max(0.0, val))

    def predict_proba(self, z_vec: Sequence[float]) -> float:
        margin = self.decision_function(z_vec)
        p_platt = _stable_sigmoid(self.platt_a * margin + self.platt_b)
        return self._apply_isotonic(p_platt)

    def evaluate(self, z_vec: Sequence[float], *, threshold: float | None = None) -> dict[str, Any]:
        thr = self.decision_threshold if threshold is None else float(threshold)
        margin = self.decision_function(z_vec)
        p_platt = _stable_sigmoid(self.platt_a * margin + self.platt_b)
        p_cal = self._apply_isotonic(p_platt)
        return {
            "raw_margin": round(margin, 6),
            "platt_prob": round(p_platt, 6),
            "calibrated_prob": round(p_cal, 6),
            "threshold": thr,
            "accept_recommendation": bool(p_cal >= thr),
            "features": {self.feature_names[i]: round(float(z_vec[i]), 6) for i in range(self.n_features)},
            "schema": self.schema,
            "payload_sha256": self.payload_sha256,
            "epistemic_firewall": EPISTEMIC_FIREWALL,
            "advisory_only": True,
        }


_DEFAULT_CALIBRATOR: IsotonicRbfCalibrator | None = None


def get_default_calibrator() -> IsotonicRbfCalibrator:
    global _DEFAULT_CALIBRATOR
    if _DEFAULT_CALIBRATOR is None:
        _DEFAULT_CALIBRATOR = IsotonicRbfCalibrator.from_json_file()
    return _DEFAULT_CALIBRATOR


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
    vocab_size: int | None = None,
    fok: float | None = None,
    jol: float | None = None,
) -> dict[str, Any]:
    """Evaluate the 3-invariant Operational Metacognition white-box control gate with calibrated confidence."""
    if top_k_only:
        parsed_top = _validate_non_negative_probs(probs)
        clean_top = [p for p in parsed_top if p > 0.0]
        if not clean_top:
            raise ValueError("Probability vector must contain at least one positive value.")
        sum_top = math.fsum(clean_top)
        if sum_top > 1.0:
            clean_top = [p / sum_top for p in clean_top]
        eff_vocab = max(len(clean_top), int(vocab_size)) if vocab_size is not None else max(len(clean_top), DEFAULT_VOCAB_SIZE)
        bounds = topk_bounds(clean_top, tau=tau, vocab_size=eff_vocab)
        a_tau_min = int(bounds["a_tau_min"])
        a_tau_max = int(bounds["a_tau_max"])
        a_tau = a_tau_min
        phi4 = float(bounds["phi4_min"])
        h_bits = shannon_entropy_bits(clean_top)
        m2 = brier_collision(clean_top)
        p_max = max(clean_top)
        reported_vocab = eff_vocab
        dist_for_peer = clean_top
        unimodal_ok = (a_tau_min == 1 and a_tau_max == 1)
        zero_options = (a_tau_max == 0)
    else:
        norm = _normalize(probs)
        eff_vocab = max(len(norm), int(vocab_size)) if vocab_size is not None else len(norm)
        a_tau = accessible_volume(norm, tau=tau)
        a_tau_min = a_tau
        a_tau_max = a_tau
        phi4 = quartic_sharpness(norm)
        h_bits = shannon_entropy_bits(norm)
        m2 = brier_collision(norm)
        p_max = max(norm)
        reported_vocab = eff_vocab
        bounds = topk_bounds(sorted(norm, reverse=True)[:16], tau=tau, vocab_size=eff_vocab)
        dist_for_peer = norm
        unimodal_ok = (a_tau == 1)
        zero_options = (a_tau == 0)

    consensus: dict[str, Any] | None = None
    dk_val = 0.0
    if peer_probs is not None:
        consensus = theorem15_consensus([dist_for_peer, peer_probs])
        dk_val = float(consensus["d_k_normalized"])

    # Evaluate SHA-256-verified IsotonicRbfCalibrator over [fok, jol, a_tilde_tau, m4_root, c_k]
    fok_v = min(1.0, max(0.0, float(fok) if fok is not None else p_max))
    jol_v = min(1.0, max(0.0, float(jol) if jol is not None else max(phi4, m2)))
    a_eff = a_tau_max if top_k_only else a_tau
    if a_eff == 0:
        a_tilde_v = 1.0
    elif a_eff == 1:
        a_tilde_v = 1.0 / 16.0
    else:
        a_tilde_v = min(1.0, float(a_eff) / float(min(max(reported_vocab, 8), 16)))
    c_k_v = min(1.0, max(0.0, (1.0 - dk_val) * phi4))
    cal_doc = get_default_calibrator().evaluate((fok_v, jol_v, a_tilde_v, min(1.0, max(0.0, phi4)), c_k_v))
    calibrated_confidence = float(cal_doc["calibrated_prob"])

    if unimodal_ok and phi4 >= phi4_threshold and dk_val <= dk_threshold:
        verdict = "COMMIT_LOCAL"
        reason = (
            f"One sharp option above tau={tau:.2f} (A_tau=1, Phi_4={phi4:.4f} >= {phi4_threshold:.2f}, "
            f"D_K={dk_val:.4f} <= {dk_threshold:.2f}, P_cal={calibrated_confidence:.4f}). "
            "Safe for zero-cost local commit."
        )
    elif zero_options:
        verdict = "ABSTAIN_ESCALATE"
        reason = (
            f"Zero options cleared tau={tau:.2f} (A_tau=0, Phi_4={phi4:.4f}, P_cal={calibrated_confidence:.4f}). "
            "Halt local guess and escalate or request grounding."
        )
    else:
        verdict = "DELIBERATE"
        vol_desc = f"[{a_tau_min},{a_tau_max}]" if top_k_only and a_tau_min != a_tau_max else str(a_tau)
        reason = (
            f"Competing alternatives, tail uncertainty, or cross-model disagreement detected "
            f"(A_tau={vol_desc}, Phi_4={phi4:.4f}, D_K={dk_val:.4f}, P_cal={calibrated_confidence:.4f}). "
            "Trigger cross-family referee or escalate."
        )

    return {
        "verdict": verdict,
        "reason": reason,
        "tau": tau,
        "vocab_size": reported_vocab,
        "p_max": round(p_max, 6),
        "a_tau": a_tau,
        "phi4": round(phi4, 6),
        "m2": round(m2, 6),
        "shannon_bits": round(h_bits, 6),
        "calibrated_confidence": round(calibrated_confidence, 6),
        "calibration": cal_doc,
        "topk_bounds": bounds,
        "consensus": consensus,
        "thresholds": {
            "tau": tau,
            "phi4_min": phi4_threshold,
            "dk_max": dk_threshold,
        },
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }


# ---------------------------------------------------------------------------
# Paper #40: Cluster-Quotiented Bandpass KKT, Theorem 4 Clone Amplification,
#            and EQ-05 Bicameral Stagnation Gate
# ---------------------------------------------------------------------------


def _log_sum_exp(vals: Sequence[float]) -> float:
    m = max(vals)
    return m + math.log(math.fsum(math.exp(v - m) for v in vals))


def _solve_capped_tsallis_raw(
    q_scores: Sequence[float],
    *,
    alpha: float = 1.75,
    lam: float = 0.35,
    tau_max: float = 0.25,
) -> tuple[list[float], float, float, float]:
    """Solve Capped-Tsallis KKT variational policy p*(x) in [0, eff_tau_max] summing to 1."""
    n = len(q_scores)
    if n == 0:
        raise ValueError("q_scores must be non-empty.")
    if not math.isfinite(alpha) or alpha <= 1.0:
        raise ValueError("alpha must be finite and strictly > 1.0.")
    if not math.isfinite(lam) or lam <= 0.0:
        raise ValueError("lam must be finite and strictly > 0.0.")
    if not math.isfinite(tau_max) or not (0.0 < tau_max <= 1.0):
        raise ValueError("tau_max must lie in (0.0, 1.0].")

    eff_cap = min(1.0, max(float(tau_max), 1.0 / float(n)))
    q_max = max(q_scores)
    q_min = min(q_scores)
    qs = [float(q) - q_max for q in q_scores]

    am1 = alpha - 1.0
    inv_am1 = 1.0 / am1
    scale = am1 / (alpha * lam)
    cap_delta = (alpha * lam / am1) * (eff_cap ** am1)

    def _eval(mu_s: float) -> list[float]:
        out: list[float] = []
        for q in qs:
            arg = scale * (q - mu_s)
            if arg <= 0.0:
                out.append(0.0)
            else:
                val = arg ** inv_am1
                out.append(eff_cap if val > eff_cap else val)
        return out

    lo = (q_min - q_max) - cap_delta - 1.0
    hi = 0.0
    mu_s = 0.5 * (lo + hi)
    probs = _eval(mu_s)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        cand = _eval(mid)
        s_mid = math.fsum(cand)
        mu_s = mid
        probs = cand
        if abs(s_mid - 1.0) <= 1e-14 or mid == lo or mid == hi:
            break
        if s_mid > 1.0:
            lo = mid
        else:
            hi = mid

    s_final = math.fsum(probs)
    kkt_res = abs(s_final - 1.0)
    if s_final > 0.0 and abs(s_final - 1.0) > 0.0:
        probs = [min(eff_cap, p / s_final) for p in probs]
        rem_fix = 1.0 - math.fsum(probs)
        if abs(rem_fix) > 1e-15:
            for idx in sorted(range(n), key=lambda i: q_scores[i], reverse=True):
                if probs[idx] > 0.0 and probs[idx] + rem_fix <= eff_cap + 1e-14:
                    probs[idx] += rem_fix
                    break
    return probs, q_max + mu_s, eff_cap, kkt_res


def solve_cluster_bandpass_kkt(
    scores: Sequence[float],
    cluster_ids: Sequence[Any] | None = None,
    alpha: float = 1.75,
    tau_min: float = 0.02,
    tau_max: float = 0.25,
    *,
    lam: float = 0.35,
) -> dict[str, Any]:
    """Paper #40 Cluster-Quotiented Bandpass KKT with 0.0% sub-floor tail leak and Vendi >= 1/tau_max.

    Quotients candidates into equivalence clusters before solving Capped-Tsallis KKT so
    synonym-splitting cannot bypass tau_max, prunes sub-floor clusters to exact 0.0 mass
    (0.0% tail leak), and guarantees Shannon/Collision Vendi diversity >= 1 / eff_tau_max.
    """
    if not scores:
        raise ValueError("scores must be non-empty.")
    q_vals: list[float] = []
    for raw_s in scores:
        if isinstance(raw_s, bool) or not math.isfinite(float(raw_s)):
            raise ValueError("scores must contain finite numeric floats.")
        q_vals.append(float(raw_s))
    n = len(q_vals)
    if cluster_ids is not None and len(cluster_ids) != n:
        raise ValueError("cluster_ids length must match scores length.")
    if not (0.0 <= tau_min < tau_max <= 1.0):
        raise ValueError("Require 0.0 <= tau_min < tau_max <= 1.0.")

    labels = [str(cluster_ids[i]) for i in range(n)] if cluster_ids is not None else [f"C{i + 1}" for i in range(n)]
    cluster_order: list[str] = []
    cluster_members: dict[str, list[int]] = {}
    for idx, cid in enumerate(labels):
        if cid not in cluster_members:
            cluster_order.append(cid)
            cluster_members[cid] = []
        cluster_members[cid].append(idx)

    m_clusters = len(cluster_order)
    q_clust = [_log_sum_exp([q_vals[idx] for idx in cluster_members[cid]]) for cid in cluster_order]
    min_required_clusters = math.ceil(1.0 / tau_max - 1e-12)

    active_c_indices = list(range(m_clusters))
    p_clust_active, mu_star, eff_cap, kkt_res = _solve_capped_tsallis_raw(
        q_clust, alpha=alpha, lam=lam, tau_max=tau_max
    )

    # Iteratively prune any sub-floor (0 < p < tau_min) clusters while support >= ceil(1/eff_cap)
    # so sub-floor tail leak is strictly 0.0%.
    while True:
        sub_floor_locs = [loc for loc, pv in enumerate(p_clust_active) if 0.0 < pv < tau_min]
        if not sub_floor_locs:
            break
        kept_locs = [loc for loc, pv in enumerate(p_clust_active) if pv >= tau_min]
        if len(kept_locs) < math.ceil(1.0 / eff_cap - 1e-12):
            # Prune weakest sub-floor cluster one at a time if still above minimum support
            positive_locs = [loc for loc, pv in enumerate(p_clust_active) if pv > 0.0]
            if len(positive_locs) <= math.ceil(1.0 / eff_cap - 1e-12):
                break
            weakest = min(sub_floor_locs, key=lambda loc: p_clust_active[loc])
            kept_locs = [loc for loc in positive_locs if loc != weakest]
        active_c_indices = [active_c_indices[loc] for loc in kept_locs]
        sub_q = [q_clust[c_i] for c_i in active_c_indices]
        p_clust_active, mu_star, eff_cap, kkt_res = _solve_capped_tsallis_raw(
            sub_q, alpha=alpha, lam=lam, tau_max=tau_max
        )

    p_clust = [0.0] * m_clusters
    for loc, c_i in enumerate(active_c_indices):
        p_clust[c_i] = p_clust_active[loc]

    token_probs_within = [0.0] * n
    token_probs_gist = [0.0] * n
    clusters_out: list[dict[str, Any]] = []
    for c_i, cid in enumerate(cluster_order):
        members = cluster_members[cid]
        pc = p_clust[c_i]
        best_member = max(members, key=lambda i: q_vals[i])
        token_probs_gist[best_member] = pc
        if pc > 0.0:
            mq = [q_vals[i] for i in members]
            mq_max = max(mq)
            mexp = [math.exp(v - mq_max) for v in mq]
            msum = math.fsum(mexp)
            for loc_m, orig_i in enumerate(members):
                token_probs_within[orig_i] = pc * (mexp[loc_m] / msum)
        clusters_out.append(
            {
                "cluster_id": cid,
                "member_indices": members,
                "member_count": len(members),
                "q_cluster": round(q_clust[c_i], 6),
                "cluster_prob": round(pc, 6),
                "representative_index": best_member,
            }
        )

    tail_leak = math.fsum(pc for pc in p_clust if 0.0 < pc < tau_min)
    surviving_clusters = sum(1 for pc in p_clust if pc > 0.0)
    max_cluster_prob = max(p_clust) if p_clust else 0.0
    h_nats = -math.fsum(pc * math.log(pc) for pc in p_clust if pc > 0.0)
    vendi_q1 = math.exp(h_nats) if surviving_clusters > 0 else 0.0
    m2_clust = math.fsum(pc * pc for pc in p_clust if pc > 0.0)
    vendi_q2 = (1.0 / m2_clust) if m2_clust > 0.0 else 0.0
    vendi_floor = 1.0 / eff_cap

    return {
        "contract": "zoe-paper40-cluster-bandpass/v1",
        "candidate_count": n,
        "cluster_count": m_clusters,
        "surviving_clusters": surviving_clusters,
        "min_required_clusters": min_required_clusters,
        "alpha": alpha,
        "lam": lam,
        "tau_min": tau_min,
        "requested_tau_max": tau_max,
        "effective_tau_max": round(eff_cap, 6),
        "mu_star": round(mu_star, 8),
        "kkt_residual": round(kkt_res, 12),
        "tail_leak": round(tail_leak, 8),
        "tail_leak_pct": round(100.0 * tail_leak, 6),
        "max_cluster_prob": round(max_cluster_prob, 6),
        "monopoly_cap_satisfied": max_cluster_prob <= eff_cap + 1e-6,
        "vendi_score": round(vendi_q1, 6),
        "vendi_q2": round(vendi_q2, 6),
        "vendi_lower_bound": round(vendi_floor, 6),
        "vendi_bound_satisfied": vendi_q1 + 1e-9 >= vendi_floor,
        "abstain_and_widen": bool(m_clusters < min_required_clusters or surviving_clusters == 0),
        "cluster_probs": [round(pc, 6) for pc in p_clust],
        "token_probs": [round(tp, 6) for tp in token_probs_within],
        "token_probs_gist": [round(tp, 6) for tp in token_probs_gist],
        "clusters": clusters_out,
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }


def theorem4_clone_amplification(
    base_error_p: float,
    n_clones: int = 3,
    distinct_families: int = 1,
) -> dict[str, Any]:
    """Paper #40 Theorem 4 Clone Amplification: P_maj(err) - p = p(1 - p)(2p - 1) and family cap tau_max <= 1/K_families."""
    if isinstance(base_error_p, bool) or not math.isfinite(float(base_error_p)):
        raise ValueError("base_error_p must be a finite float in [0.0, 1.0].")
    p = float(base_error_p)
    if not (0.0 <= p <= 1.0):
        raise ValueError("base_error_p must lie in [0.0, 1.0].")
    n = int(n_clones)
    k_fam = int(distinct_families)
    if n < 1:
        raise ValueError("n_clones must be >= 1.")
    if k_fam < 1:
        raise ValueError("distinct_families must be >= 1.")

    # Exact closed-form 3-voter polynomial: P_maj,3(err) - p = p(1 - p)(2p - 1)
    exact_3voter_delta = p * (1.0 - p) * (2.0 * p - 1.0)
    maj_threshold = (n // 2) + 1
    p_maj_err = math.fsum(
        math.comb(n, k) * (p ** k) * ((1.0 - p) ** (n - k))
        for k in range(maj_threshold, n + 1)
    )
    delta_err = p_maj_err - p
    tau_max_cap = 1.0 / float(k_fam)
    homogeneous_warning = (n > k_fam) or (k_fam < 2 and n >= 2)
    error_amplified = delta_err > 1e-15

    warning_msg: str | None = None
    if homogeneous_warning:
        warning_msg = (
            f"HOMOGENEOUS_CLONE_VOTE_WARNING: {n} voters across only {k_fam} model family(ies); "
            f"shared blind spots (p > 0.5) amplify majority error (delta={delta_err:+.6f}). "
            f"Enforce tau_max <= {tau_max_cap:.4f} (1/K_families) and add orthogonal model families."
        )

    return {
        "theorem": "Paper #40 Theorem 4 (Clone Error Amplification)",
        "base_error_p": round(p, 6),
        "n_clones": n,
        "distinct_families": k_fam,
        "p_majority_error": round(p_maj_err, 6),
        "majority_minus_base": round(delta_err, 6),
        "exact_3voter_polynomial_delta": round(exact_3voter_delta, 6),
        "error_amplified": error_amplified,
        "tau_max_family_cap": round(tau_max_cap, 6),
        "homogeneous_clone_warning": homogeneous_warning,
        "warning": warning_msg,
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }


def bicameral_stagnation_gate(
    a_tau_history: Sequence[int | float],
    info_gain_bits: float | Sequence[float],
    eps_bits: float = 0.02,
) -> dict[str, Any]:
    """Paper #40 EQ-05 Data Processing Inequality (DPI) closed-loop stagnation & unjustified-narrowing gate."""
    hist = [float(v) for v in a_tau_history]
    if isinstance(info_gain_bits, Sequence) and not isinstance(info_gain_bits, (str, bytes)):
        latest_ig = float(info_gain_bits[-1]) if len(info_gain_bits) > 0 else 0.0
    else:
        latest_ig = float(info_gain_bits)
    eps = float(eps_bits)
    if eps < 0.0 or not math.isfinite(eps) or not math.isfinite(latest_ig):
        raise ValueError("info_gain_bits and eps_bits must be finite with eps_bits >= 0.")

    if not hist:
        return {
            "equation": "EQ-05 (DPI Closed-Loop Stagnation Gate)",
            "halt": True,
            "verdict": "HALT_EMPTY_HISTORY",
            "reason": "Empty Accessible Volume trajectory; halt closed loop.",
            "latest_a_tau": 0.0,
            "delta_a_tau": 0.0,
            "stagnation_streak": 0,
            "info_gain_bits": round(latest_ig, 6),
            "eps_bits": eps,
            "unjustified_narrowing": False,
            "invariants": dict(CONSTITUTIONAL_INVARIANTS),
        }

    a_curr = hist[-1]
    a_prev = hist[-2] if len(hist) >= 2 else a_curr
    delta_a = a_curr - a_prev

    streak = 1
    for idx in range(len(hist) - 2, -1, -1):
        if abs(hist[idx] - a_curr) <= 1e-9:
            streak += 1
        else:
            break

    unjustified_narrowing = len(hist) >= 2 and (delta_a < -1e-9) and (latest_ig <= eps)

    if a_curr <= 0.0:
        halt = True
        verdict = "HALT_ABSTAIN_ZERO_VOLUME"
        reason = "Accessible Volume dropped to 0; abstain and request external grounding."
    elif unjustified_narrowing:
        halt = True
        verdict = "HALT_UNJUSTIFIED_NARROWING_DPI"
        reason = (
            f"Accessible Volume narrowed ({a_prev:g} -> {a_curr:g}) while external info gain "
            f"({latest_ig:.4f} bits) <= eps_bits ({eps:.4f} bits); EQ-05 DPI blocks echo-chamber collapse."
        )
    elif len(hist) >= 2 and latest_ig <= eps:
        halt = True
        verdict = "HALT_CONVERGED_DPI" if a_curr == 1.0 else "HALT_STAGNATION_REQUEST_EVIDENCE"
        reason = (
            f"Closed-loop DPI stagnation (A_tau={a_curr:g}, streak={streak}, info_gain={latest_ig:.4f} <= {eps:.4f} bits); "
            "halt self-refinement and inject external verifier/evidence."
        )
    else:
        halt = False
        verdict = "CONTINUE_OPEN_LOOP_GAIN" if latest_ig > eps else "CONTINUE_INITIAL_OBSERVATION"
        reason = (
            f"Verified information gain ({latest_ig:.4f} > {eps:.4f} bits) supports continued refinement."
            if latest_ig > eps
            else "Initial step recorded; external information gain required on subsequent iterations."
        )

    return {
        "equation": "EQ-05 (DPI Closed-Loop Stagnation Gate)",
        "halt": halt,
        "verdict": verdict,
        "reason": reason,
        "latest_a_tau": a_curr,
        "delta_a_tau": delta_a,
        "stagnation_streak": streak,
        "info_gain_bits": round(latest_ig, 6),
        "eps_bits": eps,
        "unjustified_narrowing": unjustified_narrowing,
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }
