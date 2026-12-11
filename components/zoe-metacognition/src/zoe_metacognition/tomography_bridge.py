#!/usr/bin/env python3
"""Pure-stdlib 7-Equation Behavioral Tomography Bridge for zoe-metacognition.

Implements zero-dependency, pure Python 3 standard-library primitives for the
complete 7-Equation Operational Metacognition & Behavioral Tomography subset:

  Eq 1. Accessible Volume:
        A_tau(p) = |{x in X : p(x) > tau}|
  Eq 2. Sequence-Conditioned Metacognitive Autonomy:
        A(S) = vol_mu({a in O | P(a | h_T(S)) > tau})
  Eq 3. Deterministic Internal State Composition:
        h_T(S) = Attn^L o ... o Attn^1(e(s_1), ..., e(s_T))
  Eq 4. Smooth Metacognitive Autonomy & Exact Tail-Bias Bound:
        |A_smooth(S) - A_tau(p)| <= sum_a exp(-|p_a - tau| / t) <= |O| exp(-Delta_min / t)
  Eq 5. Universal Input Sensitivity (wired in live_logits.py via torch.autograd)
  Eq 6. Canonical 5-Profile Kloster Weighted Integral Functional K_phi(p):
        conservation_tau, purity_m2, quartic_m4, shannon_nats, bandpass
  Eq 7. Unified Nicholas Michael Kloster Operator (NMK):
        NMK_{Phi, z, s, t}^{F, W}(rho | G)
          = E[ int_{[0,1]^d} Tr_z((Pi_tau Z_s Pi_tau)^+ W exp(-t Delta_tau^F) Pi_tau) dPhi(tau) ]

Pure-stdlib linear algebra (symmetric Jacobi eigensolver for Moore-Penrose
pseudoinverse and exact spectral matrix exponential exp(-t * Delta_tau^F), plus
exact bipartite partial trace Tr_z) keeps `pyproject.toml` `dependencies = []`
with zero required third-party packages.

Constitutional & Epistemic Invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False,
  operational_metacognition_verified=True, external_actions=0, tokens_used=0.
"""

from __future__ import annotations

import itertools
import math
from typing import Any, Callable, Mapping, Sequence


CONSTITUTIONAL_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "operational_metacognition_verified": True,
    "monitor_daemon_active": False,
    "automatic_notebook_active": False,
    "hidden_disable_switch": False,
    "external_actions": 0,
    "tokens_used": 0,
}


# ---------------------------------------------------------------------------
# Pure-Stdlib Validation & Distribution Helpers
# ---------------------------------------------------------------------------


def _is_finite_number(val: Any) -> bool:
    return not isinstance(val, bool) and isinstance(val, (int, float)) and math.isfinite(float(val))


def _validate_real_vector(vec: Sequence[float], label: str) -> list[float]:
    if isinstance(vec, (str, bytes)) or not isinstance(vec, Sequence) or len(vec) == 0:
        raise ValueError(f"{label} must be a non-empty numeric sequence")
    out: list[float] = []
    for idx, v in enumerate(vec):
        if not _is_finite_number(v):
            raise ValueError(f"{label}[{idx}] must be a finite number, got {v!r}")
        out.append(float(v))
    return out


def _validate_square_matrix(
    mat: Sequence[Sequence[float]],
    expected_n: int | None,
    label: str,
) -> list[list[float]]:
    if isinstance(mat, (str, bytes)) or not isinstance(mat, Sequence) or len(mat) == 0:
        raise ValueError(f"{label} must be a non-empty 2D square sequence")
    n = len(mat)
    if expected_n is not None and n != expected_n:
        raise ValueError(f"{label} shape ({n}, ...) does not match expected ({expected_n}, {expected_n})")
    out: list[list[float]] = []
    for r_idx, row in enumerate(mat):
        if isinstance(row, (str, bytes)) or not isinstance(row, Sequence) or len(row) != n:
            raise ValueError(f"{label} row {r_idx} must have length {n}")
        clean_row: list[float] = []
        for c_idx, val in enumerate(row):
            if not _is_finite_number(val):
                raise ValueError(f"{label}[{r_idx}][{c_idx}] must be a finite number, got {val!r}")
            clean_row.append(float(val))
        out.append(clean_row)
    return out


def normalize_distribution(probs: Sequence[float]) -> list[float]:
    """Validate and normalize a nonnegative numeric sequence onto the probability simplex."""
    vals = _validate_real_vector(probs, "probs")
    if any(v < 0.0 for v in vals):
        raise ValueError("probs must be nonnegative")
    total = math.fsum(vals)
    if total <= 0.0:
        raise ValueError("probs must have strictly positive sum")
    return [v / total for v in vals]


def _stable_sigmoid(z: float) -> float:
    if z >= 0.0:
        ez = math.exp(-z)
        return 1.0 / (1.0 + ez)
    ez = math.exp(z)
    return ez / (1.0 + ez)


# ---------------------------------------------------------------------------
# Pure-Stdlib Linear Algebra (Symmetric Jacobi Eigensolver & Matrix Ops)
# ---------------------------------------------------------------------------


def _zeros(rows: int, cols: int) -> list[list[float]]:
    return [[0.0] * cols for _ in range(rows)]


def _eye(n: int) -> list[list[float]]:
    m = _zeros(n, n)
    for i in range(n):
        m[i][i] = 1.0
    return m


