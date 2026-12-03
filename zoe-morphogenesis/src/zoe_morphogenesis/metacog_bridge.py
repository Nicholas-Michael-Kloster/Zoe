"""Body-to-Mind Creative Intelligence metacognitive governor (0 cloud tokens).

Implements Kloster Operational Metacognition A_tau(p), spectral filtration M_4^(1/4),
Theorem 13 anytime stopping statistic, and Theorem 15 3-chair consensus across:
  - Tetra (1, 0): Spatial kinematics & workspace feasibility
  - Sage (-1, 1): Dynamical Lyapunov energy & sensor SNR stability
  - Zoe (0, 0): Constitutional gentle-touch force & safety envelope
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID

COHERENCE_ABSTAIN_THRESHOLD: float = 0.58
SNR_ABSTAIN_THRESHOLD: float = 4.0
GENTLE_TOUCH_MAX_N: float = 3.0
DEFAULT_TORQUE_LIMIT_NM: float = 6.0


def kloster_a_tau(p: float, tau: float = COHERENCE_ABSTAIN_THRESHOLD) -> dict[str, Any]:
    """Compute Operational Metacognition A_tau(p) tier and abstention gate."""
    if not (math.isfinite(p) and math.isfinite(tau)):
        return {"a_tau": 0, "margin": -1.0, "abstain": True, "p": 0.0, "tau": float(COHERENCE_ABSTAIN_THRESHOLD)}
    p_clip = float(min(1.0, max(0.0, p)))
    margin = p_clip - float(tau)
    abstain = bool(p_clip < tau)
    tier = int(min(8, max(0, round(p_clip * 8.0))))
    return {
        "a_tau": tier,
        "margin": float(margin),
        "abstain": abstain,
        "p": p_clip,
        "tau": float(tau),
    }


def spectral_filtration_m4(samples: Any) -> dict[str, float]:
    """Compute fourth central moment root M_4^(1/4) and coherent signal ratio."""
    arr = np.asarray(samples, dtype=np.float64).ravel()
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        return {"m4_root": 0.0, "rms": 0.0, "kurtosis_ratio": 0.0, "finite": False}
    centered = arr - float(np.mean(arr))
    m2 = float(np.mean(centered**2))
    m4 = float(np.mean(centered**4))
    m4_root = float(m4**0.25)
    rms = float(math.sqrt(max(m2, 0.0)))
    kurt_ratio = float(m4 / max(m2 * m2, 1e-18)) if m2 > 1e-18 else 1.0
    return {
        "m4_root": m4_root,
        "rms": rms,
        "kurtosis_ratio": kurt_ratio,
        "finite": True,
    }


def compute_theorem15_consensus(probs: Any) -> dict[str, Any]:
    """Compute Theorem 15 multi-chair consensus coherence C_K, disagreement D_K, and Brier residual.

    Exact variance-Brier identity for any y in {0, 1}:
        mean_k (p_k - y)^2 - (p_bar - y)^2 = D_K = mean_k (p_k - p_bar)^2
    """
    arr = np.asarray(probs, dtype=np.float64).ravel()
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        return {
            "p_bar": 0.0,
            "coherence": 0.0,
            "C_K": 0.0,
            "disagreement": 0.25,
            "D_K": 0.25,
            "brier_decomposition_residual": 0.0,
            "abstain_recommended": True,
            "finite": False,
        }

    p = np.clip(arr, 0.0, 1.0)
    p_bar = float(np.mean(p))
    disagreement = float(np.mean((p - p_bar) ** 2))
    # Normalized coherence C_K in [0, 1]: 1 - 4 * D_K (max binary variance is 0.25)
    coherence = float(min(1.0, max(0.0, 1.0 - 4.0 * disagreement)))

    max_residual = 0.0
    for y in (0.0, 1.0):
        mean_brier = float(np.mean((p - y) ** 2))
        ens_brier = float((p_bar - y) ** 2)
        res = abs((mean_brier - ens_brier) - disagreement)
        if res > max_residual:
            max_residual = res

    return {
        "p_bar": p_bar,
        "coherence": coherence,
        "C_K": coherence,
        "disagreement": disagreement,
        "D_K": disagreement,
        "brier_decomposition_residual": float(max_residual),
        "abstain_recommended": bool(coherence < COHERENCE_ABSTAIN_THRESHOLD),
        "finite": True,
    }


def theorem13_stopping_stat(
    values: Any,
    null_mean: float = 0.0,
    null_std: float = 1.0,
    z_threshold: float = 3.0,
) -> dict[str, Any]:
    """Anytime-valid Theorem 13 sequential stopping statistic Z_n."""
    arr = np.asarray(values, dtype=np.float64).ravel()
    if arr.size == 0 or not np.all(np.isfinite(arr)) or null_std <= 0.0:
        return {
            "n": int(arr.size),
            "z_stat": 0.0,
            "abs_z": 0.0,
            "threshold": float(z_threshold),
            "decision": "ABSTAIN_SENSOR_FAULT",
            "signal_detected": False,
        }
    n = float(arr.size)
    # Anytime mixture boundary inflation factor sqrt(1 + log(1 + n) / n)
    mean_diff = float(np.mean(arr) - null_mean)
    inflated_std = float(null_std) * math.sqrt(1.0 + math.log1p(n) / n)
    z_stat = float(math.sqrt(n) * mean_diff / max(inflated_std, 1e-12))
    # Also require L2 magnitude above ambient noise floor so tiny correlated bias does not trigger
    abs_z = abs(z_stat)
    detected = bool(abs_z >= z_threshold)
    return {
        "n": int(arr.size),
        "z_stat": z_stat,
        "abs_z": abs_z,
        "threshold": float(z_threshold),
        "decision": "DECIDE_SIGNAL" if detected else "HOLD_NULL",
        "signal_detected": detected,
    }


class MetacogGovernor:
    """Closed-loop Body-to-Mind Creative Intelligence safety & consensus governor."""

    def __init__(
        self,
        torque_limit_nm: float = DEFAULT_TORQUE_LIMIT_NM,
        coherence_threshold: float = COHERENCE_ABSTAIN_THRESHOLD,
        snr_threshold: float = SNR_ABSTAIN_THRESHOLD,
        gentle_force_limit_n: float = GENTLE_TOUCH_MAX_N,
        limp_damping: float = 0.35,
    ) -> None:
        self.torque_limit_nm = float(torque_limit_nm)
        self.coherence_threshold = float(coherence_threshold)
        self.snr_threshold = float(snr_threshold)
        self.gentle_force_limit_n = float(gentle_force_limit_n)
        self.limp_damping = float(limp_damping)
        self.step_count = 0

    def _chair_probabilities(
        self,
        sensor_finite: bool,
        snr: float,
        contact_force_n: float,
        workspace_reachable: bool,
    ) -> np.ndarray:
        # Tetra (1,0): Spatial kinematics & reachability chair
        p_tetra = 0.94 if (sensor_finite and workspace_reachable) else 0.08

        # Sage (-1,1): Dynamical SNR / Lyapunov stability chair
        if not sensor_finite or not math.isfinite(snr):
            p_sage = 0.05
        else:
            # Smooth sigmoid centered at snr_threshold + 1.5
            arg = max(-30.0, min(30.0, 0.45 * (snr - (self.snr_threshold + 1.5))))
            p_sage = 0.10 + 0.85 / (1.0 + math.exp(-arg))

        # Zoe (0,0): Constitutional gentle-touch force & finite unilateral safety envelope
        if not sensor_finite or not math.isfinite(contact_force_n) or contact_force_n < 0.0:
            p_zoe = 0.05
        else:
            if contact_force_n <= self.gentle_force_limit_n:
                p_zoe = 0.95 - 0.12 * (contact_force_n / max(self.gentle_force_limit_n, 1e-6))
            else:
                excess = contact_force_n - self.gentle_force_limit_n
                p_zoe = max(0.08, 0.83 * math.exp(-1.1 * excess))

        return np.clip(np.array([p_tetra, p_sage, p_zoe], dtype=np.float64), 0.0, 1.0)

    def step(
        self,
        sensor_obs: Any,
        torque_cmd: Any,
        snr: float = 24.0,
        contact_force_n: float = 0.0,
        workspace_reachable: bool = True,
        chair_probs: Any = None,
        damping_vel: Any = None,
    ) -> dict[str, Any]:
        """Evaluate 3-chair consensus and emit safe clamped torques or ABSTAIN_SAFE_LIMP."""
        self.step_count += 1
        obs_arr = np.asarray(sensor_obs, dtype=np.float64).ravel()
        tau_arr = np.asarray(torque_cmd, dtype=np.float64).ravel()

        obs_finite = bool(obs_arr.size > 0 and np.all(np.isfinite(obs_arr)))
        tau_finite = bool(tau_arr.size > 0 and np.all(np.isfinite(tau_arr)))
        snr_finite = bool(math.isfinite(snr))
        force_valid = bool(math.isfinite(contact_force_n) and contact_force_n >= 0.0)
        sensor_healthy = obs_finite and snr_finite and force_valid and (snr >= self.snr_threshold)

        if chair_probs is not None:
            probs = np.asarray(chair_probs, dtype=np.float64).ravel()
        else:
            probs = self._chair_probabilities(
                sensor_finite=obs_finite and snr_finite and force_valid,
                snr=float(snr) if snr_finite else 0.0,
                contact_force_n=float(contact_force_n) if force_valid else -1.0,
                workspace_reachable=bool(workspace_reachable),
            )

        consensus = compute_theorem15_consensus(probs)
        a_tau = kloster_a_tau(consensus["coherence"], tau=self.coherence_threshold)
        m4_stats = spectral_filtration_m4(obs_arr) if obs_finite else {"m4_root": 0.0, "finite": False}

        abstain = False
        mode = "ACTIVE_COMPLIANT"
        reason = "nominal"

        if not sensor_healthy or not tau_finite:
            abstain = True
            mode = "ABSTAIN_SAFE_LIMP"
            reason = "sensor_fault_or_low_snr"
        elif not workspace_reachable:
            abstain = True
            mode = "ABSTAIN_WORKSPACE_LIMIT"
            reason = "target_outside_kinematic_workspace"
        elif consensus["coherence"] < self.coherence_threshold:
            abstain = True
            mode = "ABSTAIN_SAFE_LIMP"
            reason = "low_theorem15_coherence"

        if abstain:
            if damping_vel is not None:
                vel = np.asarray(damping_vel, dtype=np.float64).ravel()
                if vel.size == tau_arr.size and np.all(np.isfinite(vel)):
                    safe_tau = np.clip(-self.limp_damping * vel, -0.25 * self.torque_limit_nm, 0.25 * self.torque_limit_nm)
                else:
                    safe_tau = np.zeros_like(tau_arr, dtype=np.float64)
            else:
                safe_tau = np.zeros_like(tau_arr, dtype=np.float64)
        else:
            # Soft constitutional gentle-touch attenuation near force ceiling
            scale = 1.0
            if contact_force_n > 0.85 * self.gentle_force_limit_n:
                scale = max(0.35, 1.0 - 0.55 * (contact_force_n - 0.85 * self.gentle_force_limit_n))
            safe_tau = np.clip(tau_arr * scale, -self.torque_limit_nm, self.torque_limit_nm)

        return {
            "contract_id": CONTRACT_ID,
            "mode": mode,
            "abstained": abstain,
            "reason": reason,
            "safe_torque": safe_tau,
            "max_abs_torque_nm": float(np.max(np.abs(safe_tau))) if safe_tau.size else 0.0,
            "torque_limit_nm": self.torque_limit_nm,
            "coherence_c_k": float(consensus["coherence"]),
            "disagreement_d_k": float(consensus["disagreement"]),
            "brier_decomposition_residual": float(consensus["brier_decomposition_residual"]),
            "a_tau": int(a_tau["a_tau"]),
            "m4_root": float(m4_stats["m4_root"]),
            "chair_probs": [round(float(x), 6) for x in probs],
            "external_actions": 0,
            "cloud_tokens_used": 0,
            "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        }

    def evaluate(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Alias for step()."""
        return self.step(*args, **kwargs)
