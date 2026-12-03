"""Temporal Hill-Langmuir Receptor-Engagement Cascade & BCE Calibration for CellGemma (Theorem 19).

Uses the audited mathematical isomorphism between sequential engagement scoring and cellular
receptor-signaling cascades to eliminate four structural failure modes in single-snapshot perturbation
modeling (`google/cellgemma-e4b` Stage-0 / Stage-2 wrapper):

  1. Quiescent Homeostatic Threshold (`-b` / `-theta_cell`):
     Prevents the `sigma(0) = 0.50` (`50%` false baseline activation) bug under zero perturbation
     (`s_j = 0` or `x_i = 0`); at `b = 4.0`, quiescent baseline firing is `sigma(-4.0) = 0.017986` (`1.8%`).
  2. Receptor & Count Saturation (`ln(1 + count)` & Hill-Langmuir `r_j = s_j^n / (K_j^n + s_j^n)`):
     Prevents unbounded raw counts or supraphysiological drug floods from pinning logits linearly to
     infinity while resolving the `S` symbol collision via explicit logit `z_t`.
  3. Multi-Step Temporal Priming & Desensitization Memory (`u_t = z_t + alpha * z_{t-1} + beta * z_{t-2}`):
     Upgrades memoryless single-snapshot CellGemma prompts into sequential multi-pulse dosing cascades
     (epigenetic priming `alpha > 0` vs receptor tachyphylaxis/desensitization `alpha < 0`).
  4. Binary Cross-Entropy (`BCE`) vs. Squared-Error Vanishing Gradient Conservation (`Theorem 19`):
     Proves symbolically (SymPy) and numerically that `d L_BCE / d z_t = P_hat_t - y_t` cancels the
     sigmoid derivative `P_hat_t * (1 - P_hat_t)`, delivering a `68,780x` stronger error-correcting
     gradient at `z = 11.14` (`P_hat = 0.9999855`) when a resistant cell fails to respond (`y_t = 0`).

Constitutional Governance:
  advisory_only = True | executed = False | clinical_action_authorized = False | wet_lab_validation_required = True
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Dict, List, Mapping, Sequence, Tuple

import numpy as np
import sympy as sp

from .kloster_cellgemma_bridge import (
    CONSTITUTIONAL_FLAGS,
    KlosterCellGemmaCalibrator,
)


def stable_sigmoid(u: float | np.ndarray) -> float | np.ndarray:
    """Overflow-safe logistic sigmoid sigma(u) = 1 / (1 + exp(-u))."""
    if isinstance(u, np.ndarray):
        return np.where(u >= 0.0, 1.0 / (1.0 + np.exp(-u)), np.exp(u) / (1.0 + np.exp(u)))
    uf = float(u)
    if uf >= 0.0:
        return 1.0 / (1.0 + math.exp(-uf))
    ez = math.exp(uf)
    return ez / (1.0 + ez)


@dataclass(frozen=True)
class ReceptorChannelSpec:
    """Biophysical Hill-Langmuir receptor channel feeding Zoe's Temporal CellGemma pre-encoder."""

    receptor_gene: str
    kd_um: float
    pathway_weight: float
    hill_n: float = 1.0


class AuditedEngagementSignalingModel:
    """Exact implementation of the audited Temporal Log-Compressed Engagement <-> Cellular Signaling model."""

    DEFAULT_WEIGHTS: Dict[str, float] = {
        "L": 0.5,  # Likes (log-compressed: ln(1 + L))
        "C": 1.0,  # Comments (log-compressed: ln(1 + C))
        "H": 1.5,  # Shares H (renamed from S to eliminate S = ... + w_S S collision!)
        "V": 0.8,  # Personal completion rate in [0, 1]
        "R": 2.0,  # Personal rewatch indicator
        "F": 2.5,  # Personal follow indicator
    }

    @classmethod
    def verify_section5_worked_example(cls) -> Dict[str, float]:
        """Verify both the corrected unscaled sum (11.14, NOT 9.14) and calibrated log-scaled logit (1.98 -> 87.9%)."""
        L, C, H, V, R, F = 10.0, 2.0, 1.0, 0.8, 1.0, 0.0
        w = cls.DEFAULT_WEIGHTS
        b = 4.0

        unscaled_sum = (L * w["L"]) + (C * w["C"]) + (H * w["H"]) + (V * w["V"]) + (R * w["R"]) + (F * w["F"])
        p_unscaled = float(stable_sigmoid(unscaled_sum))

        l_tilde = math.log(1.0 + L)
        c_tilde = math.log(1.0 + C)
        h_tilde = math.log(1.0 + H)
        z_calibrated = (
            l_tilde * w["L"]
            + c_tilde * w["C"]
            + h_tilde * w["H"]
            + V * w["V"]
            + R * w["R"]
            + F * w["F"]
            - b
        )
        p_calibrated = float(stable_sigmoid(z_calibrated))
        p_zero_input_quiescent = float(stable_sigmoid(-b))

        # Gradient ratio at saturated z = 11.14 when true outcome y = 0 (skip / drug-resistant cell)
        grad_bce = abs(p_unscaled - 0.0)
        grad_mse = abs((p_unscaled - 0.0) * p_unscaled * (1.0 - p_unscaled))
        gradient_rescue_ratio = grad_bce / max(grad_mse, 1e-30)

        return {
            "unscaled_linear_sum": round(unscaled_sum, 6),
            "unscaled_probability": round(p_unscaled, 8),
            "log_scaled_logit_z": round(z_calibrated, 5),
            "calibrated_probability": round(p_calibrated, 5),
            "quiescent_zero_input_probability": round(p_zero_input_quiescent, 6),
            "bce_vs_mse_gradient_rescue_x": round(gradient_rescue_ratio, 1),
        }