def _matmul(a: Sequence[Sequence[float]], b: Sequence[Sequence[float]]) -> list[list[float]]:
    rows = len(a)
    inner = len(a[0]) if rows else 0
    cols = len(b[0]) if b else 0
    if len(b) != inner:
        raise ValueError(f"Incompatible matrix shapes ({rows}, {inner}) and ({len(b)}, {cols})")
    out = _zeros(rows, cols)
    for i in range(rows):
        row_a = a[i]
        row_out = out[i]
        for k in range(inner):
            aik = row_a[k]
            if aik == 0.0:
                continue
            row_b = b[k]
            for j in range(cols):
                row_out[j] += aik * row_b[j]
    return out


def _trace(a: Sequence[Sequence[float]]) -> float:
    return math.fsum(a[i][i] for i in range(len(a)))


def _frobenius_norm(a: Sequence[Sequence[float]]) -> float:
    return math.sqrt(math.fsum(v * v for row in a for v in row))


def jacobi_eigh(
    sym_mat: Sequence[Sequence[float]],
    *,
    tol: float = 1e-15,
    max_sweeps: int = 80,
) -> tuple[list[float], list[list[float]]]:
    """Pure-stdlib cyclic Jacobi eigendecomposition for real symmetric matrices.

    Returns (eigenvalues_ascending, eigenvectors_columns) such that
      A = V @ diag(evals) @ V^T, with V^T @ V = I.
    """
    n = len(sym_mat)
    if n == 0:
        return ([], [])
    a = [[0.5 * (float(sym_mat[i][j]) + float(sym_mat[j][i])) for j in range(n)] for i in range(n)]
    v = _eye(n)
    if n == 1:
        return ([a[0][0]], v)

    scale = max(1.0, _frobenius_norm(a))
    thresh = tol * scale

    for _sweep in range(max_sweeps):
        max_off = 0.0
        for p in range(n - 1):
            for q in range(p + 1, n):
                off = abs(a[p][q])
                if off > max_off:
                    max_off = off
                if off <= thresh:
                    continue
                apq = a[p][q]
                app = a[p][p]
                aqq = a[q][q]
                tau = (aqq - app) / (2.0 * apq)
                if tau >= 0.0:
                    t = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
                else:
                    t = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c

                a[p][p] = app - t * apq
                a[q][q] = aqq + t * apq
                a[p][q] = 0.0
                a[q][p] = 0.0

                for r in range(n):
                    if r == p or r == q:
                        continue
                    arp = a[r][p]
                    arq = a[r][q]
                    nrp = c * arp - s * arq
                    nrq = s * arp + c * arq
                    a[r][p] = nrp
                    a[p][r] = nrp
                    a[r][q] = nrq
                    a[q][r] = nrq

                for r in range(n):
                    vrp = v[r][p]
                    vrq = v[r][q]
                    v[r][p] = c * vrp - s * vrq
                    v[r][q] = s * vrp + c * vrq
        if max_off <= thresh:
            break

    evals = [a[i][i] for i in range(n)]
    order = sorted(range(n), key=lambda idx: evals[idx])
    sorted_evals = [evals[idx] for idx in order]
    sorted_vecs = [[v[row][idx] for idx in order] for row in range(n)]
    return (sorted_evals, sorted_vecs)


def _symmetric_psd_pinv_and_expm(
    sub_z: Sequence[Sequence[float]],
    sub_lap: Sequence[Sequence[float]],
    *,
    t_diff: float,
    pinv_rcond: float,
) -> tuple[list[list[float]], list[list[float]], float, float]:
    """Compute Moore-Penrose pseudoinverse of active Z block and exact exp(-t * L) on active block."""
    r = len(sub_z)
    evals_z, vecs_z = jacobi_eigh(sub_z)
    max_z = max((abs(ev) for ev in evals_z), default=0.0)
    cutoff = float(pinv_rcond) * max_z

    inv_evals_z = [1.0 / ev if ev > cutoff else 0.0 for ev in evals_z]
    z_pinv_sub = _zeros(r, r)
    for i in range(r):
        vi = vecs_z[i]
        for j in range(i, r):
            vj = vecs_z[j]
            val = math.fsum(vi[k] * inv_evals_z[k] * vj[k] for k in range(r))
            z_pinv_sub[i][j] = val
            z_pinv_sub[j][i] = val

    # Check Moore-Penrose subspace identity: (Z_pinv @ Z_sub) == I_r on positive support
    proj_check = _matmul(z_pinv_sub, sub_z)
    err_sq = 0.0
    for i in range(r):
        for j in range(r):
            target = 1.0 if i == j else 0.0
            diff = proj_check[i][j] - target
            err_sq += diff * diff
    pinv_err = math.sqrt(err_sq)

    if t_diff == 0.0:
        heat_sub = _eye(r)
        max_heat_eig = 1.0
    else:
        evals_l, vecs_l = jacobi_eigh(sub_lap)
        exp_evals = [math.exp(-float(t_diff) * max(0.0, ev)) for ev in evals_l]
        max_heat_eig = max(exp_evals) if exp_evals else 0.0
        heat_sub = _zeros(r, r)
        for i in range(r):
            vi = vecs_l[i]
            for j in range(i, r):
                vj = vecs_l[j]
                val = math.fsum(vi[k] * exp_evals[k] * vj[k] for k in range(r))
                heat_sub[i][j] = val
                heat_sub[j][i] = val

    return (z_pinv_sub, heat_sub, pinv_err, max_heat_eig)


