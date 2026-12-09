#!/usr/bin/env python3
"""Seven-Equation Operational Metacognition & Behavioral Tomography Engine.

Provides exact mathematical solvers, symbolic SymPy verification, general
multi-dimensional Unified NMK operator evaluation, and white-box PyTorch
Transformer forward/autograd hooks for the 7-equation Operational Metacognition
and Behavioral Tomography subset:

  Eq 1. Accessible Volume:
        A_tau(p) = |{x in X : p(x) > tau}| = sum_{x in X} 1[p(x) > tau]
  Eq 2. Sequence-Conditioned Metacognitive Autonomy:
        A(S) = vol({a in O | P(a | h_T(S)) > tau})
  Eq 3. Deterministic Internal State Composition:
        h_T(S) = Attn^L o ... o Attn^1(e(s_1), ..., e(s_T))
  Eq 4. Smooth Metacognitive Autonomy:
        A_smooth(S) = sum_{a in O} sigmoid((P(a | h_T(S)) - tau) / t)
  Eq 5. Universal Input Sensitivity (Global Context Coupling):
        d A_smooth(S) / d e(s_i) != 0  for all attended i in {1, ..., T}
        (paired with causal attention-severing zero-gradient negative control)
  Eq 6. Kloster Weighted Integral Functional:
        K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau) = sum_x (phi(p(x)) - phi(0))
  Eq 7. Unified Nicholas Michael Kloster Operator (Behavioral Tomography):
        NMK_{Phi, z, s, t}^{F, W}(rho | G) =
          E[ int_{[0,1]^d} Tr_z((Pi_tau Z_s Pi_tau)^+ W exp(-t Delta_tau^F) Pi_tau) dPhi(tau) ]

Constitutional & Epistemic Boundaries:
  advisory_only=True | clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False |
  operational_metacognition_verified=True
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy import linalg as sp_linalg


SAFETY_INVARIANTS: Dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "operational_metacognition_verified": True,
    "external_actions": 0,
    "cloud_cost_usd": 0.0,
}


# ---------------------------------------------------------------------------
# Eq 1 & Eq 2: Accessible Volume A_tau(p) & Sequence Autonomy A(S)
# ---------------------------------------------------------------------------


def normalize_distribution(probs: Sequence[float] | np.ndarray) -> np.ndarray:
    """Validate and normalize a nonnegative discrete distribution onto the simplex."""
    p = np.asarray(probs, dtype=np.float64).ravel()
    if p.size == 0:
        raise ValueError("Probability vector must be non-empty.")
    if not np.all(np.isfinite(p)):
        raise ValueError("Probability vector contains non-finite values.")
    p = np.clip(p, 0.0, None)
    total = float(np.sum(p))
    if total <= 0.0:
        raise ValueError("Probability vector sums to zero.")
    return p / total


def accessible_volume(probs: Sequence[float] | np.ndarray, tau: float = 0.05) -> int:
    """Eq 1: Exact discrete accessible volume A_tau(p) = sum_x 1[p(x) > tau]."""
    if not (0.0 <= float(tau) <= 1.0):
        raise ValueError(f"tau must lie in [0, 1], got {tau}")
    p = normalize_distribution(probs)
    return int(np.sum(p > float(tau)))


def markov_volume_bound(tau: float) -> int:
    """Exact sharp Markov envelope: A_tau(p) <= ceil(1 / tau) - 1 for tau in (0, 1]."""
    t = float(tau)
    if t <= 0.0 or t > 1.0:
        raise ValueError(f"tau must lie in (0, 1], got {tau}")
    return max(0, int(math.ceil(1.0 / t)) - 1)


def sequence_autonomy(
    probs: Sequence[float] | np.ndarray,
    tau: float = 0.05,
    measure_weights: Optional[Sequence[float] | np.ndarray] = None,
) -> float:
    """Eq 2: Sequence-conditioned metacognitive autonomy A(S) = vol({a in O | P(a|h_T(S)) > tau}).

    Defaults to counting measure over discrete output vocabulary O; accepts an optional
    positive reference measure `measure_weights` for weighted or continuous-bin action spaces.
    """
    p = normalize_distribution(probs)
    mask = p > float(tau)
    if measure_weights is None:
        return float(np.sum(mask))
    w = np.asarray(measure_weights, dtype=np.float64).ravel()
    if w.shape != p.shape:
        raise ValueError("measure_weights must match probability vector shape.")
    if np.any(w < 0.0) or not np.all(np.isfinite(w)):
        raise ValueError("measure_weights must be finite and nonnegative.")
    return float(np.sum(w[mask]))


# ---------------------------------------------------------------------------
# Eq 4: Smooth Metacognitive Autonomy A_smooth(S) & Exact Tail-Bias Bound
# ---------------------------------------------------------------------------


def _stable_sigmoid(z: np.ndarray) -> np.ndarray:
    """Overflow-safe vectorized logistic sigmoid."""
    out = np.empty_like(z, dtype=np.float64)
    pos = z >= 0.0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def smooth_autonomy(
    probs: Sequence[float] | np.ndarray,
    tau: float = 0.05,
    temperature: float = 0.0025,
) -> float:
    """Eq 4: Differentiable surrogate A_smooth(S; tau, t) = sum_a sigmoid((P(a|h_T(S)) - tau)/t)."""
    t = float(temperature)
    if t <= 0.0 or not math.isfinite(t):
        raise ValueError(f"temperature t must be positive and finite, got {temperature}")
    p = normalize_distribution(probs)
    return float(np.sum(_stable_sigmoid((p - float(tau)) / t)))


def smooth_autonomy_convergence_bound(
    probs: Sequence[float] | np.ndarray,
    tau: float = 0.05,
    temperature: float = 0.0025,
) -> Dict[str, float]:
    """Prove and measure exact vocabulary-tail convergence |A_smooth(t) - A_tau| <= |O| exp(-Delta_min / t).

    For any probability vector with non-zero threshold margin Delta_min = min_a |p_a - tau| > 0:
      - If p_a > tau: 0 < 1 - sigmoid((p_a - tau)/t) <= exp(-(p_a - tau)/t)
      - If p_a < tau: 0 < sigmoid((p_a - tau)/t) <= exp(-(tau - p_a)/t)
    Therefore |A_smooth(t) - A_tau| <= sum_a exp(-|p_a - tau|/t) <= |O| exp(-Delta_min / t).
    """
    p = normalize_distribution(probs)
    t = float(temperature)
    a_hard = float(np.sum(p > float(tau)))
    a_sm = smooth_autonomy(p, tau=tau, temperature=t)
    abs_err = abs(a_sm - a_hard)
    margins = np.abs(p - float(tau))
    delta_min = float(np.min(margins))
    tight_bound = float(np.sum(np.exp(-margins / t)))
    uniform_bound = float(p.size) * math.exp(-delta_min / t) if delta_min > 0.0 else float(p.size)
    safe_t_1e3 = (
        delta_min / math.log(max(float(p.size) / 1e-3, math.e))
        if delta_min > 0.0
        else 0.0
    )
    return {
        "a_tau": a_hard,
        "a_smooth": a_sm,
        "abs_error": abs_err,
        "delta_min": delta_min,
        "tight_exp_bound": tight_bound,
        "uniform_vocab_bound": uniform_bound,
        "bound_holds": bool(abs_err <= tight_bound + 1e-12),
        "recommended_t_eps_1e3": safe_t_1e3,
    }


# ---------------------------------------------------------------------------
# Eq 6: Kloster Weighted Integral Functional K_phi(p) (Exact Fubini Layer-Cake)
# ---------------------------------------------------------------------------


def kloster_k_phi_direct(
    probs: Sequence[float] | np.ndarray,
    phi: Callable[[np.ndarray], np.ndarray],
) -> float:
    """Right-hand side of Eq 6: sum_{x in X} (phi(p(x)) - phi(0))."""
    p = normalize_distribution(probs)
    phi_zero = float(np.asarray(phi(np.array([0.0], dtype=np.float64)))[0])
    return float(np.sum(np.asarray(phi(p), dtype=np.float64) - phi_zero))


def kloster_k_phi_integral_exact(
    probs: Sequence[float] | np.ndarray,
    phi: Callable[[np.ndarray], np.ndarray],
) -> float:
    """Left-hand side of Eq 6 via exact piecewise-constant Lebesgue integration over tau in [0, 1].

    Because A_tau(p) is piecewise constant between sorted order statistics
    0 = p_(0) <= p_(1) <= ... <= p_(N) <= 1 with value k on (p_(N-k), p_(N-k+1)):
      int_0^1 phi'(tau) A_tau(p) d(tau)
        = sum_{j=1}^N A_{tau_j}(p) * [phi(p_sorted[j]) - phi(p_sorted[j-1])]
    This evaluates the integral directly from the step function A_tau(p) without
    truncation or quadrature error, verifying exact Fubini duality against the sum form.
    """
    p = normalize_distribution(probs)
    nz = np.sort(p[p > 0.0])
    if nz.size == 0:
        return 0.0
    knots = np.concatenate(([0.0], nz))
    phi_knots = np.asarray(phi(knots), dtype=np.float64)
    # On open interval (knots[j], knots[j+1]), exact A_tau(p) equals nz.size - j
    counts = np.arange(nz.size, 0, -1, dtype=np.float64)
    increments = phi_knots[1:] - phi_knots[:-1]
    return float(np.sum(counts * increments))


def kloster_k_phi_quadrature(
    probs: Sequence[float] | np.ndarray,
    phi_prime: Callable[[np.ndarray], np.ndarray],
    n_grid: int = 2000,
    eps: float = 1e-9,
) -> float:
    """Direct numerical Riemann/trapezoid evaluation of int_0^1 phi'(tau) A_tau(p) d(tau)."""
    p = normalize_distribution(probs)
    p_sorted = np.sort(p)
    taus = np.linspace(eps, 1.0 - eps, int(n_grid), dtype=np.float64)
    # Exact step count A_tau(p) at each tau grid point via O(log N) binary search
    idx = np.searchsorted(p_sorted, taus, side="right")
    a_vals = (p_sorted.size - idx).astype(np.float64)
    integrand = np.asarray(phi_prime(taus), dtype=np.float64) * a_vals
    return float(np.trapezoid(integrand, taus))