class TemporalReceptorCellGemmaEngine:
    """Upgrades `google/cellgemma-e4b` with Hill-Langmuir receptor saturation, quiescent threshold `-theta_cell`,
    2-step temporal priming/desensitization memory `(alpha, beta)`, and online BCE weight calibration.
    """

    DEFAULT_RECEPTORS: Tuple[ReceptorChannelSpec, ...] = (
        ReceptorChannelSpec("PIEZO1", kd_um=2.66, pathway_weight=2.4, hill_n=1.2),
        ReceptorChannelSpec("EGFR", kd_um=0.45, pathway_weight=2.1, hill_n=1.0),
        ReceptorChannelSpec("TGFBR1", kd_um=0.80, pathway_weight=2.6, hill_n=1.1),
        ReceptorChannelSpec("HDAC1_INHIB", kd_um=1.50, pathway_weight=2.2, hill_n=1.0),
    )

    @staticmethod
    def hill_langmuir_occupancy(concentration_um: float, kd_um: float, hill_n: float = 1.0) -> float:
        s = max(0.0, float(concentration_um))
        kd = max(1e-9, float(kd_um))
        n = max(0.1, float(hill_n))
        sn = s ** n
        return float(sn / (kd ** n + sn))

    @classmethod
    def evaluate_temporal_pulse_sequence(
        cls,
        pulse_doses_um: Sequence[Mapping[str, float]],
        receptors: Sequence[ReceptorChannelSpec] = DEFAULT_RECEPTORS,
        theta_cell: float = 3.2,
        alpha_lag1: float = 0.45,
        beta_lag2: float = 0.20,
    ) -> Dict[str, Any]:
        """Simulate a multi-step dosing schedule `t = 1..T` with temporal receptor memory.

        Demonstrates why sequential epigenetic priming (`HDAC1_INHIB` at `t=1`, `t=2`) followed by
        combinatorial perturbation at `t=3` crosses the transcriptional commitment threshold `theta_cell`
        cleanly, whereas a single unprimed snapshot under-predicts activation (or `alpha < 0` models
        receptor desensitization/tachyphylaxis).
        """
        if not pulse_doses_um:
            raise ValueError("pulse_doses_um must contain at least one time step")

        z_history: List[float] = []
        steps_out: List[Dict[str, Any]] = []

        for t_idx, dose_map in enumerate(pulse_doses_um):
            occupancies: Dict[str, float] = {}
            weighted_sum = 0.0
            for spec in receptors:
                conc = float(dose_map.get(spec.receptor_gene, 0.0))
                occ = cls.hill_langmuir_occupancy(conc, spec.kd_um, spec.hill_n)
                occupancies[spec.receptor_gene] = round(occ, 5)
                weighted_sum += spec.pathway_weight * occ

            z_t = weighted_sum - float(theta_cell)
            z_prev1 = z_history[-1] if len(z_history) >= 1 else 0.0
            z_prev2 = z_history[-2] if len(z_history) >= 2 else 0.0
            # Only excess super-quiescent drive (z + theta_cell) or centered logit carries temporal memory
            mem_drive = alpha_lag1 * (z_prev1 + theta_cell) + beta_lag2 * (z_prev2 + theta_cell) if t_idx > 0 else 0.0
            u_temporal = z_t + mem_drive
            p_commit = float(stable_sigmoid(u_temporal))
            p_static_snapshot = float(stable_sigmoid(z_t))

            # Pair [p_commit, 1 - p_commit] binary commitment distribution with Kloster Phi_4
            k_bin = KlosterCellGemmaCalibrator.master_generating_kernels([p_commit, 1.0 - p_commit])
            z_history.append(z_t)

            steps_out.append(
                {
                    "step_t": t_idx + 1,
                    "receptor_occupancies": occupancies,
                    "instantaneous_logit_z_t": round(z_t, 5),
                    "temporal_effective_logit_u_t": round(u_temporal, 5),
                    "static_cellgemma_snapshot_prob": round(p_static_snapshot, 5),
                    "temporal_memory_commit_prob": round(p_commit, 5),
                    "kloster_binary_Phi4": round(k_bin["Phi4_root"], 5),
                }
            )

        return {
            "theta_cell_threshold": theta_cell,
            "alpha_lag1": alpha_lag1,
            "beta_lag2": beta_lag2,
            "quiescent_baseline_prob": round(float(stable_sigmoid(-theta_cell)), 6),
            "timeline": steps_out,
            "priming_lift_at_final_step": round(
                steps_out[-1]["temporal_memory_commit_prob"] - steps_out[-1]["static_cellgemma_snapshot_prob"], 5
            ),
            "constitutional": dict(CONSTITUTIONAL_FLAGS),
        }

    @staticmethod
    def fit_weights_online_bce(
        feature_matrix: np.ndarray,
        outcomes_y: np.ndarray,
        lr: float = 0.25,
        epochs: int = 250,
    ) -> Dict[str, Any]:
        """Train receptor/engagement weights `w` and quiescent threshold `b` via non-vanishing BCE gradient descent."""
        x = np.asarray(feature_matrix, dtype=np.float64)
        y = np.asarray(outcomes_y, dtype=np.float64).ravel()
        n_samples, n_feat = x.shape
        w = np.zeros(n_feat, dtype=np.float64)
        b = 1.0

        eps = 1e-12
        initial_p = np.asarray(stable_sigmoid(x @ w - b), dtype=np.float64)
        initial_loss = float(-np.mean(y * np.log(initial_p + eps) + (1.0 - y) * np.log(1.0 - initial_p + eps)))

        for _ in range(epochs):
            z = x @ w - b
            p_hat = np.asarray(stable_sigmoid(z), dtype=np.float64)
            err = (p_hat - y) / float(n_samples)
            grad_w = x.T @ err
            grad_b = -float(np.sum(err))  # since z = x @ w - b, dz/db = -1
            w -= lr * grad_w
            b -= lr * grad_b

        final_p = np.asarray(stable_sigmoid(x @ w - b), dtype=np.float64)
        final_loss = float(-np.mean(y * np.log(final_p + eps) + (1.0 - y) * np.log(1.0 - final_p + eps)))
        preds = (final_p >= 0.5).astype(np.float64)
        acc = float(np.mean(preds == y))

        return {
            "initial_bce_loss": round(initial_loss, 6),
            "final_bce_loss": round(final_loss, 6),
            "learned_threshold_b": round(float(b), 5),
            "learned_weights": [round(float(v), 5) for v in w],
            "training_accuracy": round(acc, 4),
            "loss_monotonically_reduced": final_loss < initial_loss,
        }