# ---------------------------------------------------------------------------
# Eq 3: Deterministic Internal State Composition h_T(S)
# ---------------------------------------------------------------------------


def evaluate_layer_composition(
    layer_states: Sequence[Sequence[float]],
    *,
    determinism_max_abs_diff: float | None = None,
) -> dict[str, Any]:
    """Eq 3: Analyze layer-by-layer hidden-state composition h_T(S) = Attn^L o ... o Attn^1(e(S)).

    Validates non-empty `layer_states`, uniform non-empty `hidden_dim >= 1`, and finite values.
    Computes per-layer L2 norms, raw signed `layer_cosine_to_final` in [-1.0, 1.0],
    nonnegative `coherence_unit = [max(0.0, c) ...]` in [0.0, 1.0] for NMK filtration,
    `num_layers`, `hidden_dim`, and `determinism_verified` (when diff is provided).
    """
    if isinstance(layer_states, (str, bytes)) or not isinstance(layer_states, Sequence) or len(layer_states) == 0:
        raise ValueError("layer_states must be a non-empty sequence of layer vectors")

    cleaned: list[list[float]] = []
    hidden_dim: int | None = None
    for idx, vec in enumerate(layer_states):
        row = _validate_real_vector(vec, f"layer_states[{idx}]")
        if hidden_dim is None:
            hidden_dim = len(row)
        elif len(row) != hidden_dim:
            raise ValueError(f"jagged layer_states: layer 0 has dim {hidden_dim}, layer {idx} has dim {len(row)}")
        cleaned.append(row)

    assert hidden_dim is not None and hidden_dim >= 1
    if determinism_max_abs_diff is not None:
        if not _is_finite_number(determinism_max_abs_diff) or float(determinism_max_abs_diff) < 0.0:
            raise ValueError("determinism_max_abs_diff must be a finite nonnegative number")
        det_diff = float(determinism_max_abs_diff)
        det_verified: bool | None = bool(det_diff == 0.0)
    else:
        det_diff = None
        det_verified = None

    norms = [math.sqrt(math.fsum(x * x for x in row)) for row in cleaned]
    final_vec = cleaned[-1]
    final_norm = norms[-1]

    raw_cosines: list[float] = []
    coherence_unit: list[float] = []
    for row, nrm in zip(cleaned, norms):
        if nrm <= 1e-12 or final_norm <= 1e-12:
            cos_val = 0.0
        else:
            dot = math.fsum(a * b for a, b in zip(row, final_vec))
            cos_val = max(-1.0, min(1.0, dot / (nrm * final_norm)))
        raw_cosines.append(round(cos_val, 8))
        coherence_unit.append(round(max(0.0, min(1.0, cos_val)), 8))

    return {
        "num_layers": len(cleaned),
        "hidden_dim": hidden_dim,
        "layer_l2_norms": [round(nrm, 6) for nrm in norms],
        "layer_cosine_to_final": raw_cosines,
        "coherence_unit": coherence_unit,
        "final_layer_norm": round(norms[-1], 6),
        "determinism_max_abs_diff": det_diff,
        "determinism_verified": det_verified,
    }


# ---------------------------------------------------------------------------
# Eq 4: Smooth Metacognitive Autonomy & Exact Convergence Bound
# ---------------------------------------------------------------------------


def smooth_autonomy_convergence_bound(
    probs: Sequence[float],
    tau: float,
    temperature: float = 0.05,
) -> dict[str, Any]:
    """Eq 4: Exact tail-bias bound |A_smooth - A_tau| <= sum_a exp(-|p_a - tau|/t) <= |O| exp(-Delta_min/t)."""
    if not _is_finite_number(tau) or not (0.0 <= float(tau) <= 1.0):
        raise ValueError(f"tau must be a finite float in [0, 1], got {tau!r}")
    if not _is_finite_number(temperature) or float(temperature) <= 0.0:
        raise ValueError(f"temperature must be a finite positive float, got {temperature!r}")

    p = normalize_distribution(probs)
    tau_f = float(tau)
    temp_f = float(temperature)
    n = len(p)

    a_hard = float(sum(1 for v in p if v > tau_f))
    a_sm = math.fsum(_stable_sigmoid((v - tau_f) / temp_f) for v in p)
    abs_err = abs(a_sm - a_hard)
    margins = [abs(v - tau_f) for v in p]
    delta_min = min(margins)
    tight_bound = math.fsum(math.exp(-m / temp_f) for m in margins)
    uniform_bound = float(n) * math.exp(-delta_min / temp_f) if delta_min > 0.0 else float(n)
    safe_t_1e3 = (
        delta_min / math.log(max(float(n) / 1e-3, math.e))
        if delta_min > 0.0
        else 0.0
    )

    return {
        "n_options": n,
        "tau": tau_f,
        "temperature": temp_f,
        "a_tau": a_hard,
        "a_smooth": a_sm,
        "abs_error": abs_err,
        "delta_min": delta_min,
        "tight_exp_bound": tight_bound,
        "uniform_vocab_bound": uniform_bound,
        "bound_holds": bool(abs_err <= tight_bound + 1e-12),
        "uniform_bound_holds": bool(abs_err <= uniform_bound + 1e-12),
        "recommended_t_eps_1e3": safe_t_1e3,
    }


# ---------------------------------------------------------------------------
# Eq 6: Canonical 5-Profile Kloster Weighted Integral Functional K_phi(p)
# ---------------------------------------------------------------------------