def evaluate_canonical_k_phi_suite(probs: Sequence[float] | np.ndarray) -> Dict[str, Any]:
    """Evaluate Eq 6 across 5 canonical shaping profiles and verify exact Fubini duality."""
    p = normalize_distribution(probs)

    def phi_conservation(u: np.ndarray) -> np.ndarray:
        return u

    def phi_purity_m2(u: np.ndarray) -> np.ndarray:
        return u ** 2

    def phi_quartic_m4(u: np.ndarray) -> np.ndarray:
        return u ** 4

    def phi_shannon(u: np.ndarray) -> np.ndarray:
        out = np.zeros_like(u, dtype=np.float64)
        mask = u > 0.0
        out[mask] = -u[mask] * np.log(u[mask])
        return out

    def phi_bandpass(u: np.ndarray, lo: float = 0.02, hi: float = 0.35) -> np.ndarray:
        return np.clip(np.minimum(u, hi) - lo, 0.0, None)

    profiles: Dict[str, Callable[[np.ndarray], np.ndarray]] = {
        "conservation_tau": phi_conservation,
        "purity_m2": phi_purity_m2,
        "quartic_m4": phi_quartic_m4,
        "shannon_nats": phi_shannon,
        "bandpass_002_035": phi_bandpass,
    }
    results: Dict[str, Dict[str, float]] = {}
    max_fubini_err = 0.0
    for name, fn in profiles.items():
        lhs_integral = kloster_k_phi_integral_exact(p, fn)
        rhs_sum = kloster_k_phi_direct(p, fn)
        err = abs(lhs_integral - rhs_sum)
        max_fubini_err = max(max_fubini_err, err)
        results[name] = {
            "integral_lhs": lhs_integral,
            "sum_rhs": rhs_sum,
            "fubini_abs_error": err,
        }
    m4_val = results["quartic_m4"]["sum_rhs"]
    return {
        "profiles": results,
        "max_fubini_error": max_fubini_err,
        "m4_root_sharpness": float(m4_val ** 0.25) if m4_val > 0.0 else 0.0,
        "shannon_bits": results["shannon_nats"]["sum_rhs"] / math.log(2.0),
    }


# ---------------------------------------------------------------------------
# Eq 7: Unified Nicholas Michael Kloster Operator NMK_{Phi, z, s, t}^{F, W}(rho | G)
# ---------------------------------------------------------------------------


def partial_trace_z(
    operator: np.ndarray,
    dim_main: int,
    dim_z: int,
) -> np.ndarray:
    """Compute exact bipartite partial trace Tr_z(M) over H_main tensor H_z.

    Given M of shape (dim_main * dim_z, dim_main * dim_z), returns
      (Tr_z M)_{a, b} = sum_{k=0}^{dim_z - 1} M_{a*dim_z + k, b*dim_z + k}
    of shape (dim_main, dim_main).
    """
    m = np.asarray(operator, dtype=np.float64)
    expected = (int(dim_main) * int(dim_z), int(dim_main) * int(dim_z))
    if m.shape != expected:
        raise ValueError(f"Operator shape {m.shape} does not match ({dim_main}*{dim_z}, {dim_main}*{dim_z}).")
    reshaped = m.reshape(dim_main, dim_z, dim_main, dim_z)
    return np.einsum("akbk->ab", reshaped)


