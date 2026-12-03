"""6-strut icosahedral Snelson tensegrity core and SymPy auxetic proofs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import sympy as sp

CANONICAL_ASPECT_RATIO: float = 0.5
CANONICAL_FORCE_DENSITY_RATIO: float = -1.5


@dataclass(frozen=True)
class TensegrityCore:
    """Solved 12-node, 6-strut, 24-cable icosahedral tensegrity state."""

    radius_mm: float
    aspect_ratio: float
    nodes_mm: np.ndarray
    struts: np.ndarray
    cables: np.ndarray
    q_strut: float
    q_cable: float
    force_density_matrix: np.ndarray
    residual_frobenius: float
    max_nodal_force_norm: float
    strut_lengths_mm: np.ndarray
    cable_lengths_mm: np.ndarray
    stiffness_radial_n_per_mm: float


def _canonical_topology() -> tuple[np.ndarray, np.ndarray]:
    """Return 6 compression struts and 24 tension cables on 12 nodes."""
    struts = np.array(
        [
            [0, 1],
            [2, 3],
            [4, 5],
            [6, 7],
            [8, 9],
            [10, 11],
        ],
        dtype=np.int64,
    )
    cables = np.array(
        [
            # Pair X to Pair Y (8)
            [0, 6],
            [0, 7],
            [2, 6],
            [2, 7],
            [1, 4],
            [1, 5],
            [3, 4],
            [3, 5],
            # Pair X to Pair Z (8)
            [0, 9],
            [0, 11],
            [1, 9],
            [1, 11],
            [2, 8],
            [2, 10],
            [3, 8],
            [3, 10],
            # Pair Y to Pair Z (8)
            [4, 10],
            [4, 11],
            [5, 8],
            [5, 9],
            [6, 10],
            [6, 11],
            [7, 8],
            [7, 9],
        ],
        dtype=np.int64,
    )
    return struts, cables


def solve_icosahedral_tensegrity(
    radius_mm: float = 65.0,
    q_cable: float = 1.0,
    aspect_ratio: float = CANONICAL_ASPECT_RATIO,
    center_mm: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> TensegrityCore:
    """Build a 6-strut icosahedral tensegrity core and solve Q * P equilibrium.

    At canonical aspect_ratio = 0.5 (strut half-length h = R, half-separation s = R/2),
    setting q_strut = -1.5 * q_cable satisfies Q * P = 0 to machine precision.
    """
    if not math.isfinite(radius_mm) or radius_mm <= 0.0:
        raise ValueError(f"radius_mm must be positive and finite, got {radius_mm}")
    if not math.isfinite(q_cable) or q_cable <= 0.0:
        raise ValueError(f"q_cable must be positive and finite, got {q_cable}")
    if not math.isfinite(aspect_ratio) or not (0.05 <= aspect_ratio <= 2.0):
        raise ValueError(f"aspect_ratio must be in [0.05, 2.0], got {aspect_ratio}")

    h = float(radius_mm)
    s = float(aspect_ratio) * h
    cx, cy, cz = (float(center_mm[0]), float(center_mm[1]), float(center_mm[2]))

    nodes = np.array(
        [
            [-h, 0.0, +s],  # 0
            [+h, 0.0, +s],  # 1
            [-h, 0.0, -s],  # 2
            [+h, 0.0, -s],  # 3
            [+s, -h, 0.0],  # 4
            [+s, +h, 0.0],  # 5
            [-s, -h, 0.0],  # 6
            [-s, +h, 0.0],  # 7
            [0.0, +s, -h],  # 8
            [0.0, +s, +h],  # 9
            [0.0, -s, -h],  # 10
            [0.0, -s, +h],  # 11
        ],
        dtype=np.float64,
    )
    nodes[:, 0] += cx
    nodes[:, 1] += cy
    nodes[:, 2] += cz

    struts, cables = _canonical_topology()
    q_strut = CANONICAL_FORCE_DENSITY_RATIO * float(q_cable)

    q_mat = np.zeros((12, 12), dtype=np.float64)
    for i, j in struts:
        q_mat[i, i] += q_strut
        q_mat[j, j] += q_strut
        q_mat[i, j] -= q_strut
        q_mat[j, i] -= q_strut
    for i, j in cables:
        q_mat[i, i] += q_cable
        q_mat[j, j] += q_cable
        q_mat[i, j] -= q_cable
        q_mat[j, i] -= q_cable

    nodal_forces = q_mat @ nodes
    residual_frob = float(np.linalg.norm(nodal_forces, ord="fro"))
    max_force = float(np.max(np.linalg.norm(nodal_forces, axis=1)))

    strut_lengths = np.linalg.norm(nodes[struts[:, 1]] - nodes[struts[:, 0]], axis=1)
    cable_lengths = np.linalg.norm(nodes[cables[:, 1]] - nodes[cables[:, 0]], axis=1)

    # Effective radial stiffness scales linearly with cable force density and cable count
    stiffness_radial = float(4.0 * q_cable * (1.0 + aspect_ratio**2))

    return TensegrityCore(
        radius_mm=float(radius_mm),
        aspect_ratio=float(aspect_ratio),
        nodes_mm=nodes,
        struts=struts,
        cables=cables,
        q_strut=float(q_strut),
        q_cable=float(q_cable),
        force_density_matrix=q_mat,
        residual_frobenius=residual_frob,
        max_nodal_force_norm=max_force,
        strut_lengths_mm=strut_lengths,
        cable_lengths_mm=cable_lengths,
        stiffness_radial_n_per_mm=stiffness_radial,
    )


def auxetic_poisson_ratio(theta_rad: float, h_over_l: float = 1.6) -> float:
    """Kinematic Poisson ratio nu_yx(theta) for a re-entrant auxetic honeycomb cell.

    With re-entrant angle theta < 0 and rib ratio h/l > 1:
        X(theta) = 2 * l * cos(theta)
        Y(theta) = 2 * (h + l * sin(theta))
        nu_yx(theta) = -(dX / X) / (dY / Y) = sin(theta) * (h/l + sin(theta)) / cos(theta)**2
    """
    if not math.isfinite(theta_rad) or abs(theta_rad) >= (math.pi / 2.0 - 1e-4):
        raise ValueError(f"theta_rad must lie strictly inside (-pi/2, pi/2), got {theta_rad}")
    if not math.isfinite(h_over_l) or h_over_l <= 0.0:
        raise ValueError(f"h_over_l must be positive and finite, got {h_over_l}")
    sin_t = math.sin(theta_rad)
    cos_t = math.cos(theta_rad)
    return float((sin_t * (h_over_l + sin_t)) / (cos_t * cos_t))


def verify_tensegrity_and_auxetic_sympy() -> dict[str, Any]:
    """Symbolically prove tensegrity self-stress equilibrium and auxetic nu_yx < 0."""
    # 1. Symbolic 6-strut icosahedral tensegrity proof
    r_sym = sp.Symbol("R", positive=True)
    q_c_sym = sp.Symbol("q_c", positive=True)
    q_s_sym = sp.Rational(-3, 2) * q_c_sym
    s_sym = r_sym / 2
    h_sym = r_sym

    p_sym = sp.Matrix(
        [
            [-h_sym, 0, +s_sym],
            [+h_sym, 0, +s_sym],
            [-h_sym, 0, -s_sym],
            [+h_sym, 0, -s_sym],
            [+s_sym, -h_sym, 0],
            [+s_sym, +h_sym, 0],
            [-s_sym, -h_sym, 0],
            [-s_sym, +h_sym, 0],
            [0, +s_sym, -h_sym],
            [0, +s_sym, +h_sym],
            [0, -s_sym, -h_sym],
            [0, -s_sym, +h_sym],
        ]
    )

    struts, cables = _canonical_topology()
    q_sym = sp.zeros(12, 12)
    for i, j in struts:
        ii, jj = int(i), int(j)
        q_sym[ii, ii] += q_s_sym
        q_sym[jj, jj] += q_s_sym
        q_sym[ii, jj] -= q_s_sym
        q_sym[jj, ii] -= q_s_sym
    for i, j in cables:
        ii, jj = int(i), int(j)
        q_sym[ii, ii] += q_c_sym
        q_sym[jj, jj] += q_c_sym
        q_sym[ii, jj] -= q_c_sym
        q_sym[jj, ii] -= q_c_sym

    qp_sym = sp.simplify(q_sym * p_sym)
    tensegrity_symbolic_exact = qp_sym == sp.zeros(12, 3)

    core = solve_icosahedral_tensegrity(radius_mm=65.0, q_cable=1.25, aspect_ratio=0.5)
    tensegrity_numeric_ok = (
        abs((core.q_strut / core.q_cable) - (-1.5)) < 1e-14
        and core.residual_frobenius < 1e-11
    )

    # 2. Symbolic re-entrant auxetic Poisson proof & finite-difference validation
    theta = sp.Symbol("theta", real=True)
    r_hl = sp.Symbol("r_hl", positive=True)
    x_expr = 2 * sp.cos(theta)
    y_expr = 2 * (r_hl + sp.sin(theta))
    eps_x_rate = sp.diff(x_expr, theta) / x_expr
    eps_y_rate = sp.diff(y_expr, theta) / y_expr
    nu_derived = sp.simplify(-eps_x_rate / eps_y_rate)
    nu_expected = sp.sin(theta) * (r_hl + sp.sin(theta)) / (sp.cos(theta) ** 2)
    auxetic_formula_exact = sp.simplify(nu_derived - nu_expected) == 0

    h_over_l_val = 1.6
    delta = 1e-5
    test_angles = np.linspace(-math.pi / 3.0 + 0.05, -0.05, 17)
    max_fd_err = 0.0
    max_nu_val = -math.inf
    for th in test_angles:
        th_f = float(th)
        nu_exact = auxetic_poisson_ratio(th_f, h_over_l=h_over_l_val)
        x0 = 2.0 * math.cos(th_f)
        xp = 2.0 * math.cos(th_f + delta)
        xm = 2.0 * math.cos(th_f - delta)
        y0 = 2.0 * (h_over_l_val + math.sin(th_f))
        yp = 2.0 * (h_over_l_val + math.sin(th_f + delta))
        ym = 2.0 * (h_over_l_val + math.sin(th_f - delta))
        eps_x_fd = (xp - xm) / (2.0 * delta * x0)
        eps_y_fd = (yp - ym) / (2.0 * delta * y0)
        nu_fd = -eps_x_fd / eps_y_fd
        max_fd_err = max(max_fd_err, abs(nu_exact - nu_fd))
        max_nu_val = max(max_nu_val, nu_exact)

    auxetic_strictly_negative = bool(max_nu_val < 0.0)
    auxetic_fd_ok = bool(max_fd_err < 1e-10)

    return {
        "tensegrity_symbolic_exact": bool(tensegrity_symbolic_exact),
        "tensegrity_q_ratio": float(core.q_strut / core.q_cable),
        "tensegrity_residual_frobenius": float(core.residual_frobenius),
        "tensegrity_numeric_ok": bool(tensegrity_numeric_ok),
        "auxetic_formula_exact": bool(auxetic_formula_exact),
        "auxetic_formula_str": str(nu_derived),
        "auxetic_strictly_negative_on_reentrant_band": auxetic_strictly_negative,
        "auxetic_max_nu_on_band": float(max_nu_val),
        "auxetic_fd_max_error": float(max_fd_err),
        "auxetic_fd_ok": auxetic_fd_ok,
        "all_verified": bool(
            tensegrity_symbolic_exact
            and tensegrity_numeric_ok
            and auxetic_formula_exact
            and auxetic_strictly_negative
            and auxetic_fd_ok
        ),
    }