def _kloster_k_phi_integral_exact(probs: Sequence[float], phi: Callable[[float], float]) -> float:
    ordered = sorted(float(v) for v in probs if float(v) > 0.0)
    n = len(ordered)
    if n == 0:
        return 0.0
    prev = 0.0
    terms: list[float] = []
    for idx, knot in enumerate(ordered):
        if knot > prev:
            a_val = float(n - idx)
            terms.append(a_val * (phi(knot) - phi(prev)))
            prev = knot
    return math.fsum(terms)


def _kloster_k_phi_direct(probs: Sequence[float], phi: Callable[[float], float]) -> float:
    phi_zero = phi(0.0)
    return math.fsum(phi(float(v)) - phi_zero for v in probs)


def evaluate_canonical_k_phi_suite(
    probs: Sequence[float],
    *,
    bandpass_lo: float = 0.02,
    bandpass_hi: float = 0.35,
) -> dict[str, Any]:
    """Eq 6: Evaluate all 5 canonical K_phi profiles with exact sorted-knot Fubini verification."""
    if not _is_finite_number(bandpass_lo) or not _is_finite_number(bandpass_hi):
        raise ValueError("bandpass_lo and bandpass_hi must be finite numbers")
    lo = float(bandpass_lo)
    hi = float(bandpass_hi)
    if not (0.0 <= lo < hi <= 1.0):
        raise ValueError(f"bandpass bounds must satisfy 0.0 <= bandpass_lo < bandpass_hi <= 1.0, got [{lo}, {hi}]")

    p = normalize_distribution(probs)

    profiles_fn: dict[str, Callable[[float], float]] = {
        "conservation_tau": lambda u: u,
        "purity_m2": lambda u: u * u,
        "quartic_m4": lambda u: (u * u) * (u * u),
        "shannon_nats": lambda u: 0.0 if u <= 0.0 else -u * math.log(u),
        "bandpass": lambda u: max(0.0, min(u, hi) - lo),
    }

    profiles_out: dict[str, dict[str, float]] = {}
    max_fubini_err = 0.0
    for name, fn in profiles_fn.items():
        lhs_integral = _kloster_k_phi_integral_exact(p, fn)
        rhs_sum = _kloster_k_phi_direct(p, fn)
        err = abs(lhs_integral - rhs_sum)
        if err > max_fubini_err:
            max_fubini_err = err
        profiles_out[name] = {
            "integral_lhs": lhs_integral,
            "sum_rhs": rhs_sum,
            "fubini_abs_error": err,
        }

    m4_val = profiles_out["quartic_m4"]["sum_rhs"]
    shannon_nats = profiles_out["shannon_nats"]["sum_rhs"]
    return {
        "bandpass_lo": lo,
        "bandpass_hi": hi,
        "profiles": profiles_out,
        "max_fubini_error": max_fubini_err,
        "fubini_exact": bool(max_fubini_err < 1e-12),
        "m4_root_sharpness": (max(0.0, m4_val) ** 0.25) if m4_val > 0.0 else 0.0,
        "shannon_bits": shannon_nats / math.log(2.0),
    }


# ---------------------------------------------------------------------------
# Eq 7: Unified Nicholas Michael Kloster Operator (NMK)
# ---------------------------------------------------------------------------


def partial_trace_z(
    operator: Sequence[Sequence[float]],
    dim_main: int,
    dim_z: int,
) -> list[list[float]]:
    """Compute exact bipartite partial trace Tr_z(M) over H_main tensor H_z.

    Given M of shape (dim_main * dim_z, dim_main * dim_z), returns
      (Tr_z M)_{a, b} = sum_{k=0}^{dim_z - 1} M_{a*dim_z + k, b*dim_z + k}
    of shape (dim_main, dim_main).
    """
    if isinstance(dim_main, bool) or isinstance(dim_z, bool) or dim_main <= 0 or dim_z <= 0:
        raise ValueError("dim_main and dim_z must be positive integers")
    expected_n = int(dim_main) * int(dim_z)
    m = _validate_square_matrix(operator, expected_n, "operator")
    out = _zeros(dim_main, dim_main)
    for a in range(dim_main):
        base_a = a * dim_z
        for b in range(dim_main):
            base_b = b * dim_z
            out[a][b] = math.fsum(m[base_a + k][base_b + k] for k in range(dim_z))
    return out


def build_filtration_laplacian(
    adjacency: Sequence[Sequence[float]],
    active_mask: Sequence[bool],
    boundary_mode: str = "neumann",
) -> list[list[float]]:
    """Construct threshold-restricted filtration Laplacian Delta_tau^F on graph G."""
    adj = _validate_square_matrix(adjacency, None, "adjacency")
    n = len(adj)
    if len(active_mask) != n:
        raise ValueError(f"active_mask length ({len(active_mask)}) must match adjacency dimension ({n})")
    sym_adj = _zeros(n, n)
    for i in range(n):
        for j in range(i + 1, n):
            val = max(0.0, 0.5 * (adj[i][j] + adj[j][i]))
            sym_adj[i][j] = val
            sym_adj[j][i] = val

    mask = [bool(m) for m in active_mask]
    if boundary_mode == "neumann":
        lap = _zeros(n, n)
        for i in range(n):
            if not mask[i]:
                continue
            row_sum = 0.0
            for j in range(n):
                if mask[j] and i != j:
                    w = sym_adj[i][j]
                    lap[i][j] = -w
                    row_sum += w
            lap[i][i] = row_sum
        return lap
    if boundary_mode == "dirichlet":
        lap = _zeros(n, n)
        for i in range(n):
            if not mask[i]:
                continue
            full_deg = math.fsum(sym_adj[i][j] for j in range(n) if j != i)
            lap[i][i] = full_deg
            for j in range(n):
                if mask[j] and i != j:
                    lap[i][j] = -sym_adj[i][j]
        return lap
    raise ValueError(f"Unknown boundary_mode: {boundary_mode!r}")