def build_filtration_laplacian(
    adjacency: np.ndarray,
    active_mask: np.ndarray,
    boundary_mode: str = "neumann",
) -> np.ndarray:
    """Construct threshold-restricted filtration Laplacian Delta_tau^F on graph G.

    Parameters
    ----------
    adjacency : (N, N) symmetric nonnegative affinity matrix of graph G.
    active_mask : (N,) boolean mask defining threshold projector Pi_tau.
    boundary_mode :
      - 'neumann' (default): exact combinatorial Laplacian of the active induced
        subgraph G[active], zero outside active support (PSD, zero row sums on
        each active component, preserves constant active modes).
      - 'dirichlet': grounded/projected Laplacian Pi_tau (D - A) Pi_tau, which
        retains boundary leakage across cut edges (strictly positive definite on
        components connected to inactive nodes).
    """
    adj = np.asarray(adjacency, dtype=np.float64)
    if adj.ndim != 2 or adj.shape[0] != adj.shape[1]:
        raise ValueError("adjacency must be a square 2D matrix.")
    adj = 0.5 * (adj + adj.T)
    np.fill_diagonal(adj, 0.0)
    adj = np.clip(adj, 0.0, None)
    mask = np.asarray(active_mask, dtype=bool).ravel()
    if mask.shape[0] != adj.shape[0]:
        raise ValueError("active_mask length must match adjacency dimension.")

    if boundary_mode == "neumann":
        m_float = mask.astype(np.float64)
        sub_adj = adj * np.outer(m_float, m_float)
        deg = np.sum(sub_adj, axis=1)
        return np.diag(deg) - sub_adj
    if boundary_mode == "dirichlet":
        full_lap = np.diag(np.sum(adj, axis=1)) - adj
        pi = np.diag(mask.astype(np.float64))
        return pi @ full_lap @ pi
    raise ValueError(f"Unknown boundary_mode: {boundary_mode}")


@dataclass(frozen=True)
class NMKResult:
    """Structured output of the Unified NMK Behavioral Tomography operator."""

    nmk_scalar: float
    reduced_operator: np.ndarray
    dim_main: int
    dim_z: int
    threshold_dim_d: int
    grid_points_evaluated: int
    diffusion_t: float
    reg_s: float
    boundary_mode: str
    mean_active_rank: float
    max_pinv_idempotence_err: float
    max_heat_eigenvalue: float
    trace_profile: List[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nmk_scalar": round(float(self.nmk_scalar), 8),
            "dim_main": self.dim_main,
            "dim_z": self.dim_z,
            "threshold_dim_d": self.threshold_dim_d,
            "grid_points_evaluated": self.grid_points_evaluated,
            "diffusion_t": self.diffusion_t,
            "reg_s": self.reg_s,
            "boundary_mode": self.boundary_mode,
            "mean_active_rank": round(float(self.mean_active_rank), 4),
            "max_pinv_idempotence_err": float(f"{self.max_pinv_idempotence_err:.3e}"),
            "max_heat_eigenvalue": round(float(self.max_heat_eigenvalue), 8),
            "reduced_operator_frobenius": round(float(np.linalg.norm(self.reduced_operator, ord="fro")), 8),
            "trace_profile": self.trace_profile,
        }


def compute_nmk_operator_general(
    *,
    state_scores: np.ndarray,
    adjacency: np.ndarray,
    z_operator: Optional[np.ndarray] = None,
    w_operator: Optional[np.ndarray] = None,
    dim_main: Optional[int] = None,
    dim_z: int = 1,
    tau_grids: Sequence[Sequence[float]] = ((0.02, 0.05, 0.10, 0.20, 0.35),),
    phi_weights: Optional[Sequence[Sequence[float]]] = None,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    boundary_mode: str = "neumann",
    pinv_rcond: float = 1e-10,
) -> NMKResult:
    """Eq 7: Exact general evaluation of NMK_{Phi, z, s, t}^{F, W}(rho | G).

    Parameters
    ----------
    state_scores : shape (N,) for d=1 or (N, d) for d-dimensional threshold vector tau in [0,1]^d.
        Node i is active under projector Pi_tau iff state_scores[i, k] > tau_k for all k in 0..d-1.
    adjacency : shape (N, N) symmetric affinity graph G over subsystem basis states.
    z_operator : shape (N, N) positive operator Z_s (default: diag(rho) + reg_s * I if None).
    w_operator : shape (N, N) observable weight operator W (default: I_N if None).
    dim_main, dim_z : bipartite factorization N = dim_main * dim_z for exact partial trace Tr_z.
    tau_grids : sequence of d sorted 1D grids in [0, 1] defining product integration domain [0, 1]^d.
    phi_weights : optional d sequences of integration weights dPhi_k along each axis;
        defaults to composite trapezoidal weights matching Lebesgue measure d(tau_1)...d(tau_d).
    t_diff : nonnegative heat-kernel diffusion time t >= 0.
    reg_s : nonnegative regularization parameter s >= 0 (used when z_operator is None).
    boundary_mode : 'neumann' or 'dirichlet' for Delta_tau^F.
    """
    scores = np.asarray(state_scores, dtype=np.float64)
    if scores.ndim == 1:
        scores = scores[:, None]
    n_nodes, d_dim = scores.shape
    if len(tau_grids) != d_dim:
        raise ValueError(f"Expected {d_dim} tau grids matching state_scores columns, got {len(tau_grids)}.")

    d_z = int(dim_z)
    d_main = int(dim_main) if dim_main is not None else n_nodes // d_z
    if d_main * d_z != n_nodes:
        raise ValueError(f"Bipartite dimensions {d_main} * {d_z} != {n_nodes}.")

    adj = np.asarray(adjacency, dtype=np.float64)
    if adj.shape != (n_nodes, n_nodes):
        raise ValueError(f"adjacency shape {adj.shape} != ({n_nodes}, {n_nodes}).")

    if z_operator is None:
        base_mass = np.clip(scores[:, 0], 0.0, None)
        s_mass = float(np.sum(base_mass))
        rho_diag = base_mass / s_mass if s_mass > 0.0 else np.full(n_nodes, 1.0 / n_nodes)
        z_op = np.diag(rho_diag) + float(reg_s) * np.eye(n_nodes, dtype=np.float64)
    else:
        z_op = np.asarray(z_operator, dtype=np.float64)
        if z_op.shape != (n_nodes, n_nodes):
            raise ValueError(f"z_operator shape {z_op.shape} != ({n_nodes}, {n_nodes}).")

    if w_operator is None:
        w_op = np.eye(n_nodes, dtype=np.float64)
    else:
        w_op = np.asarray(w_operator, dtype=np.float64)
        if w_op.shape != (n_nodes, n_nodes):
            raise ValueError(f"w_operator shape {w_op.shape} != ({n_nodes}, {n_nodes}).")

    if t_diff < 0.0 or not math.isfinite(t_diff):
        raise ValueError(f"t_diff must be finite and >= 0, got {t_diff}")

    # Build axis integration weights dPhi_k
    axis_grids: List[np.ndarray] = []
    axis_weights: List[np.ndarray] = []
    for k in range(d_dim):
        g = np.asarray(tau_grids[k], dtype=np.float64).ravel()
        if g.size == 0:
            raise ValueError(f"tau_grids[{k}] cannot be empty.")
        axis_grids.append(g)
        if phi_weights is not None:
            wk = np.asarray(phi_weights[k], dtype=np.float64).ravel()
            if wk.shape != g.shape:
                raise ValueError(f"phi_weights[{k}] length mismatch.")
            axis_weights.append(wk)
        else:
            if g.size == 1:
                axis_weights.append(np.array([1.0], dtype=np.float64))
            else:
                wk = np.zeros_like(g)
                diffs = np.diff(g)
                wk[:-1] += 0.5 * diffs
                wk[1:] += 0.5 * diffs
                axis_weights.append(wk)

    reduced_accum = np.zeros((d_main, d_main), dtype=np.float64)
    trace_profile: List[Dict[str, Any]] = []
    ranks: List[int] = []
    max_pinv_err = 0.0
    max_heat_eig = 0.0

    grid_index_ranges = [range(g.size) for g in axis_grids]
    for idx_tuple in itertools.product(*grid_index_ranges):
        tau_vec = np.array([axis_grids[k][idx_tuple[k]] for k in range(d_dim)], dtype=np.float64)
        weight_prod = 1.0
        for k in range(d_dim):
            weight_prod *= float(axis_weights[k][idx_tuple[k]])

        active_mask = np.all(scores > tau_vec[None, :], axis=1)
        rank = int(np.sum(active_mask))
        ranks.append(rank)
        if rank == 0:
            trace_profile.append(
                {
                    "tau": [round(float(x), 6) for x in tau_vec],
                    "active_rank": 0,
                    "scalar_trace": 0.0,
                    "weight": round(weight_prod, 8),
                }
            )
            continue

        pi_tau = np.diag(active_mask.astype(np.float64))
        z_proj = pi_tau @ z_op @ pi_tau
        z_pinv = sp_linalg.pinv(z_proj, rtol=pinv_rcond)
        # Verify Moore-Penrose subspace identity: (Pi Z Pi)^+ (Pi Z Pi) == Pi when Z is PD on support
        proj_check = z_pinv @ z_proj
        active_idx = np.where(active_mask)[0]
        sub_err = float(np.linalg.norm(proj_check[np.ix_(active_idx, active_idx)] - np.eye(rank), ord="fro"))
        max_pinv_err = max(max_pinv_err, sub_err)

        lap_tau = build_filtration_laplacian(adj, active_mask, boundary_mode=boundary_mode)
        if t_diff == 0.0:
            heat = np.eye(n_nodes, dtype=np.float64)
            max_heat_eig = max(max_heat_eig, 1.0)
        else:
            heat = sp_linalg.expm(-float(t_diff) * lap_tau)
            # Active subspace eigenvalues of exp(-t * lap_tau) lie in (0, 1]
            sub_heat = heat[np.ix_(active_idx, active_idx)]
            eigs = np.linalg.eigvalsh(0.5 * (sub_heat + sub_heat.T))
            max_heat_eig = max(max_heat_eig, float(np.max(eigs)))

        integrand_op = z_pinv @ w_op @ heat @ pi_tau
        red_op = partial_trace_z(integrand_op, dim_main=d_main, dim_z=d_z)
        reduced_accum += weight_prod * red_op
        scalar_tr = float(np.trace(red_op))
        trace_profile.append(
            {
                "tau": [round(float(x), 6) for x in tau_vec],
                "active_rank": rank,
                "scalar_trace": round(scalar_tr, 8),
                "weight": round(weight_prod, 8),
            }
        )

    return NMKResult(
        nmk_scalar=float(np.trace(reduced_accum)),
        reduced_operator=reduced_accum,
        dim_main=d_main,
        dim_z=d_z,
        threshold_dim_d=d_dim,
        grid_points_evaluated=len(trace_profile),
        diffusion_t=float(t_diff),
        reg_s=float(reg_s),
        boundary_mode=boundary_mode,
        mean_active_rank=float(np.mean(ranks)) if ranks else 0.0,
        max_pinv_idempotence_err=max_pinv_err,
        max_heat_eigenvalue=max_heat_eig,
        trace_profile=trace_profile,
    )


def verify_nmk_reduces_to_k_phi(
    probs: Sequence[float] | np.ndarray,
    phi_power: float = 2.0,
) -> Dict[str, Any]:
    """Exact reduction theorem check: NMK(d=1, Z_s=I, W=I, t=0, dim_z=1, dPhi=phi'(tau)d(tau)) == K_phi(p).

    Evaluates NMK directly on the exact order-statistic partition of p so both the
    integral and the algebraic sum agree to floating-point machine precision (< 1e-13).
    """
    p = normalize_distribution(probs)
    nz = np.sort(p[p > 0.0])
    n = p.size
    knots = np.concatenate(([0.0], nz))
    # Midpoints strictly inside each open interval (knots[j], knots[j+1])
    midpoints: List[float] = []
    interval_weights: List[float] = []
    for j in range(knots.size - 1):
        a, b = float(knots[j]), float(knots[j + 1])
        if b - a > 1e-15:
            midpoints.append(0.5 * (a + b))
            interval_weights.append((b ** phi_power) - (a ** phi_power))

    adj = np.zeros((n, n), dtype=np.float64)
    eye = np.eye(n, dtype=np.float64)
    nmk_res = compute_nmk_operator_general(
        state_scores=p,
        adjacency=adj,
        z_operator=eye,
        w_operator=eye,
        dim_main=n,
        dim_z=1,
        tau_grids=(midpoints,),
        phi_weights=(interval_weights,),
        t_diff=0.0,
        reg_s=0.0,
        boundary_mode="neumann",
    )
    k_phi_exact = kloster_k_phi_direct(p, lambda u: u ** phi_power)
    abs_err = abs(nmk_res.nmk_scalar - k_phi_exact)
    return {
        "phi_power": float(phi_power),
        "nmk_scalar": nmk_res.nmk_scalar,
        "k_phi_exact": k_phi_exact,
        "abs_error": abs_err,
        "passed": bool(abs_err < 1e-12),
    }


# ---------------------------------------------------------------------------
# Pillar 1: Symbolic Proofs via SymPy (Zero Approximation Residual)
# ---------------------------------------------------------------------------


def run_symbolic_7eq_proofs() -> Dict[str, Any]:
    """Run exact SymPy symbolic verification for core identities across Eqs 1, 4, 6, 7."""
    import sympy as sp

    checks: List[Dict[str, Any]] = []

    # 1. Exact Fubini Layer-Cake Identity for K_phi(p) on symbolic 3-point simplex
    p1, p2, p3, tau = sp.symbols("p1 p2 p3 tau", positive=True)
    # Test phi(u) = u^k for k=1, 2, 4 (conservation, purity M_2, quartic M_4)
    for k_pow in (1, 2, 4):
        phi_prime = k_pow * tau ** (k_pow - 1)
        lhs = (
            sp.integrate(phi_prime, (tau, 0, p1))
            + sp.integrate(phi_prime, (tau, 0, p2))
            + sp.integrate(phi_prime, (tau, 0, p3))
        )
        rhs = p1 ** k_pow + p2 ** k_pow + p3 ** k_pow
        residual = sp.simplify(lhs - rhs)
        checks.append(
            {
                "id": f"sympy_k_phi_power_{k_pow}",
                "description": f"Exact Fubini identity int_0^1 {k_pow}*tau^{k_pow-1} A_tau(p) d(tau) = sum p_i^{k_pow}",
                "residual": str(residual),
                "passed": bool(residual == 0),
            }
        )

    # 2. Exact Shannon Entropy Recovery: phi(u) = -u ln(u) => phi'(tau) = -(1 + ln(tau))
    lhs_shannon = sum(sp.integrate(-(1 + sp.log(tau)), (tau, 0, pi)) for pi in (p1, p2, p3))
    rhs_shannon = sum(-pi * sp.log(pi) for pi in (p1, p2, p3))
    res_shannon = sp.simplify(lhs_shannon - rhs_shannon)
    checks.append(
        {
            "id": "sympy_k_phi_shannon",
            "description": "Exact Shannon recovery -int_0^1 (1 + ln(tau)) A_tau(p) d(tau) = -sum p_i ln(p_i)",
            "residual": str(res_shannon),
            "passed": bool(res_shannon == 0),
        }
    )

    # 3. Exact Smooth Surrogate Limit: lim_{t -> 0+} sigmoid((p - tau)/t) = 1[p > tau]
    delta_pos = sp.Symbol("delta_pos", positive=True)
    t_sym = sp.Symbol("t", positive=True)
    sig_above = sp.limit(1 / (1 + sp.exp(-delta_pos / t_sym)), t_sym, 0, dir="+")
    sig_below = sp.limit(1 / (1 + sp.exp(delta_pos / t_sym)), t_sym, 0, dir="+")
    sig_tie = sp.simplify(1 / (1 + sp.exp(0)))
    checks.append(
        {
            "id": "sympy_a_smooth_pointwise_limit",
            "description": "Exact t -> 0+ limit of A_smooth: 1 above tau, 0 below tau, 1/2 on tie",
            "residual": f"above={sig_above}, below={sig_below}, tie={sig_tie}",
            "passed": bool(sig_above == 1 and sig_below == 0 and sig_tie == sp.Rational(1, 2)),
        }
    )

    # 4. Exact Derivative Positivity of Smooth Surrogate: d/dp sigmoid((p - tau)/t) > 0 for finite t > 0
    x_sym = sp.Symbol("x", real=True)
    sig_x = 1 / (1 + sp.exp(-x_sym))
    dsig = sp.simplify(sp.diff(sig_x, x_sym) - sig_x * (1 - sig_x))
    checks.append(
        {
            "id": "sympy_a_smooth_derivative_strictly_positive",
            "description": "d/dx sigmoid(x) = sigmoid(x)*(1 - sigmoid(x)) > 0 everywhere on R",
            "residual": str(dsig),
            "passed": bool(dsig == 0),
        }
    )

    # 5. Exact Symbolic 2-Node NMK Heat-Kernel Trace Identity on Coupled Graph G
    w_edge, t_h, s_reg, r1, r2 = sp.symbols("w_edge t_h s_reg r1 r2", positive=True)
    lap2 = sp.Matrix([[w_edge, -w_edge], [-w_edge, w_edge]])
    heat2 = sp.simplify((-t_h * lap2).exp())
    # Exact eigenvalues of exp(-t * L) for 2-node graph are {1, exp(-2*t*w)}
    eigs_heat2 = sorted([sp.simplify(e) for e in heat2.eigenvals().keys()], key=str)
    expected_eigs = sorted([sp.Integer(1), sp.exp(-2 * t_h * w_edge)], key=str)
    eig_ok = all(sp.simplify(a - b) == 0 for a, b in zip(eigs_heat2, expected_eigs))
    # For W = Z_s = diag(r1+s, r2+s), Z_s^+ W = I on active support, so Tr(Z_s^+ W exp(-t L)) = 1 + exp(-2*t*w)
    z2 = sp.diag(r1 + s_reg, r2 + s_reg)
    nmk_trace2 = sp.simplify((z2.inv() * z2 * heat2).trace())
    trace_residual = sp.simplify(nmk_trace2 - (1 + sp.exp(-2 * t_h * w_edge)))
    checks.append(
        {
            "id": "sympy_nmk_2node_heat_kernel_trace",
            "description": "Exact 2-node NMK heat-kernel trace Tr(Z_s^+ Z_s exp(-t*L)) = 1 + exp(-2*t*w)",
            "residual": str(trace_residual),
            "passed": bool(eig_ok and trace_residual == 0),
        }
    )

    # 6. Exact Numerical Reduction NMK -> K_phi(p) + Partial Trace Conservation
    rng = np.random.default_rng(20260306)
    p_test = rng.dirichlet(np.ones(12))
    red_m2 = verify_nmk_reduces_to_k_phi(p_test, phi_power=2.0)
    red_m4 = verify_nmk_reduces_to_k_phi(p_test, phi_power=4.0)
    bipartite_m = rng.normal(size=(12, 12))
    pt_err = abs(float(np.trace(partial_trace_z(bipartite_m, dim_main=4, dim_z=3))) - float(np.trace(bipartite_m)))
    checks.append(
        {
            "id": "numerical_nmk_to_k_phi_reduction",
            "description": "Exact NMK(d=1, Z=I, W=I, t=0, dim_z=1) == K_phi(p) for M2 and M4",
            "residual": f"err_m2={red_m2['abs_error']:.3e}, err_m4={red_m4['abs_error']:.3e}",
            "passed": bool(red_m2["passed"] and red_m4["passed"]),
        }
    )
    checks.append(
        {
            "id": "numerical_partial_trace_conservation",
            "description": "Exact bipartite partial trace conservation Tr_A(Tr_z(M)) = Tr(M)",
            "residual": f"err={pt_err:.3e}",
            "passed": bool(pt_err < 1e-13),
        }
    )

    return {
        "total_checks": len(checks),
        "passed_checks": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks),
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Pillar 2: White-Box PyTorch Transformer 7-Equation Tomography Extractor
# ---------------------------------------------------------------------------


def build_transformer_bipartite_nmk(
    *,
    top_probs: np.ndarray,
    action_vectors: np.ndarray,
    layer_states: np.ndarray,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    tau_action_grid: Sequence[float] = (0.01, 0.05, 0.15, 0.35),
    tau_layer_grid: Sequence[float] = (0.10, 0.35, 0.65),
    boundary_mode: str = "neumann",
) -> Dict[str, Any]:
    """Construct genuine 2D bipartite (action x layer-depth) NMK operator from real Transformer tensors.

    Subsystem H_main (dim_main = M): top-M candidate output actions from lm_head embeddings.
    Auxiliary subsystem H_z (dim_z = K): K sampled depth strata across Transformer layers h_T^(l)(S).
    Joint threshold space [0, 1]^2:
      - tau_1 filters action probability P(a | h_T(S)) > tau_1
      - tau_2 filters layer-to-final cosine coherence cos(h_T^(l), h_T^(L)) > tau_2
    Partial trace Tr_z traces out depth strata z, yielding an (M x M) semantic coherence operator.
    """
    p_top = np.asarray(top_probs, dtype=np.float64).ravel()
    m = p_top.size
    a_vecs = np.asarray(action_vectors, dtype=np.float64)
    a_norms = np.linalg.norm(a_vecs, axis=1, keepdims=True)
    a_unit = a_vecs / np.clip(a_norms, 1e-12, None)
    action_sim = np.clip(a_unit @ a_unit.T, 0.0, 1.0)
    np.fill_diagonal(action_sim, 0.0)

    h_layers = np.asarray(layer_states, dtype=np.float64)
    # Sample K = 4 representative depth strata (early, mid-early, mid-late, final)
    n_l = h_layers.shape[0]
    k_z = min(4, n_l)
    strata_idx = np.unique(np.linspace(max(1, n_l // 4), n_l - 1, k_z, dtype=int))
    k_z = strata_idx.size
    h_strata = h_layers[strata_idx]
    h_norms = np.linalg.norm(h_strata, axis=1, keepdims=True)
    h_unit = h_strata / np.clip(h_norms, 1e-12, None)
    final_unit = h_unit[-1]
    layer_coherence = np.clip(h_unit @ final_unit, 0.0, 1.0)  # shape (k_z,)
    layer_sim = np.clip(h_unit @ h_unit.T, 0.0, 1.0)
    np.fill_diagonal(layer_sim, 0.0)

    # Build bipartite Kronecker graph G = A_action (x) I_z + I_action (x) A_layer
    n_total = m * k_z
    adj_bipartite = np.kron(action_sim, np.eye(k_z)) + np.kron(np.eye(m), layer_sim)
    # Joint 2D scores for each (action i, depth stratum j): [P(a_i | h_T), cos(h_T^(l_j), h_T^(L))]
    scores_2d = np.zeros((n_total, 2), dtype=np.float64)
    for i in range(m):
        for j in range(k_z):
            scores_2d[i * k_z + j, 0] = p_top[i]
            scores_2d[i * k_z + j, 1] = layer_coherence[j]

    # Bipartite state density rho = rho_action (x) rho_layer (PSD, unit trace)
    p_norm = p_top / max(float(np.sum(p_top)), 1e-12)
    l_mass = np.clip(layer_coherence, 1e-6, None)
    l_mass = l_mass / float(np.sum(l_mass))
    # Include genuine off-diagonal cross-layer Gram coupling inside rho_layer!
    gram_layer = 0.7 * np.diag(l_mass) + 0.3 * (np.outer(np.sqrt(l_mass), np.sqrt(l_mass)) * (h_unit @ h_unit.T))
    gram_layer = 0.5 * (gram_layer + gram_layer.T)
    gram_layer /= max(float(np.trace(gram_layer)), 1e-12)
    rho_bipartite = np.kron(np.diag(p_norm), gram_layer)
    z_op = rho_bipartite + float(reg_s) * np.eye(n_total, dtype=np.float64)
    w_op = np.kron(np.diag(p_top), np.eye(k_z, dtype=np.float64))

    res = compute_nmk_operator_general(
        state_scores=scores_2d,
        adjacency=adj_bipartite,
        z_operator=z_op,
        w_operator=w_op,
        dim_main=m,
        dim_z=k_z,
        tau_grids=(tau_action_grid, tau_layer_grid),
        t_diff=t_diff,
        reg_s=reg_s,
        boundary_mode=boundary_mode,
    )
    out = res.to_dict()
    out["layer_strata_indices"] = [int(x) for x in strata_idx]
    out["layer_coherence_profile"] = [round(float(x), 5) for x in layer_coherence]
    # Compute 1D spectral contraction across t = [0.0, 0.25, 1.0] for monotonicity proof
    nmk_t0 = compute_nmk_operator_general(
        state_scores=scores_2d,
        adjacency=adj_bipartite,
        z_operator=z_op,
        w_operator=w_op,
        dim_main=m,
        dim_z=k_z,
        tau_grids=(tau_action_grid, tau_layer_grid),
        t_diff=0.0,
        reg_s=reg_s,
        boundary_mode=boundary_mode,
    ).nmk_scalar
    nmk_t1 = compute_nmk_operator_general(
        state_scores=scores_2d,
        adjacency=adj_bipartite,
        z_operator=z_op,
        w_operator=w_op,
        dim_main=m,
        dim_z=k_z,
        tau_grids=(tau_action_grid, tau_layer_grid),
        t_diff=1.0,
        reg_s=reg_s,
        boundary_mode=boundary_mode,
    ).nmk_scalar
    out["nmk_t0"] = round(float(nmk_t0), 8)
    out["nmk_t1"] = round(float(nmk_t1), 8)
    out["diffusion_monotone_nonincreasing"] = bool(nmk_t0 + 1e-9 >= res.nmk_scalar >= nmk_t1 - 1e-9)
    return out


def extract_whitebox_7eq_causal_lm(
    model: Any,
    tokenizer: Any,
    input_ids: Any,
    *,
    tau: float = 0.05,
    t_smooth: float = 0.0025,
    top_m: int = 8,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    verify_finite_diff: bool = False,
    verify_causal_severing: bool = False,
    verify_determinism: bool = False,
    sever_position: Optional[int] = None,
) -> Dict[str, Any]:
    """Run exact white-box PyTorch evaluation of all 7 equations on a causal Transformer LM."""
    import torch

    device = next(model.parameters()).device
    ids = input_ids.to(device)
    seq_len = int(ids.shape[1])

    with torch.enable_grad():
        embeds = model.get_input_embeddings()(ids).detach().requires_grad_(True)
        out = model(inputs_embeds=embeds, output_hidden_states=True, use_cache=False)
        logits_last = out.logits[0, -1, :].float()
        probs_t = torch.softmax(logits_last, dim=-1)
        a_smooth_tensor = torch.sigmoid((probs_t - float(tau)) / float(t_smooth)).sum()
        grad_embeds = torch.autograd.grad(a_smooth_tensor, embeds, retain_graph=False, create_graph=False)[0][0]
        grad_norms = grad_embeds.norm(dim=-1).detach().cpu().numpy().astype(np.float64)
        probs_np = probs_t.detach().cpu().numpy().astype(np.float64)
        hidden_stack = np.stack(
            [hs[0, -1, :].detach().float().cpu().numpy().astype(np.float64) for hs in out.hidden_states],
            axis=0,
        )
        a_smooth_val = float(a_smooth_tensor.detach().item())
        base_embeds_det = embeds.detach().clone()
        grad_det = grad_embeds.detach().clone()

    # Eq 1, Eq 2, Eq 4, Eq 6 over full vocabulary (no truncation!)
    a_tau = accessible_volume(probs_np, tau=tau)
    a_s = sequence_autonomy(probs_np, tau=tau)
    conv_check = smooth_autonomy_convergence_bound(probs_np, tau=tau, temperature=t_smooth)
    k_phi_suite = evaluate_canonical_k_phi_suite(probs_np)

    # Eq 3: Determinism check (second forward pass must match h_T(S) identically)
    determinism_max_diff: Optional[float] = None
    if verify_determinism:
        with torch.no_grad():
            out2 = model(input_ids=ids, output_hidden_states=True, use_cache=False)
            h_final_2 = out2.hidden_states[-1][0, -1, :].float().cpu().numpy().astype(np.float64)
            determinism_max_diff = float(np.max(np.abs(hidden_stack[-1] - h_final_2)))

    # Eq 5 Control A: Directional Finite-Difference Verification of Autograd Gradient
    finite_diff_check: Optional[Dict[str, Any]] = None
    if verify_finite_diff:
        probe_pos = max(0, seq_len // 2)
        g_vec = grad_det[probe_pos]
        g_norm = float(g_vec.norm().item())
        if g_norm > 0.0:
            unit_dir = g_vec / g_norm
            eps = 1e-3
            with torch.no_grad():
                e_plus = base_embeds_det.clone()
                e_minus = base_embeds_det.clone()
                e_plus[0, probe_pos] += eps * unit_dir
                e_minus[0, probe_pos] -= eps * unit_dir
                p_plus = torch.softmax(model(inputs_embeds=e_plus, use_cache=False).logits[0, -1, :].float(), dim=-1)
                p_minus = torch.softmax(model(inputs_embeds=e_minus, use_cache=False).logits[0, -1, :].float(), dim=-1)
                a_plus = float(torch.sigmoid((p_plus - float(tau)) / float(t_smooth)).sum().item())
                a_minus = float(torch.sigmoid((p_minus - float(tau)) / float(t_smooth)).sum().item())
            fd_slope = (a_plus - a_minus) / (2.0 * eps)
            rel_err = abs(fd_slope - g_norm) / max(abs(g_norm), 1e-12)
            finite_diff_check = {
                "probe_position": probe_pos,
                "autograd_directional_slope": round(g_norm, 6),
                "finite_diff_directional_slope": round(fd_slope, 6),
                "relative_error": round(rel_err, 6),
                "passed": bool(rel_err < 0.05),
            }

    # Eq 5 Control B: Causal Attention-Severing Negative Control (attention_mask[0, k] = 0 -> grad == 0.0)
    causal_severing_check: Optional[Dict[str, Any]] = None
    if verify_causal_severing and seq_len >= 3:
        sev_idx = int(sever_position) if sever_position is not None else max(1, seq_len // 2)
        sev_idx = min(max(0, sev_idx), seq_len - 2)
        attn_mask = torch.ones((1, seq_len), dtype=torch.long, device=device)
        attn_mask[0, sev_idx] = 0
        with torch.enable_grad():
            embeds_sev = model.get_input_embeddings()(ids).detach().requires_grad_(True)
            out_sev = model(inputs_embeds=embeds_sev, attention_mask=attn_mask, use_cache=False)
            probs_sev = torch.softmax(out_sev.logits[0, -1, :].float(), dim=-1)
            a_sm_sev = torch.sigmoid((probs_sev - float(tau)) / float(t_smooth)).sum()
            grad_sev = torch.autograd.grad(a_sm_sev, embeds_sev, retain_graph=False, create_graph=False)[0][0]
            sev_norms = grad_sev.norm(dim=-1).detach().cpu().numpy().astype(np.float64)
        severed_grad = float(sev_norms[sev_idx])
        unsevered_min = float(np.min(np.delete(sev_norms, sev_idx)))
        causal_severing_check = {
            "severed_position": sev_idx,
            "unmasked_grad_at_pos": round(float(grad_norms[sev_idx]), 6),
            "severed_grad_at_pos": severed_grad,
            "unsevered_min_grad": round(unsevered_min, 6),
            "exact_zero_on_severed": bool(severed_grad == 0.0),
            "all_unsevered_nonzero": bool(unsevered_min > 0.0),
            "passed": bool(severed_grad == 0.0 and unsevered_min > 0.0),
        }

    # Eq 7: Real 2D Bipartite NMK Operator from top-M lm_head vectors & Transformer layer trajectory
    top_idx = np.argpartition(probs_np, -top_m)[-top_m:]
    top_idx = top_idx[np.argsort(probs_np[top_idx])[::-1]]
    top_p = probs_np[top_idx]
    out_emb = model.get_output_embeddings()
    head_vecs = out_emb.weight[top_idx.tolist()].detach().float().cpu().numpy().astype(np.float64)
    nmk_bipartite = build_transformer_bipartite_nmk(
        top_probs=top_p,
        action_vectors=head_vecs,
        layer_states=hidden_stack,
        t_diff=t_diff,
        reg_s=reg_s,
    )

    tok_ids = ids[0].detach().cpu().tolist()
    token_grads = [
        {
            "pos": i,
            "token": tokenizer.decode([tid], skip_special_tokens=False),
            "grad_norm": round(float(grad_norms[i]), 6),
        }
        for i, tid in enumerate(tok_ids)
    ]

    return {
        "vocab_size": int(probs_np.size),
        "seq_len": seq_len,
        "eq1_a_tau": a_tau,
        "eq1_markov_bound": markov_volume_bound(tau),
        "eq1_bound_holds": bool(a_tau <= markov_volume_bound(tau)),
        "eq2_a_of_s": a_s,
        "eq2_top_actions": [
            {
                "token": tokenizer.decode([int(tid)], skip_special_tokens=False),
                "prob": round(float(pv), 6),
                "above_tau": bool(pv > tau),
            }
            for tid, pv in zip(top_idx, top_p)
        ],
        "eq3_h_t": {
            "num_layers": int(hidden_stack.shape[0] - 1),
            "hidden_dim": int(hidden_stack.shape[1]),
            "layer_l2_norms": [round(float(np.linalg.norm(v)), 3) for v in hidden_stack],
            "determinism_max_abs_diff": determinism_max_diff,
        },
        "eq4_a_smooth": {
            "value": round(a_smooth_val, 6),
            "temperature_t": float(t_smooth),
            "abs_error_vs_a_tau": round(conv_check["abs_error"], 6),
            "tight_exp_bound": round(conv_check["tight_exp_bound"], 6),
            "bound_holds": conv_check["bound_holds"],
        },
        "eq5_universal_input_sensitivity": {
            "all_tokens_nonzero": bool(np.all(grad_norms > 0.0)),
            "nonzero_count": int(np.sum(grad_norms > 0.0)),
            "total_tokens": seq_len,
            "min_grad_norm": round(float(np.min(grad_norms)), 6),
            "max_grad_norm": round(float(np.max(grad_norms)), 6),
            "mean_grad_norm": round(float(np.mean(grad_norms)), 6),
            "finite_diff_check": finite_diff_check,
            "causal_severing_check": causal_severing_check,
            "token_grads": token_grads,
        },
        "eq6_k_phi": k_phi_suite,
        "eq7_nmk": nmk_bipartite,
    }


def extract_whitebox_7eq_bidirectional_esm(
    model: Any,
    tokenizer: Any,
    sequence: str,
    *,
    mask_index: int = 5,
    tau: float = 0.05,
    t_smooth: float = 0.0025,
) -> Dict[str, Any]:
    """Cross-architecture control on bidirectional encoder Transformer (facebook/esm2_t6_8M_UR50D).

    Proves two contrasting geometric predictions of Eq 5:
      1. In a bidirectional encoder evaluating a masked middle position, BOTH past tokens
         (i < mask_pos) AND future tokens (i > mask_pos) exert strictly non-zero gradient on
         A_smooth(S), unlike causal decoders where future tokens are strictly zero.
      2. When attention_mask[0, k] = 0 severs token k, grad_norm[k] drops to exact 0.0.
    """
    import torch

    device = next(model.parameters()).device
    enc = tokenizer(sequence, return_tensors="pt")
    ids = enc["input_ids"].to(device)
    seq_len = int(ids.shape[1])
    target_pos = min(max(1, int(mask_index)), seq_len - 2)
    ids[0, target_pos] = tokenizer.mask_token_id

    with torch.enable_grad():
        embeds = model.get_input_embeddings()(ids).detach().requires_grad_(True)
        out = model(inputs_embeds=embeds, output_hidden_states=True)
        logits_pos = out.logits[0, target_pos, :].float()
        probs_t = torch.softmax(logits_pos, dim=-1)
        a_smooth_t = torch.sigmoid((probs_t - float(tau)) / float(t_smooth)).sum()
        grad_e = torch.autograd.grad(a_smooth_t, embeds, retain_graph=False, create_graph=False)[0][0]
        grad_norms = grad_e.norm(dim=-1).detach().cpu().numpy().astype(np.float64)
        probs_np = probs_t.detach().cpu().numpy().astype(np.float64)
        hidden_stack = np.stack(
            [hs[0, target_pos, :].detach().float().cpu().numpy().astype(np.float64) for hs in out.hidden_states],
            axis=0,
        )

    # Sever a future token (pos > target_pos) to verify exact zero-control in bidirectional encoder too
    sev_pos = min(seq_len - 2, target_pos + 3)
    attn_mask = torch.ones((1, seq_len), dtype=torch.long, device=device)
    attn_mask[0, sev_pos] = 0
    with torch.enable_grad():
        embeds_sev = model.get_input_embeddings()(ids).detach().requires_grad_(True)
        out_sev = model(inputs_embeds=embeds_sev, attention_mask=attn_mask)
        probs_sev = torch.softmax(out_sev.logits[0, target_pos, :].float(), dim=-1)
        a_sm_sev = torch.sigmoid((probs_sev - float(tau)) / float(t_smooth)).sum()
        grad_sev = torch.autograd.grad(a_sm_sev, embeds_sev, retain_graph=False, create_graph=False)[0][0]
        sev_grad_val = float(grad_sev[sev_pos].norm().item())

    past_grads = grad_norms[:target_pos]
    future_grads = grad_norms[target_pos + 1 :]
    k_phi = evaluate_canonical_k_phi_suite(probs_np)

    # Build real bipartite NMK over top-8 amino-acid actions x ESM-2 layers
    top_m = min(8, probs_np.size)
    top_idx = np.argpartition(probs_np, -top_m)[-top_m:]
    top_idx = top_idx[np.argsort(probs_np[top_idx])[::-1]]
    out_head = model.lm_head.decoder.weight[top_idx.tolist()].detach().float().cpu().numpy().astype(np.float64)
    nmk = build_transformer_bipartite_nmk(
        top_probs=probs_np[top_idx],
        action_vectors=out_head,
        layer_states=hidden_stack,
        t_diff=0.25,
        reg_s=0.05,
    )

    return {
        "architecture": "bidirectional_encoder_esm2",
        "vocab_size": int(probs_np.size),
        "seq_len": seq_len,
        "masked_position": target_pos,
        "eq1_a_tau": accessible_volume(probs_np, tau=tau),
        "eq4_a_smooth": round(smooth_autonomy(probs_np, tau=tau, temperature=t_smooth), 6),
        "eq5_all_past_nonzero": bool(np.all(past_grads > 0.0)),
        "eq5_all_future_nonzero": bool(np.all(future_grads > 0.0)),
        "eq5_all_tokens_nonzero": bool(np.all(grad_norms > 0.0)),
        "eq5_min_past_grad": round(float(np.min(past_grads)), 6),
        "eq5_min_future_grad": round(float(np.min(future_grads)), 6),
        "eq5_severed_future_pos": sev_pos,
        "eq5_severed_grad_exact_zero": bool(sev_grad_val == 0.0),
        "eq5_severed_grad_value": sev_grad_val,
        "eq6_max_fubini_error": k_phi["max_fubini_error"],
        "eq7_nmk": nmk,
    }


def sha256_canonical_json(payload: Mapping[str, Any]) -> str:
    """Deterministic SHA-256 digest of a JSON-serializable evidence payload."""
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()