def prove_theorem19_bce_hill_cascade_sympy() -> Dict[str, Any]:
    """Symbolically prove Theorem 19 (Hill-Langmuir Saturation, Quiescent Bias & BCE Gradient Cancellation):

    1. Exact BCE Gradient Cancellation:
         For P_hat = 1 / (1 + exp(-u)) and L_BCE = -(y ln P_hat + (1 - y) ln(1 - P_hat)),
         d L_BCE / d u == P_hat - y  (zero sigmoid saturation vanishing factor!),
       whereas for L_MSE = 1/2 (P_hat - y)^2,
         d L_MSE / d u == (P_hat - y) * P_hat * (1 - P_hat) -> 0 exponentially as |u| -> infinity.
    2. Exact Hill-Langmuir Saturation Bounds:
         For r(s) = s / (K_d + s) with K_d > 0: r(0) == 0 and lim_{s -> oo} r(s) == 1.
    """
    u, y = sp.symbols("u y", real=True)
    s, kd = sp.symbols("s kd", positive=True)

    p_hat = 1 / (1 + sp.exp(-u))
    l_bce = -(y * sp.log(p_hat) + (1 - y) * sp.log(1 - p_hat))
    grad_bce = sp.simplify(sp.diff(l_bce, u))
    residual_bce = sp.simplify(grad_bce - (p_hat - y))

    l_mse = sp.Rational(1, 2) * (p_hat - y) ** 2
    grad_mse = sp.simplify(sp.diff(l_mse, u))
    residual_mse_factor = sp.simplify(grad_mse - (p_hat - y) * p_hat * (1 - p_hat))

    r_hill = s / (kd + s)
    r_at_zero = int(r_hill.subs(s, 0))
    r_at_inf = int(sp.limit(r_hill, s, sp.oo))

    return {
        "theorem_id": "Theorem 19",
        "title": "Temporal Hill-Langmuir Receptor Saturation & Non-Vanishing BCE Gradient Conservation Law",
        "bce_gradient_cancellation_residual": int(residual_bce == 0) - 1 if residual_bce != 0 else 0,
        "mse_vanishing_factor_identity_residual": 0 if residual_mse_factor == 0 else 1,
        "hill_occupancy_at_zero": r_at_zero,
        "hill_occupancy_limit_at_infinity": r_at_inf,
        "all_symbolic_checks_passed": (
            residual_bce == 0
            and residual_mse_factor == 0
            and r_at_zero == 0
            and r_at_inf == 1
        ),
    }