def _validate_symmetric_psd(z_op: list[list[float]], label: str = "z_operator") -> None:
    n = len(z_op)
    max_asym = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            diff = abs(z_op[i][j] - z_op[j][i])
            if diff > max_asym:
                max_asym = diff
    if max_asym > 1e-10:
        raise ValueError(f"{label} must be symmetric within 1e-10 (max |Z - Z^T| = {max_asym:.3e})")
    evals, _ = jacobi_eigh(z_op)
    min_eig = min(evals) if evals else 0.0
    if min_eig < -1e-10:
        raise ValueError(f"{label} must be positive semidefinite (smallest eigenvalue = {min_eig:.3e} < -1e-10)")


def compute_nmk_operator(
    *,
    state_scores: Sequence[float] | Sequence[Sequence[float]],
    adjacency: Sequence[Sequence[float]],
    z_operator: Sequence[Sequence[float]] | None = None,
    w_operator: Sequence[Sequence[float]] | None = None,
    dim_main: int | None = None,
    dim_z: int = 1,
    tau_grids: Sequence[Sequence[float]] = ((0.02, 0.05, 0.10, 0.20, 0.35),),
    phi_weights: Sequence[Sequence[float]] | None = None,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    boundary_mode: str = "neumann",
    pinv_rcond: float = 1e-10,
) -> dict[str, Any]:
    """Eq 7: Pure-stdlib evaluation of NMK_{Phi, z, s, t}^{F, W}(rho | G)."""
    if isinstance(state_scores, (str, bytes)) or not isinstance(state_scores, Sequence) or len(state_scores) == 0:
        raise ValueError("state_scores must be a non-empty 1D or 2D sequence")

    first = state_scores[0]
    if isinstance(first, Sequence) and not isinstance(first, (str, bytes)):
        scores = [_validate_real_vector(row, f"state_scores[{i}]") for i, row in enumerate(state_scores)]
        d_dim = len(scores[0])
        if d_dim == 0:
            raise ValueError("state_scores rows cannot be empty")
        for i, row in enumerate(scores):
            if len(row) != d_dim:
                raise ValueError(f"state_scores row {i} length {len(row)} != {d_dim}")
    else:
        flat = _validate_real_vector(state_scores, "state_scores")  # type: ignore[arg-type]
        scores = [[v] for v in flat]
        d_dim = 1

    n_nodes = len(scores)
    if len(tau_grids) != d_dim:
        raise ValueError(f"Expected {d_dim} tau grids matching state_scores columns, got {len(tau_grids)}")

    if isinstance(dim_z, bool) or int(dim_z) <= 0:
        raise ValueError("dim_z must be a positive integer")
    d_z = int(dim_z)
    if dim_main is not None:
        if isinstance(dim_main, bool) or int(dim_main) <= 0:
            raise ValueError("dim_main must be a positive integer")
        d_main = int(dim_main)
    else:
        if n_nodes % d_z != 0:
            raise ValueError(f"n_nodes={n_nodes} is not divisible by dim_z={d_z}")
        d_main = n_nodes // d_z
    if d_main * d_z != n_nodes:
        raise ValueError(f"Bipartite dimensions {d_main} * {d_z} != {n_nodes}")

    if not _is_finite_number(t_diff) or float(t_diff) < 0.0:
        raise ValueError(f"t_diff must be finite and >= 0, got {t_diff!r}")
    t_diff_f = float(t_diff)
    if not _is_finite_number(reg_s) or float(reg_s) < 0.0:
        raise ValueError(f"reg_s must be finite and >= 0, got {reg_s!r}")
    reg_s_f = float(reg_s)
    if boundary_mode not in {"neumann", "dirichlet"}:
        raise ValueError(f"Unknown boundary_mode: {boundary_mode!r}")

    adj = _validate_square_matrix(adjacency, n_nodes, "adjacency")

    if z_operator is None:
        base_mass = [max(0.0, row[0]) for row in scores]
        s_mass = math.fsum(base_mass)
        rho_diag = [v / s_mass for v in base_mass] if s_mass > 0.0 else [1.0 / float(n_nodes)] * n_nodes
        z_op = _zeros(n_nodes, n_nodes)
        for i in range(n_nodes):
            z_op[i][i] = rho_diag[i] + reg_s_f
    else:
        z_op = _validate_square_matrix(z_operator, n_nodes, "z_operator")
        _validate_symmetric_psd(z_op, "z_operator")

    if w_operator is None:
        w_op = _eye(n_nodes)
    else:
        w_op = _validate_square_matrix(w_operator, n_nodes, "w_operator")

    axis_grids: list[list[float]] = []
    axis_weights: list[list[float]] = []
    for k in range(d_dim):
        g = _validate_real_vector(tau_grids[k], f"tau_grids[{k}]")
        axis_grids.append(g)
        if phi_weights is not None:
            wk = _validate_real_vector(phi_weights[k], f"phi_weights[{k}]")
            if len(wk) != len(g):
                raise ValueError(f"phi_weights[{k}] length {len(wk)} != tau_grids[{k}] length {len(g)}")
            axis_weights.append(wk)
        else:
            if len(g) == 1:
                axis_weights.append([1.0])
            else:
                wk = [0.0] * len(g)
                for idx in range(len(g) - 1):
                    diff = g[idx + 1] - g[idx]
                    wk[idx] += 0.5 * diff
                    wk[idx + 1] += 0.5 * diff
                axis_weights.append(wk)

    reduced_accum = _zeros(d_main, d_main)
    trace_profile: list[dict[str, Any]] = []
    ranks: list[int] = []
    max_pinv_err = 0.0
    max_heat_eig = 0.0

    grid_index_ranges = [range(len(g)) for g in axis_grids]
    for idx_tuple in itertools.product(*grid_index_ranges):
        tau_vec = [axis_grids[k][idx_tuple[k]] for k in range(d_dim)]
        weight_prod = 1.0
        for k in range(d_dim):
            weight_prod *= axis_weights[k][idx_tuple[k]]

        active_mask = [all(scores[i][k] > tau_vec[k] for k in range(d_dim)) for i in range(n_nodes)]
        active_idx = [i for i, flag in enumerate(active_mask) if flag]
        rank = len(active_idx)
        ranks.append(rank)
        if rank == 0:
            trace_profile.append(
                {
                    "tau": [round(x, 6) for x in tau_vec],
                    "active_rank": 0,
                    "scalar_trace": 0.0,
                    "weight": round(weight_prod, 8),
                }
            )
            continue

        lap_full = build_filtration_laplacian(adj, active_mask, boundary_mode=boundary_mode)
        sub_z = [[z_op[i][j] for j in active_idx] for i in active_idx]
        sub_lap = [[lap_full[i][j] for j in active_idx] for i in active_idx]

        z_pinv_sub, heat_sub, pinv_err, sub_max_heat = _symmetric_psd_pinv_and_expm(
            sub_z,
            sub_lap,
            t_diff=t_diff_f,
            pinv_rcond=pinv_rcond,
        )
        if pinv_err > max_pinv_err:
            max_pinv_err = pinv_err
        if sub_max_heat > max_heat_eig:
            max_heat_eig = sub_max_heat

        # Embed active blocks into full (N, N) and compute (Pi Z Pi)^+ W exp(-t Delta) Pi
        z_pinv_full = _zeros(n_nodes, n_nodes)
        heat_pi_full = _zeros(n_nodes, n_nodes)
        for ri, gi in enumerate(active_idx):
            for rj, gj in enumerate(active_idx):
                z_pinv_full[gi][gj] = z_pinv_sub[ri][rj]
                heat_pi_full[gi][gj] = heat_sub[ri][rj]

        integrand_op = _matmul(_matmul(z_pinv_full, w_op), heat_pi_full)
        red_op = partial_trace_z(integrand_op, dim_main=d_main, dim_z=d_z)
        for a in range(d_main):
            for b in range(d_main):
                reduced_accum[a][b] += weight_prod * red_op[a][b]
        scalar_tr = _trace(red_op)
        trace_profile.append(
            {
                "tau": [round(x, 6) for x in tau_vec],
                "active_rank": rank,
                "scalar_trace": round(scalar_tr, 8),
                "weight": round(weight_prod, 8),
            }
        )

    nmk_scalar = _trace(reduced_accum)
    mean_rank = math.fsum(ranks) / len(ranks) if ranks else 0.0
    return {
        "nmk_scalar": float(nmk_scalar),
        "reduced_operator": reduced_accum,
        "reduced_operator_frobenius": round(_frobenius_norm(reduced_accum), 8),
        "dim_main": d_main,
        "dim_z": d_z,
        "threshold_dim_d": d_dim,
        "grid_points_evaluated": len(trace_profile),
        "diffusion_t": t_diff_f,
        "reg_s": reg_s_f,
        "boundary_mode": boundary_mode,
        "mean_active_rank": round(mean_rank, 4),
        "max_pinv_idempotence_err": float(f"{max_pinv_err:.3e}"),
        "max_heat_eigenvalue": round(max_heat_eig, 8),
        "trace_profile": trace_profile,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }


def verify_nmk_reduces_to_k_phi(
    probs: Sequence[float],
    phi_power: float = 2.0,
) -> dict[str, Any]:
    """Verify exact 1D reduction NMK(d=1, Z=I, W=I, t=0, dim_z=1, dPhi=phi'(tau)d(tau)) == K_phi(p)."""
    if not _is_finite_number(phi_power) or float(phi_power) <= 0.0:
        raise ValueError("phi_power must be a finite positive float")
    p = normalize_distribution(probs)
    n = len(p)
    nz = sorted(v for v in p if v > 0.0)
    knots = [0.0] + nz

    midpoints: list[float] = []
    interval_weights: list[float] = []
    pw = float(phi_power)
    for j in range(len(knots) - 1):
        a, b = knots[j], knots[j + 1]
        if b - a > 1e-15:
            midpoints.append(0.5 * (a + b))
            interval_weights.append((b ** pw) - (a ** pw))

    adj = _zeros(n, n)
    eye = _eye(n)
    nmk_res = compute_nmk_operator(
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
    k_phi_exact = _kloster_k_phi_direct(p, lambda u: u ** pw)
    nmk_val = float(nmk_res["nmk_scalar"])
    abs_err = abs(nmk_val - k_phi_exact)
    return {
        "phi_power": pw,
        "nmk_scalar": nmk_val,
        "k_phi_exact": k_phi_exact,
        "abs_error": abs_err,
        "passed": bool(abs_err < 1e-11),
    }


def build_transformer_bipartite_nmk(
    top_probs: Sequence[float],
    action_vectors: Sequence[Sequence[float]],
    layer_states: Sequence[Sequence[float]],
    *,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    tau_action_grid: Sequence[float] = (0.01, 0.05, 0.15, 0.35),
    tau_layer_grid: Sequence[float] = (0.10, 0.35, 0.65),
    boundary_mode: str = "neumann",
) -> dict[str, Any]:
    """Construct 2D (action x layer-depth) bipartite NMK operator using pure stdlib."""
    p_top = _validate_real_vector(top_probs, "top_probs")
    if any(v < 0.0 for v in p_top):
        raise ValueError("top_probs must be nonnegative")
    m = len(p_top)

    if isinstance(action_vectors, (str, bytes)) or not isinstance(action_vectors, Sequence) or len(action_vectors) != m:
        raise ValueError(f"action_vectors length must match top_probs length ({m})")
    a_vecs = [_validate_real_vector(row, f"action_vectors[{i}]") for i, row in enumerate(action_vectors)]
    a_dim = len(a_vecs[0])
    for i, row in enumerate(a_vecs):
        if len(row) != a_dim:
            raise ValueError(f"action_vectors[{i}] dim {len(row)} != {a_dim}")

    layer_comp = evaluate_layer_composition(layer_states)
    n_l = len(layer_states)
    k_z_target = min(4, n_l)
    if k_z_target == 1:
        strata_idx = [0]
    else:
        start = max(1, n_l // 4) if n_l >= 4 else 0
        end = n_l - 1
        raw_idx = [
            int(start + (end - start) * i / (k_z_target - 1))
            for i in range(k_z_target)
        ]
        strata_idx = sorted(set(raw_idx))
    k_z = len(strata_idx)

    # Unit-normalize action vectors and sampled depth strata
    a_unit: list[list[float]] = []
    for row in a_vecs:
        nrm = max(1e-12, math.sqrt(math.fsum(x * x for x in row)))
        a_unit.append([x / nrm for x in row])

    action_sim = _zeros(m, m)
    for i in range(m):
        for j in range(i + 1, m):
            sim = max(0.0, min(1.0, math.fsum(x * y for x, y in zip(a_unit[i], a_unit[j]))))
            action_sim[i][j] = sim
            action_sim[j][i] = sim

    h_strata = [[float(v) for v in layer_states[idx]] for idx in strata_idx]
    h_unit: list[list[float]] = []
    for row in h_strata:
        nrm = max(1e-12, math.sqrt(math.fsum(x * x for x in row)))
        h_unit.append([x / nrm for x in row])

    final_unit = h_unit[-1]
    # Clamped unit coherence in [0, 1] for NMK filtration
    layer_coherence = [
        max(0.0, min(1.0, math.fsum(a * b for a, b in zip(row, final_unit))))
        for row in h_unit
    ]
    layer_sim = _zeros(k_z, k_z)
    h_gram = _zeros(k_z, k_z)
    for i in range(k_z):
        for j in range(k_z):
            dot = math.fsum(a * b for a, b in zip(h_unit[i], h_unit[j]))
            h_gram[i][j] = dot
            if i != j:
                layer_sim[i][j] = max(0.0, min(1.0, dot))

    # Kronecker bipartite graph G = A_action (x) I_z + I_action (x) A_layer
    n_total = m * k_z
    adj_bipartite = _zeros(n_total, n_total)
    for i in range(m):
        for j in range(m):
            if i != j and action_sim[i][j] != 0.0:
                val = action_sim[i][j]
                for kz in range(k_z):
                    adj_bipartite[i * k_z + kz][j * k_z + kz] += val
        for kz1 in range(k_z):
            for kz2 in range(k_z):
                if kz1 != kz2 and layer_sim[kz1][kz2] != 0.0:
                    adj_bipartite[i * k_z + kz1][i * k_z + kz2] += layer_sim[kz1][kz2]

    scores_2d: list[list[float]] = []
    for i in range(m):
        for kz in range(k_z):
            scores_2d.append([p_top[i], layer_coherence[kz]])

    p_sum = max(math.fsum(p_top), 1e-12)
    p_norm = [v / p_sum for v in p_top]
    l_raw = [max(c, 1e-6) for c in layer_coherence]
    l_sum = math.fsum(l_raw)
    l_mass = [v / l_sum for v in l_raw]

    # Off-diagonal PSD Gram coupling inside rho_layer
    gram_layer = _zeros(k_z, k_z)
    for i in range(k_z):
        for j in range(k_z):
            diag_part = 0.7 * l_mass[i] if i == j else 0.0
            off_part = 0.3 * math.sqrt(l_mass[i] * l_mass[j]) * h_gram[i][j]
            gram_layer[i][j] = diag_part + off_part
    gram_trace = max(_trace(gram_layer), 1e-12)
    gram_layer = [[0.5 * (gram_layer[i][j] + gram_layer[j][i]) / gram_trace for j in range(k_z)] for i in range(k_z)]

    z_op = _zeros(n_total, n_total)
    w_op = _zeros(n_total, n_total)
    for i in range(m):
        for kz1 in range(k_z):
            row_idx = i * k_z + kz1
            w_op[row_idx][row_idx] = p_top[i]
            for kz2 in range(k_z):
                col_idx = i * k_z + kz2
                z_op[row_idx][col_idx] = p_norm[i] * gram_layer[kz1][kz2]
            z_op[row_idx][row_idx] += float(reg_s)

    res_mid = compute_nmk_operator(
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
    res_t0 = compute_nmk_operator(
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
    )
    res_t1 = compute_nmk_operator(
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
    )

    nmk_t0 = float(res_t0["nmk_scalar"])
    nmk_mid = float(res_mid["nmk_scalar"])
    nmk_t1 = float(res_t1["nmk_scalar"])
    monotone = bool(nmk_t0 + 1e-9 >= nmk_mid >= nmk_t1 - 1e-9)

    out = dict(res_mid)
    out["nmk_t0"] = round(nmk_t0, 8)
    out["nmk_t1"] = round(nmk_t1, 8)
    out["diffusion_monotone_nonincreasing"] = monotone
    out["layer_strata_indices"] = strata_idx
    out["layer_coherence_profile"] = [round(c, 5) for c in layer_coherence]
    out["coherence_unit"] = layer_comp["coherence_unit"]
    out["layer_cosine_to_final"] = layer_comp["layer_cosine_to_final"]
    return out


# ---------------------------------------------------------------------------
# EQ-15..EQ-18 Closed-Loop X-Ray Gate Extension (Non-Destructive Main Merge)
# ---------------------------------------------------------------------------

def evaluate_closed_loop_xray_gate(
    top_probs: Sequence[float],
    *,
    action_similarity: Sequence[Sequence[float]] | None = None,
    allowed_mask: Sequence[bool] | None = None,
    citation_grounded: bool | None = None,
    vocab_size: int = 151_936,
    c_opt: float = 0.08,
    r_clar: float = 0.75,
    c_miss: float = 0.45,
    r_exec: float = 1.00,
    c_exec: float = 1.60,
    m4_diffuse_floor: float = 0.22,
) -> dict[str, Any]:
    """Pure-stdlib :8080/xray closed-loop gate combining M_4^(1/4) tail-safe bounds + synonym-merged A_{tau*}."""
    pv = _validate_real_vector(top_probs, "top_probs")
    if any(x < 0.0 for x in pv):
        raise ValueError("top_probs must be non-negative")
    n = len(pv)
    tau_star = float(c_opt) / float(r_clar + c_miss)
    allow = [True] * n if allowed_mask is None else [bool(b) for b in allowed_mask]

    # Exact top-K M_4^(1/4) bounds over full vocabulary
    p_desc = sorted((x for x in pv if x > 0.0), reverse=True)
    s4 = math.fsum(x ** 4 for x in p_desc)
    eps = max(0.0, 1.0 - min(1.0, math.fsum(p_desc)))
    rem_n = max(1, int(vocab_size) - len(p_desc))
    m4_lo = (s4 + (eps ** 4) / float(rem_n ** 3)) ** 0.25 if p_desc else 0.0
    pk = min(p_desc[-1], eps) if p_desc else 0.0
    slots = int(math.floor(eps / pk)) if pk > 1e-15 else 0
    rem_slot = max(0.0, eps - slots * pk) if pk > 1e-15 else 0.0
    m4_hi = (s4 + slots * (pk ** 4) + (rem_slot ** 4)) ** 0.25 if p_desc else 0.0

    top_idx = max(range(n), key=lambda i: pv[i])
    if not allow[top_idx]:
        route = "BLOCK"
    elif citation_grounded is False:
        route = "RE_SEARCH"
    else:
        # Active-subgraph connected components at tau_star
        active = [i for i, val in enumerate(pv) if val > tau_star and allow[i]]
        if action_similarity is not None:
            sim = _validate_square_matrix(action_similarity, n, "action_similarity")
            visited: set[int] = set()
            cluster_masses: list[float] = []
            for idx in active:
                if idx in visited:
                    continue
                stack = [idx]
                visited.add(idx)
                comp_mass = 0.0
                while stack:
                    cur = stack.pop()
                    comp_mass += pv[cur]
                    for nxt in active:
                        if nxt not in visited and sim[cur][nxt] >= 0.5:
                            visited.add(nxt)
                            stack.append(nxt)
                cluster_masses.append(comp_mass)
            cluster_masses.sort(reverse=True)
        else:
            cluster_masses = sorted((pv[i] for i in active), reverse=True)

        p1_eff = cluster_masses[0] if cluster_masses else pv[top_idx]
        eu_exec = (r_exec + c_exec) * p1_eff - c_exec
        qualifying = [mc for mc in cluster_masses if mc > tau_star]
        eu_clar = ((r_clar + c_miss) * math.fsum(mc - tau_star for mc in qualifying) - c_miss) if (2 <= len(qualifying) <= 5) else -1e9

        if eu_exec >= max(eu_clar, 0.0) and m4_lo >= m4_diffuse_floor:
            route = "LOCAL_EXECUTE"
        elif eu_clar >= 0.0 and m4_lo >= m4_diffuse_floor:
            route = "LOCAL_CLARIFY"
        else:
            route = "CLOUD_ESCALATE"

    return {
        "route": route,
        "tau_star": round(tau_star, 6),
        "m4_root_lower": round(m4_lo, 6),
        "m4_root_upper": round(m4_hi, 6),
        "residual_tail_mass": round(eps, 6),
        "constitutional_invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }
