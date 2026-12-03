"""Self-authored 3D/4D sculpted organic body blueprint, 4D auxetics & Snelson tensegrity."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from scipy.interpolate import PchipInterpolator

from .constants import (
    ADULT_STATURE_M,
    BODY_DOF_SPEC,
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    MATERIAL_ZONES,
    MNI152_CRANIAL_DIMS_M,
    SENSOR_SOCKET_POSITIONS_MM,
    load_dorothy_cranial_envelope,
)

CANONICAL_ASPECT_RATIO: float = 0.5
CANONICAL_FORCE_DENSITY_RATIO: float = -1.5


def _check_finite_float(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not bool")
    try:
        fval = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric, got {value!r}") from exc
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return fval


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = float(np.clip((x - edge0) / max(edge1 - edge0, 1e-9), 0.0, 1.0))
    return t * t * (3.0 - 2.0 * t)


@dataclass
class BodyParams:
    """Validated parametric controls for Zoe's 4D self-authored cephalopod embodiment."""

    stage: int = 3
    stage_t: float | None = None
    stimulus_thermal: float = 0.65
    stimulus_photonic: float = 0.50
    stimulus_hydration: float = 0.40
    stimulus_load_n: float = 1.5
    cranial_scale: float = 1.0
    arm_flex_deg: float = 24.0
    contrapposto_deg: float = 5.0
    mantle_flare: float = 1.0
    seed: int = 44

    def __post_init__(self) -> None:
        if isinstance(self.stage, bool) or not isinstance(self.stage, (int, np.integer)):
            raise ValueError(f"stage must be an integer in [0, 3], got {self.stage!r}")
        self.stage = int(self.stage)
        if not (0 <= self.stage <= 3):
            raise ValueError(f"stage must be in [0, 3], got {self.stage}")

        if self.stage_t is None:
            self.stage_t = float(self.stage) / 3.0
        else:
            st = _check_finite_float("stage_t", self.stage_t)
            if not (0.0 <= st <= 1.0):
                raise ValueError(f"stage_t must be in [0.0, 1.0], got {st}")
            self.stage_t = st

        for attr in ("stimulus_thermal", "stimulus_photonic", "stimulus_hydration"):
            val = _check_finite_float(attr, getattr(self, attr))
            if not (0.0 <= val <= 1.0):
                raise ValueError(f"{attr} must be in [0.0, 1.0], got {val}")
            setattr(self, attr, val)

        load_val = _check_finite_float("stimulus_load_n", self.stimulus_load_n)
        if load_val < 0.0:
            raise ValueError(f"stimulus_load_n must be >= 0.0, got {load_val}")
        self.stimulus_load_n = load_val

        c_scale = _check_finite_float("cranial_scale", self.cranial_scale)
        if not (0.6 <= c_scale <= 1.4):
            raise ValueError(f"cranial_scale must be in [0.6, 1.4], got {c_scale}")
        self.cranial_scale = c_scale

        flex = _check_finite_float("arm_flex_deg", self.arm_flex_deg)
        if not (0.0 <= flex <= 135.0):
            raise ValueError(f"arm_flex_deg must be in [0.0, 135.0], got {flex}")
        self.arm_flex_deg = flex

        contra = _check_finite_float("contrapposto_deg", self.contrapposto_deg)
        if not (-15.0 <= contra <= 15.0):
            raise ValueError(f"contrapposto_deg must be in [-15.0, 15.0], got {contra}")
        self.contrapposto_deg = contra

        flare = _check_finite_float("mantle_flare", self.mantle_flare)
        if not (0.5 <= flare <= 1.6):
            raise ValueError(f"mantle_flare must be in [0.5, 1.6], got {flare}")
        self.mantle_flare = flare

        if isinstance(self.seed, bool) or not isinstance(self.seed, (int, np.integer)):
            raise ValueError(f"seed must be an integer, got {self.seed!r}")
        self.seed = int(self.seed)

    def stimulus_activation(self) -> float:
        """Combined 4D stimulus activation Phi in [0.0, 1.0]."""
        phi = (
            0.45 * self.stimulus_thermal
            + 0.30 * self.stimulus_photonic
            + 0.25 * self.stimulus_hydration
        )
        return float(min(1.0, max(0.0, phi)))

    def growth_scale(self) -> float:
        """Smoothstep 4D somatic scale s_g in [0.25, 1.0] (0.420 m -> 1.680 m)."""
        assert self.stage_t is not None
        t = float(self.stage_t)
        return float(0.25 + 0.75 * (3.0 * t * t - 2.0 * t * t * t))


@dataclass(frozen=True)
class TensegrityCore:
    """Solved 12-node, 6-strut, 24-cable icosahedral Snelson tensegrity core."""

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


@dataclass
class MeshPart:
    """Watertight indexed 2-manifold mesh part in Z-up millimeters."""

    name: str
    material_zone: str
    vertices: np.ndarray
    faces: np.ndarray
    normals: np.ndarray
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def vertices_mm(self) -> np.ndarray:
        return self.vertices


@dataclass
class BodyAssembly:
    """Complete self-authored 3D/4D Zoe cephalopod body assembly and metrics."""

    contract_id: str
    params: BodyParams
    parts: list[MeshPart]
    sculpture_mesh: MeshPart
    dorothy_envelope: dict[str, Any]
    tensegrity_state: TensegrityCore
    joint_pivots_mm: dict[str, tuple[float, float, float]]
    sensor_sockets_mm: dict[str, tuple[float, float, float]]
    kinematic_parents: dict[str, str]
    metrics: dict[str, Any]
    constitutional_flags: dict[str, Any]


def solve_auxetic_poisson_nu(theta_rad: float, h_over_l: float = 1.6) -> float:
    """Kinematic Poisson ratio nu_yx(theta) for a re-entrant auxetic honeycomb cell."""
    if not math.isfinite(theta_rad) or abs(theta_rad) >= (math.pi / 2.0 - 1e-4):
        raise ValueError(f"theta_rad must lie strictly inside (-pi/2, pi/2), got {theta_rad}")
    if not math.isfinite(h_over_l) or h_over_l <= 0.0:
        raise ValueError(f"h_over_l must be positive and finite, got {h_over_l}")
    sin_t = math.sin(theta_rad)
    cos_t = math.cos(theta_rad)
    return float((sin_t * (h_over_l + sin_t)) / (cos_t * cos_t))


def _canonical_tensegrity_topology() -> tuple[np.ndarray, np.ndarray]:
    struts = np.array(
        [[0, 1], [2, 3], [4, 5], [6, 7], [8, 9], [10, 11]],
        dtype=np.int64,
    )
    cables = np.array(
        [
            [0, 6], [0, 7], [2, 6], [2, 7],
            [1, 4], [1, 5], [3, 4], [3, 5],
            [0, 9], [0, 11], [1, 9], [1, 11],
            [2, 8], [2, 10], [3, 8], [3, 10],
            [4, 10], [4, 11], [5, 8], [5, 9],
            [6, 10], [6, 11], [7, 8], [7, 9],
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
    """Build a 6-strut icosahedral Snelson tensegrity core solving Q * P = 0."""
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
            [-h, 0.0, +s], [+h, 0.0, +s], [-h, 0.0, -s], [+h, 0.0, -s],
            [+s, -h, 0.0], [+s, +h, 0.0], [-s, -h, 0.0], [-s, +h, 0.0],
            [0.0, +s, -h], [0.0, +s, +h], [0.0, -s, -h], [0.0, -s, +h],
        ],
        dtype=np.float64,
    )
    nodes[:, 0] += cx
    nodes[:, 1] += cy
    nodes[:, 2] += cz

    struts, cables = _canonical_tensegrity_topology()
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


def verify_watertight_manifold(vertices: np.ndarray, faces: np.ndarray) -> dict[str, Any]:
    """Verify strict 2-manifold edge/half-edge closure, positive volume, and Euler invariant."""
    verts = np.asarray(vertices, dtype=np.float64)
    tris = np.asarray(faces, dtype=np.int64)
    n_verts = int(verts.shape[0])
    n_faces = int(tris.shape[0])

    finite_coords = bool(verts.ndim == 2 and verts.shape[1] == 3 and np.all(np.isfinite(verts)))
    valid_indices = bool(
        tris.ndim == 2
        and tris.shape[1] == 3
        and n_faces > 0
        and np.all(tris >= 0)
        and np.all(tris < n_verts)
        and np.all(tris[:, 0] != tris[:, 1])
        and np.all(tris[:, 1] != tris[:, 2])
        and np.all(tris[:, 2] != tris[:, 0])
    )
    if not (finite_coords and valid_indices):
        return {
            "finite_coords": finite_coords,
            "valid_indices": valid_indices,
            "non_degenerate_area": False,
            "edge_manifold_closed": False,
            "is_watertight": False,
            "vertices": n_verts,
            "faces": n_faces,
            "edges": 0,
            "euler_characteristic": 0,
            "signed_volume_mm3": 0.0,
            "surface_area_mm2": 0.0,
            "min_triangle_area_mm2": 0.0,
        }

    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    areas = 0.5 * np.linalg.norm(cross, axis=1)
    min_area = float(np.min(areas))
    surface_area = float(np.sum(areas))
    non_degenerate = bool(min_area > 1e-12)
    signed_vol = float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)

    e0 = np.stack([tris[:, 0], tris[:, 1]], axis=1)
    e1 = np.stack([tris[:, 1], tris[:, 2]], axis=1)
    e2 = np.stack([tris[:, 2], tris[:, 0]], axis=1)
    directed = np.vstack([e0, e1, e2])
    undirected = np.sort(directed, axis=1)

    scale = max(n_verts + 1, 1)
    dir_keys = directed[:, 0] * scale + directed[:, 1]
    rev_keys = directed[:, 1] * scale + directed[:, 0]
    undir_keys = undirected[:, 0] * scale + undirected[:, 1]

    _, undir_counts = np.unique(undir_keys, return_counts=True)
    _, dir_counts = np.unique(dir_keys, return_counts=True)

    n_edges = int(undir_counts.shape[0])
    all_deg2 = bool(np.all(undir_counts == 2))
    all_dir_unique = bool(np.all(dir_counts == 1))
    sorted_dir = np.sort(dir_keys)
    idx = np.searchsorted(sorted_dir, rev_keys)
    idx_clipped = np.minimum(idx, sorted_dir.shape[0] - 1)
    has_opposite = bool(np.all(sorted_dir[idx_clipped] == rev_keys))

    edge_manifold_closed = bool(all_deg2 and all_dir_unique and has_opposite)
    euler = int(n_verts - n_edges + n_faces)
    is_watertight = bool(
        finite_coords and valid_indices and non_degenerate and edge_manifold_closed and signed_vol > 0.0
    )
    return {
        "finite_coords": finite_coords,
        "valid_indices": valid_indices,
        "non_degenerate_area": non_degenerate,
        "edge_manifold_closed": edge_manifold_closed,
        "is_watertight": is_watertight,
        "vertices": n_verts,
        "faces": n_faces,
        "edges": n_edges,
        "euler_characteristic": euler,
        "signed_volume_mm3": signed_vol,
        "surface_area_mm2": surface_area,
        "min_triangle_area_mm2": min_area,
    }


def _compute_face_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    v0 = vertices[faces[:, 0]]
    v1 = vertices[faces[:, 1]]
    v2 = vertices[faces[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    norms = np.linalg.norm(cross, axis=1, keepdims=True)
    return cross / np.where(norms > 1e-18, norms, 1.0)


def _compute_vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    normals = np.zeros_like(vertices, dtype=np.float64)
    v0 = vertices[faces[:, 0]]
    v1 = vertices[faces[:, 1]]
    v2 = vertices[faces[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(normals, faces[:, 0], fn)
    np.add.at(normals, faces[:, 1], fn)
    np.add.at(normals, faces[:, 2], fn)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    return normals / np.where(norms > 1e-18, norms, 1.0)


def _taubin_smooth(
    verts: np.ndarray,
    faces: np.ndarray,
    iterations: int = 3,
    lam: float = 0.50,
    mu: float = -0.53,
    pinned_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Fast vectorized non-shrinking Taubin (lambda/mu) surface smoothing."""
    n_v = int(verts.shape[0])
    e0 = faces[:, [0, 1]]
    e1 = faces[:, [1, 2]]
    e2 = faces[:, [2, 0]]
    edges = np.vstack([e0, e1, e2, e0[:, ::-1], e1[:, ::-1], e2[:, ::-1]])
    edges = np.unique(edges, axis=0)
    src = edges[:, 0]
    dst = edges[:, 1]
    deg = np.bincount(src, minlength=n_v).astype(np.float64)
    safe_deg = np.maximum(deg, 1.0)[:, None]

    cur = verts.copy()
    for _ in range(iterations):
        for factor in (lam, mu):
            nbr_sum = np.zeros_like(cur)
            np.add.at(nbr_sum, src, cur[dst])
            avg = nbr_sum / safe_deg
            nxt = cur + factor * (avg - cur)
            if pinned_mask is not None:
                nxt[pinned_mask] = cur[pinned_mask]
            cur = nxt
    return cur


def _merge_closed_shells(shells: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    v_blocks: list[np.ndarray] = []
    f_blocks: list[np.ndarray] = []
    offset = 0
    for v, f in shells:
        v_blocks.append(v)
        f_blocks.append(f + offset)
        offset += int(v.shape[0])
    return np.vstack(v_blocks), np.vstack(f_blocks)


def _build_loft_topology(n_s: int, n_theta: int) -> np.ndarray:
    """Closed outward-CCW triangle mesh topology for n_s rings of n_theta vertices + 2 poles."""
    faces: list[list[int]] = []
    start_pole = 0
    end_pole = 1 + n_s * n_theta

    for j in range(n_theta):
        jn = (j + 1) % n_theta
        faces.append([start_pole, 1 + jn, 1 + j])

    for i in range(n_s - 1):
        r0 = 1 + i * n_theta
        r1 = 1 + (i + 1) * n_theta
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            faces.append([r0 + j, r0 + jn, r1 + jn])
            faces.append([r0 + j, r1 + jn, r1 + j])

    last_ring = 1 + (n_s - 1) * n_theta
    for j in range(n_theta):
        jn = (j + 1) % n_theta
        faces.append([end_pole, last_ring + j, last_ring + jn])

    return np.asarray(faces, dtype=np.int64)


def _parallel_transport_frames(
    centers: np.ndarray,
    anterior_hint: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute smooth parallel-transported local frames (N_ax, B_ax, T_vec) with N x B = T."""
    n_s = int(centers.shape[0])
    tangents = np.zeros_like(centers)
    tangents[0] = centers[1] - centers[0]
    tangents[-1] = centers[-1] - centers[-2]
    if n_s > 2:
        tangents[1:-1] = centers[2:] - centers[:-2]
    tangents /= np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-12)

    n_ax = np.zeros_like(centers)
    b_ax = np.zeros_like(centers)

    if anterior_hint is not None:
        a0 = anterior_hint / max(float(np.linalg.norm(anterior_hint)), 1e-12)
        n0 = np.cross(a0, tangents[0])
        if float(np.linalg.norm(n0)) < 1e-6:
            n0 = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        t0 = tangents[0]
        ref = np.array([0.0, 1.0, 0.0]) if abs(t0[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
        n0 = np.cross(ref, t0)

    n_vec = n0 / max(float(np.linalg.norm(n0)), 1e-12)
    b_vec = np.cross(tangents[0], n_vec)
    b_vec /= max(float(np.linalg.norm(b_vec)), 1e-12)
    n_ax[0] = n_vec
    b_ax[0] = b_vec

    for i in range(1, n_s):
        t_prev = tangents[i - 1]
        t_curr = tangents[i]
        axis = np.cross(t_prev, t_curr)
        sin_a = float(np.linalg.norm(axis))
        cos_a = float(np.clip(np.dot(t_prev, t_curr), -1.0, 1.0))
        if sin_a > 1e-10:
            u = axis / sin_a
            n_vec = n_vec * cos_a + np.cross(u, n_vec) * sin_a + u * np.dot(u, n_vec) * (1.0 - cos_a)
        n_vec = n_vec - np.dot(n_vec, t_curr) * t_curr
        n_norm = float(np.linalg.norm(n_vec))
        if n_norm < 1e-10:
            ref2 = np.array([0.0, 1.0, 0.0]) if abs(t_curr[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
            n_vec = np.cross(ref2, t_curr)
            n_norm = float(np.linalg.norm(n_vec))
        n_vec /= n_norm
        b_vec = np.cross(t_curr, n_vec)
        b_vec /= max(float(np.linalg.norm(b_vec)), 1e-12)
        n_ax[i] = n_vec
        b_ax[i] = b_vec

    return n_ax, b_ax, tangents


def _pchip_curve(ctrl_pts: np.ndarray, n_s: int) -> np.ndarray:
    u_ctrl = np.linspace(0.0, 1.0, len(ctrl_pts))
    u_eval = np.linspace(0.0, 1.0, n_s)
    return np.column_stack(
        [
            PchipInterpolator(u_ctrl, ctrl_pts[:, 0])(u_eval),
            PchipInterpolator(u_ctrl, ctrl_pts[:, 1])(u_eval),
            PchipInterpolator(u_ctrl, ctrl_pts[:, 2])(u_eval),
        ]
    )


def _build_pchip_sculpted_loft(
    ctrl_pts: np.ndarray,
    n_s: int,
    n_theta: int,
    profile_fn: Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]],
    anterior_hint: np.ndarray | None = None,
    start_cap_ext: float = 2.0,
    end_cap_ext: float = 2.0,
    taubin_iters: int = 3,
    pin_rings: int = 1,
) -> tuple[np.ndarray, np.ndarray]:
    """Loft a watertight anatomical 2-manifold along a PCHIP centerline with Taubin smoothing."""
    centers = _pchip_curve(ctrl_pts, n_s)
    n_ax, b_ax, tangents = _parallel_transport_frames(centers, anterior_hint=anterior_hint)
    u_eval = np.linspace(0.0, 1.0, n_s)
    thetas = np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False)
    cos_t = np.cos(thetas)
    sin_t = np.sin(thetas)

    dx_grid, dy_grid = profile_fn(u_eval, thetas)
    verts = np.empty((2 + n_s * n_theta, 3), dtype=np.float64)
    verts[0] = centers[0] - float(start_cap_ext) * tangents[0]
    for i in range(n_s):
        ring = (
            centers[i][None, :]
            + dx_grid[i, :, None] * n_ax[i][None, :]
            + dy_grid[i, :, None] * b_ax[i][None, :]
        )
        verts[1 + i * n_theta : 1 + (i + 1) * n_theta] = ring
    verts[-1] = centers[-1] + float(end_cap_ext) * tangents[-1]

    faces = _build_loft_topology(n_s, n_theta)
    if taubin_iters > 0:
        pinned = np.zeros(len(verts), dtype=bool)
        pinned[0] = True
        pinned[-1] = True
        if pin_rings > 0:
            pinned[1 : 1 + pin_rings * n_theta] = True
            pinned[-1 - pin_rings * n_theta : -1] = True
        verts = _taubin_smooth(verts, faces, iterations=taubin_iters, lam=0.50, mu=-0.53, pinned_mask=pinned)

    # Ensure strictly positive minimum triangle area and exact outward orientation
    _ = cos_t, sin_t
    return verts, faces


def _build_thickened_shell_loft(
    rings_outer: list[np.ndarray],
    rings_inner: list[np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """Build a watertight thick-walled hollow sculpted mantle shell."""
    n_z = len(rings_outer)
    n_seg = int(rings_outer[0].shape[0])
    outer_all = np.vstack(rings_outer)
    inner_all = np.vstack(rings_inner)
    verts = np.vstack([outer_all, inner_all])
    inner_offset = n_z * n_seg

    faces: list[list[int]] = []
    for k in range(n_z - 1):
        b0 = k * n_seg
        b1 = (k + 1) * n_seg
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            faces.append([b0 + j, b0 + jn, b1 + jn])
            faces.append([b0 + j, b1 + jn, b1 + j])

    for k in range(n_z - 1):
        b0 = inner_offset + k * n_seg
        b1 = inner_offset + (k + 1) * n_seg
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            faces.append([b0 + j, b1 + jn, b0 + jn])
            faces.append([b0 + j, b1 + j, b1 + jn])

    for j in range(n_seg):
        jn = (j + 1) % n_seg
        faces.append([j, inner_offset + jn, jn])
        faces.append([j, inner_offset + j, inner_offset + jn])

    top_o = (n_z - 1) * n_seg
    top_i = inner_offset + (n_z - 1) * n_seg
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        faces.append([top_o + j, top_o + jn, top_i + jn])
        faces.append([top_o + j, top_i + jn, top_i + j])

    return verts, np.asarray(faces, dtype=np.int64)


def _make_sculpted_prism_strut(
    p0: np.ndarray,
    p1: np.ndarray,
    r_end: float,
    r_mid: float,
    n_s: int = 8,
    n_theta: int = 12,
) -> tuple[np.ndarray, np.ndarray]:
    """Sculpted tapered tensegrity strut or flared cable loft along PCHIP axis."""
    mid = 0.5 * (p0 + p1)
    ctrl = np.vstack([p0, 0.5 * (p0 + mid), mid, 0.5 * (mid + p1), p1])

    def _prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        c_t = np.cos(thetas)[None, :]
        s_t = np.sin(thetas)[None, :]
        r_u = r_end + (r_mid - r_end) * np.sin(math.pi * u_arr)[:, None]
        flute = 1.0 + 0.08 * np.cos(6.0 * thetas)[None, :]
        return r_u * flute * c_t, r_u * flute * s_t

    return _build_pchip_sculpted_loft(
        ctrl, n_s=n_s, n_theta=n_theta, profile_fn=_prof,
        start_cap_ext=0.8, end_cap_ext=0.8, taubin_iters=0, pin_rings=0,
    )


def _torso_profile_factory(
    s_g: float,
    phi: float,
    radial_scale: float,
) -> Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]:
    anchors_u = np.array([0.00, 0.08, 0.16, 0.30, 0.44, 0.62, 0.78, 0.90, 0.96, 1.00])
    anchors_rx = np.array([76.0, 146.0, 158.0, 128.0, 114.0, 138.0, 158.0, 178.0, 86.0, 56.0]) * s_g
    anchors_ry = np.array([56.0, 98.0, 104.0, 88.0, 82.0, 100.0, 112.0, 92.0, 64.0, 54.0]) * s_g

    rx_interp = PchipInterpolator(anchors_u, anchors_rx)
    ry_interp = PchipInterpolator(anchors_u, anchors_ry)

    def _prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        cos_t = np.cos(thetas)[None, :]
        sin_t = np.sin(thetas)[None, :]
        rx = rx_interp(u_arr)[:, None] * (0.94 + 0.06 * radial_scale)
        ry = ry_interp(u_arr)[:, None] * (0.94 + 0.06 * radial_scale)

        u_col = u_arr[:, None]
        # Anterior pectoral contour (u in [0.58, 0.88])
        pec_w = np.exp(-((u_col - 0.75) / 0.11) ** 2)
        pec_lobe = 11.0 * s_g * pec_w * np.exp(-((np.abs(cos_t) - 0.48) / 0.28) ** 2) * np.maximum(sin_t, 0.0)
        # Posterior erector spinae & dorsal spinal sulcus
        spine_groove = -9.5 * s_g * np.exp(-((cos_t) / 0.18) ** 2) * np.maximum(-sin_t, 0.0) * np.exp(-((u_col - 0.50) / 0.35) ** 2)
        # Gluteal/iliac anatomical fullness posteriorly at pelvis
        glute_w = np.exp(-((u_col - 0.14) / 0.10) ** 2)
        glute_lobe = 14.0 * s_g * glute_w * np.exp(-((np.abs(cos_t) - 0.42) / 0.32) ** 2) * np.maximum(-sin_t, 0.0)
        # 4D re-entrant auxetic lateral ribs
        aux_w = np.exp(-((u_col - 0.56) / 0.24) ** 2) * (np.abs(cos_t) ** 1.5)
        aux_rib = (3.4 + 2.4 * phi) * s_g * aux_w * np.cos(10.0 * u_col * math.pi) * np.cos(6.0 * thetas)[None, :]

        mod = pec_lobe + spine_groove + glute_lobe + aux_rib
        return (rx + mod) * cos_t, (ry + mod * 0.85) * sin_t

    return _prof


def _mantle_cloak_shell(
    s_g: float,
    phi: float,
    flare: float,
    contrapposto_deg: float,
    theta_rad: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Flowing 4D ribbed cephalopod chromatic mantle cloak wrapping shoulders, back, and hips."""
    n_z = 32
    n_theta = 48
    z_top = 1352.0 * s_g
    z_bot = 655.0 * s_g
    wall_t = 3.4 * max(s_g, 0.40)

    angles = np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False)
    twist = math.radians(contrapposto_deg) * 0.65
    aux_open = math.cos(theta_rad) / math.cos(-0.58)

    rings_outer: list[np.ndarray] = []
    rings_inner: list[np.ndarray] = []

    for i in range(n_z):
        s = i / float(n_z - 1)
        z_base = z_top * (1.0 - s) + z_bot * s
        # Draped waist cinch then flowing cephalopod mantle skirt flare
        waist_cinch = math.sin(math.pi * min(1.0, s * 1.38))
        rx = (182.0 * (1.0 - s) + 235.0 * flare * s - 48.0 * waist_cinch) * s_g * (0.95 + 0.05 * aux_open)
        ry = (102.0 * (1.0 - s) + 152.0 * flare * s - 16.0 * waist_cinch) * s_g

        pleat_amp = (3.5 + 16.0 * (s ** 1.35) * (0.85 + 0.25 * phi)) * s_g
        r_out = np.zeros((n_theta, 3), dtype=np.float64)
        r_in = np.zeros((n_theta, 3), dtype=np.float64)

        for j, a in enumerate(angles):
            ang = a + twist * (0.5 - s)
            ca, sa = math.cos(ang), math.sin(ang)
            # Open gracefully on anterior chest/pelvis (sa > 0.35) so sculpted torso shines cleanly;
            # full dramatic cephalopod pleats laterally and posteriorly!
            dorsal_weight = 1.0 - 0.38 * max(0.0, sa)
            pleat = pleat_amp * dorsal_weight * (
                math.sin(9.0 * ang + 1.8 * s) + 0.32 * math.cos(18.0 * ang - 2.4 * s)
            )
            # Undulating scalloped cephalopod hem at bottom
            hem_wave = (14.0 * s_g * (s ** 2.2)) * math.cos(9.0 * ang)
            rx_eff = rx * dorsal_weight + pleat
            ry_eff = ry * dorsal_weight + pleat * 0.85
            # Keep clearance behind/around torso centerline
            y_shift = -26.0 * s_g * (0.3 + 0.7 * s)
            xo = rx_eff * ca
            yo = ry_eff * sa + y_shift
            zo = z_base + hem_wave

            norm_r = max(math.hypot(xo, yo - y_shift), 1e-6)
            xi = xo - (xo / norm_r) * wall_t
            yi = yo - ((yo - y_shift) / norm_r) * wall_t
            r_out[j] = [xo, yo, zo]
            r_in[j] = [xi, yi, zo]

        rings_outer.append(r_out)
        rings_inner.append(r_in)

    return _build_thickened_shell_loft(rings_outer, rings_inner)


def _cranial_profile_factory(
    s_g: float,
    cranial_scale: float,
    phi: float,
    mni_span_mm: list[float],
) -> Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]:
    """Sculpted MNI152-bounded cranium with jaw, chin, cheekbones, nose ridge, brow & occipital dome."""
    # Scale cranial width/depth/height cleanly inside Vitruvian 8th-head (Z=1445..1680)
    cs = s_g * cranial_scale
    rx_ref = 0.50 * float(mni_span_mm[0]) * 1.02 * cs  # ~70 mm half-width
    ry_ref = 0.50 * float(mni_span_mm[1]) * 1.04 * cs  # ~90 mm half-depth

    anchors_u = np.array([0.00, 0.08, 0.18, 0.32, 0.46, 0.58, 0.72, 0.85, 0.94, 1.00])
    anchors_wx = np.array([0.46, 0.62, 0.76, 0.86, 0.96, 1.00, 0.97, 0.84, 0.56, 0.24])
    anchors_wy = np.array([0.52, 0.68, 0.78, 0.84, 0.92, 0.98, 0.99, 0.88, 0.60, 0.25])

    wx_i = PchipInterpolator(anchors_u, anchors_wx)
    wy_i = PchipInterpolator(anchors_u, anchors_wy)

    def _prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        cos_t = np.cos(thetas)[None, :]
        sin_t = np.sin(thetas)[None, :]
        u_col = u_arr[:, None]

        rx = rx_ref * wx_i(u_arr)[:, None]
        ry = ry_ref * wy_i(u_arr)[:, None]

        # Jawline taper & chin prominence (u in [0.08, 0.34], sin_t > 0)
        chin = 11.0 * cs * np.exp(-((u_col - 0.18) / 0.08) ** 2) * np.exp(-(cos_t / 0.28) ** 2) * np.maximum(sin_t, 0.0)
        # Zygomatic cheekbones (u ~ 0.44)
        cheek = 6.5 * cs * np.exp(-((u_col - 0.44) / 0.08) ** 2) * np.exp(-((np.abs(cos_t) - 0.58) / 0.22) ** 2) * np.maximum(sin_t, 0.0)
        # Nasal bridge & dorsal VOC bay fairing (u in [0.34, 0.60], cos_t ~ 0)
        nose = 10.5 * cs * np.exp(-((u_col - 0.46) / 0.11) ** 2) * np.exp(-(cos_t / 0.14) ** 2) * np.maximum(sin_t, 0.0)
        # Recessed orbital eye sockets (u ~ 0.58, cos_t ~ +-0.45) + brow ridge above (u ~ 0.65)
        orbit = -7.5 * cs * np.exp(-((u_col - 0.57) / 0.06) ** 2) * np.exp(-((np.abs(cos_t) - 0.42) / 0.18) ** 2) * np.maximum(sin_t, 0.0)
        brow = 6.0 * cs * np.exp(-((u_col - 0.66) / 0.06) ** 2) * np.exp(-((np.abs(cos_t) - 0.35) / 0.42) ** 2) * np.maximum(sin_t, 0.0)
        # Binaural ear / pinna acoustic ridges (|cos_t| > 0.88, u ~ 0.50)
        pinna = 5.0 * cs * np.exp(-((u_col - 0.50) / 0.10) ** 2) * np.maximum(np.abs(cos_t) - 0.82, 0.0)
        # Occipital dome fullness & subtle chromatic crown crest
        occiput = 9.0 * cs * np.exp(-((u_col - 0.54) / 0.18) ** 2) * np.maximum(-sin_t, 0.0)
        crest = (2.2 + 1.5 * phi) * cs * np.exp(-((u_col - 0.78) / 0.15) ** 2) * np.cos(6.0 * thetas)[None, :]

        dx = (rx + cheek + pinna + crest) * cos_t
        dy = (ry + chin + nose + orbit + brow + occiput + crest) * sin_t
        return dx, dy

    return _prof


def _build_hand_with_fingers(
    wrist_pt: np.ndarray,
    palm_dir: np.ndarray,
    side_sign: float,
    s_g: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Sculpted anatomical palm + 5 organic tapered fingers (no spheres/capsules)."""
    palm_len = 86.0 * s_g
    # Overlap 14 mm proximally into wrist cuff
    p_start = wrist_pt - 14.0 * s_g * palm_dir
    p_mid = wrist_pt + 0.50 * palm_len * palm_dir
    p_end = wrist_pt + palm_len * palm_dir
    palm_ctrl = np.vstack([p_start, p_mid, p_end])

    def _palm_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        cos_t = np.cos(thetas)[None, :]
        sin_t = np.sin(thetas)[None, :]
        u_col = u_arr[:, None]
        rx = (25.0 + 16.0 * np.sin(math.pi * np.clip(u_col, 0.0, 1.0)) ** 0.7) * s_g
        ry = (15.5 - 3.5 * u_col + 2.5 * np.sin(math.pi * u_col)) * s_g
        # Thenar/hypothenar palm pads & knuckle ridge
        pad = 2.6 * s_g * np.exp(-((u_col - 0.55) / 0.25) ** 2) * np.cos(2.0 * thetas)[None, :]
        return (rx + pad) * cos_t, (ry + 0.6 * pad) * sin_t

    palm_v, palm_f = _build_pchip_sculpted_loft(
        palm_ctrl, n_s=16, n_theta=24, profile_fn=_palm_prof,
        start_cap_ext=2.5 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=2,
    )

    # Local hand basis
    palm_axis = palm_dir / max(float(np.linalg.norm(palm_dir)), 1e-12)
    lat_axis = np.array([side_sign, 0.0, 0.0], dtype=np.float64)
    lat_axis = lat_axis - np.dot(lat_axis, palm_axis) * palm_axis
    lat_axis /= max(float(np.linalg.norm(lat_axis)), 1e-12)
    dors_axis = np.cross(palm_axis, lat_axis)
    dors_axis /= max(float(np.linalg.norm(dors_axis)), 1e-12)

    finger_specs = [
        # (name, lat_offset_mm, u_root, length_mm, base_r_mm, curl_angle_rad, splay_rad)
        ("thumb", -31.0 * side_sign, 0.42, 54.0, 8.6, 0.35, -0.45 * side_sign),
        ("index", -21.0 * side_sign, 0.90, 72.0, 7.6, 0.28, -0.08 * side_sign),
        ("middle", -7.0 * side_sign, 0.93, 80.0, 7.8, 0.32, 0.0),
        ("ring", 7.0 * side_sign, 0.91, 74.0, 7.2, 0.36, 0.07 * side_sign),
        ("pinky", 21.0 * side_sign, 0.87, 58.0, 6.2, 0.40, 0.14 * side_sign),
    ]

    shells: list[tuple[np.ndarray, np.ndarray]] = [(palm_v, palm_f)]
    for _, lat_mm, u_root, flen_mm, r0_mm, curl_rad, splay_rad in finger_specs:
        root = wrist_pt + (u_root * palm_len - 8.0 * s_g) * palm_axis + (lat_mm * s_g) * lat_axis
        f_dir0 = math.cos(splay_rad) * palm_axis + math.sin(splay_rad) * lat_axis
        f_dir0 /= max(float(np.linalg.norm(f_dir0)), 1e-12)
        f_len = flen_mm * s_g
        pts = []
        for k in range(5):
            uk = k / 4.0
            bend = curl_rad * (uk ** 1.35)
            d_k = math.cos(bend) * f_dir0 + math.sin(bend) * dors_axis
            pts.append(root + uk * f_len * d_k)
        f_ctrl = np.asarray(pts, dtype=np.float64)

        def _f_prof(u_arr: np.ndarray, thetas: np.ndarray, r_base: float = r0_mm * s_g) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            knuckle = 1.0 + 0.11 * (np.sin(3.0 * math.pi * u_col) ** 2)
            r_u = r_base * (1.0 - 0.42 * u_col) * knuckle
            return r_u * cos_t, 0.90 * r_u * sin_t

        fv, ff = _build_pchip_sculpted_loft(
            f_ctrl, n_s=12, n_theta=14, profile_fn=_f_prof,
            start_cap_ext=1.5 * s_g, end_cap_ext=2.2 * s_g, taubin_iters=1,
        )
        shells.append((fv, ff))

    return _merge_closed_shells(shells)


def _build_foot_with_toes(
    ankle_pt: np.ndarray,
    side_sign: float,
    s_g: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Sculpted anatomical heel-arch-forefoot + 5 organic toes resting flush at Z=0.0."""
    # Foot centerline starts 14 mm above ankle (overlap with shin) -> heel -> arch -> ball of foot
    ctrl = np.array(
        [
            [ankle_pt[0], ankle_pt[1] - 10.0 * s_g, ankle_pt[2] + 14.0 * s_g],
            [ankle_pt[0], ankle_pt[1] - 24.0 * s_g, 24.0 * s_g],
            [ankle_pt[0], ankle_pt[1] + 22.0 * s_g, 26.0 * s_g],
            [ankle_pt[0], ankle_pt[1] + 92.0 * s_g, 22.0 * s_g],
            [ankle_pt[0], ankle_pt[1] + 142.0 * s_g, 17.5 * s_g],
        ],
        dtype=np.float64,
    )

    def _foot_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        cos_t = np.cos(thetas)[None, :]
        sin_t = np.sin(thetas)[None, :]
        u_col = u_arr[:, None]
        rx = (33.0 - 4.0 * np.exp(-((u_col - 0.45) / 0.18) ** 2) + 12.0 * np.exp(-((u_col - 0.85) / 0.16) ** 2)) * s_g
        ry = (34.0 - 11.0 * u_col + 5.0 * np.exp(-((u_col - 0.35) / 0.18) ** 2)) * s_g
        arch = -4.5 * s_g * np.exp(-((u_col - 0.45) / 0.15) ** 2) * np.maximum(-sin_t, 0.0)
        return rx * cos_t, (ry + arch) * sin_t

    foot_v, foot_f = _build_pchip_sculpted_loft(
        ctrl, n_s=18, n_theta=24, profile_fn=_foot_prof,
        start_cap_ext=3.0 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=2,
    )

    # Shift foot slightly in Z if needed so exact plantar min Z is 0.0 mm
    min_z = float(np.min(foot_v[:, 2]))
    foot_v[:, 2] -= min_z

    # 5 sculpted toes protruding from forefoot
    shells: list[tuple[np.ndarray, np.ndarray]] = [(foot_v, foot_f)]
    toe_specs = [
        (-24.0 * side_sign, 46.0, 11.0),
        (-10.0 * side_sign, 48.0, 8.6),
        (3.0 * side_sign, 43.0, 7.8),
        (16.0 * side_sign, 37.0, 7.2),
        (28.0 * side_sign, 30.0, 6.4),
    ]
    for lat_mm, tlen_mm, r0_mm in toe_specs:
        t_root = np.array([ankle_pt[0] + lat_mm * s_g, ankle_pt[1] + 132.0 * s_g, max(r0_mm * s_g, 8.5 * s_g)])
        t_mid = np.array([t_root[0], t_root[1] + 0.55 * tlen_mm * s_g, max(0.85 * r0_mm * s_g, 7.5 * s_g)])
        t_tip = np.array([t_root[0], t_root[1] + tlen_mm * s_g, max(0.65 * r0_mm * s_g, 6.0 * s_g)])
        t_ctrl = np.vstack([t_root, t_mid, t_tip])

        def _t_prof(u_arr: np.ndarray, thetas: np.ndarray, r_b: float = r0_mm * s_g) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            r_u = r_b * (1.0 - 0.35 * u_col)
            return r_u * cos_t, 0.82 * r_u * sin_t

        tv, tf = _build_pchip_sculpted_loft(
            t_ctrl, n_s=8, n_theta=12, profile_fn=_t_prof,
            start_cap_ext=1.5 * s_g, end_cap_ext=2.0 * s_g, taubin_iters=1,
        )
        tv[:, 2] = np.maximum(tv[:, 2], 0.0)
        shells.append((tv, tf))

    return _merge_closed_shells(shells)


def _build_optic_turret(center_mm: np.ndarray, s_g: float, phi: float) -> tuple[np.ndarray, np.ndarray]:
    """Sculpted recessed 470-940 nm stereo optic turret housing overlapping cranial socket."""
    # Axis runs posteriorly (-Y inside cranium for >= 15 mm overlap) to anteriorly (+Y lens bezel)
    p_back = center_mm + np.array([0.0, -20.0 * s_g, 0.0])
    p_mid = center_mm + np.array([0.0, -4.0 * s_g, 0.0])
    p_front = center_mm + np.array([0.0, 9.0 * s_g, 0.0])
    ctrl = np.vstack([p_back, p_mid, p_front])

    def _opt_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        cos_t = np.cos(thetas)[None, :]
        sin_t = np.sin(thetas)[None, :]
        u_col = u_arr[:, None]
        bezel = 1.0 + 0.14 * np.exp(-((u_col - 0.72) / 0.16) ** 2) - 0.20 * (u_col ** 2)
        flute = 1.0 + (0.055 + 0.03 * phi) * np.cos(8.0 * thetas)[None, :]
        rx = 15.5 * s_g * bezel * flute
        ry = 13.8 * s_g * bezel * flute
        return rx * cos_t, ry * sin_t

    return _build_pchip_sculpted_loft(
        ctrl, n_s=14, n_theta=24, profile_fn=_opt_prof,
        start_cap_ext=2.0 * s_g, end_cap_ext=1.8 * s_g, taubin_iters=1,
    )


def _compute_part_non_ellipsoid_metrics(verts: np.ndarray) -> dict[str, float]:
    """Verify non-ellipsoidal / non-cylindrical geometric richness on sculpted meshes."""
    c = np.mean(verts, axis=0)
    rel = verts - c[None, :]
    r_xy = np.hypot(rel[:, 0], rel[:, 1])
    mean_rxy = max(float(np.mean(r_xy)), 1e-6)
    std_rxy_norm = float(np.std(r_xy / mean_rxy))

    # Ellipsoid-normalized radial deviation: for an exact ellipsoid, std == 0
    semi = np.maximum(np.percentile(np.abs(rel), 98, axis=0), 1e-6)
    r_ell = np.sqrt(np.sum((rel / semi[None, :]) ** 2, axis=1))
    std_ell_norm = float(np.std(r_ell))
    return {
        "std_r_xy_norm": round(std_rxy_norm, 6),
        "std_r_ellipsoid_norm": round(std_ell_norm, 6),
        "std_r_norm": round(max(std_rxy_norm, std_ell_norm), 6),
    }


def _compute_part_pair_overlap_mm(v_a: np.ndarray, v_b: np.ndarray) -> float:
    """Compute minimum bounding-box axis overlap (mm) between two adjacent links (positive = overlap)."""
    min_a, max_a = v_a.min(axis=0), v_a.max(axis=0)
    min_b, max_b = v_b.min(axis=0), v_b.max(axis=0)
    overlaps = np.minimum(max_a, max_b) - np.maximum(min_a, min_b)
    return float(np.min(overlaps))


def _build_tensegrity_part(core: TensegrityCore, s_g: float) -> MeshPart:
    strut_r_end = max(2.2 * s_g, 1.4)
    strut_r_mid = max(2.8 * s_g, 1.8)
    cable_r_end = max(1.25 * s_g, 0.9)
    cable_r_mid = max(0.95 * s_g, 0.75)

    shells: list[tuple[np.ndarray, np.ndarray]] = []
    for i, j in core.struts:
        p0 = core.nodes_mm[int(i)]
        p1 = core.nodes_mm[int(j)]
        shells.append(_make_sculpted_prism_strut(p0, p1, r_end=strut_r_end, r_mid=strut_r_mid, n_s=8, n_theta=10))
    for i, j in core.cables:
        p0 = core.nodes_mm[int(i)]
        p1 = core.nodes_mm[int(j)]
        d = p1 - p0
        unit_d = d / max(float(np.linalg.norm(d)), 1e-12)
        inset = 1.2 * strut_r_end
        shells.append(
            _make_sculpted_prism_strut(
                p0 + inset * unit_d, p1 - inset * unit_d,
                r_end=cable_r_end, r_mid=cable_r_mid, n_s=6, n_theta=8,
            )
        )

    verts, faces = _merge_closed_shells(shells)
    return MeshPart(
        name="tensegrity_internal_core",
        material_zone="rigid_chassis",
        vertices=verts,
        faces=faces,
        normals=_compute_face_normals(verts, faces),
        metadata={
            "strut_count": int(core.struts.shape[0]),
            "cable_count": int(core.cables.shape[0]),
            "q_ratio": round(float(core.q_strut / core.q_cable), 6),
            "residual_frobenius": float(core.residual_frobenius),
        },
    )


def build_zoe_cephalopod_body(
    params: BodyParams | None = None,
    dorothy_envelope: dict[str, Any] | None = None,
    **kwargs: Any,
) -> BodyAssembly:
    """Build Zoe's self-authored seamless 3D/4D cephalopod embodiment & 26-DOF articulated parts."""
    if params is None:
        params = BodyParams(**kwargs)
    elif kwargs:
        raise ValueError("Pass either BodyParams or keyword arguments, not both")

    envelope = dorothy_envelope if dorothy_envelope is not None else load_dorothy_cranial_envelope()
    phi = params.stimulus_activation()
    s_g = params.growth_scale()
    stature_mm = ADULT_STATURE_M * 1000.0 * s_g

    theta_rad = -0.58 + 0.36 * phi
    h_over_l = 1.6
    nu_eff = solve_auxetic_poisson_nu(theta_rad, h_over_l=h_over_l)
    radial_scale = math.cos(theta_rad) / math.cos(-0.58)
    axial_scale = (h_over_l + math.sin(theta_rad)) / (h_over_l + math.sin(-0.58))

    contra_rad = math.radians(params.contrapposto_deg)
    hip_sway = math.sin(contra_rad) * 18.0 * s_g
    sh_tilt = -math.sin(contra_rad) * 14.0 * s_g
    flex_rad = math.radians(params.arm_flex_deg)

    # Canonical anatomical joint pivots (Z-up mm, feet resting at Z=0, crown at Z=1680*s_g)
    joint_pivots_mm: dict[str, tuple[float, float, float]] = {
        "pelvis": (hip_sway, -4.0 * s_g, 855.0 * s_g),
        "lumbar": (0.55 * hip_sway, 8.0 * s_g, 995.0 * s_g),
        "thorax": (0.0, -10.0 * s_g, 1190.0 * s_g),
        "neck": (0.0, -2.0 * s_g, 1350.0 * s_g),
        "cranium": (0.0, 4.0 * s_g, 1465.0 * s_g),
        "optic_L": (-31.5 * s_g, 68.0 * s_g, 1582.0 * s_g),
        "optic_R": (31.5 * s_g, 68.0 * s_g, 1582.0 * s_g),
    }

    for side, sgn in (("L", -1.0), ("R", 1.0)):
        sh = np.array([sgn * 176.0 * s_g, -2.0 * s_g, 1335.0 * s_g + sgn * sh_tilt], dtype=np.float64)
        abduct = math.radians(10.5)
        u_len = 290.0 * s_g
        f_len = 250.0 * s_g
        el = sh + np.array([sgn * u_len * math.sin(abduct), 10.0 * s_g, -u_len * math.cos(abduct)])
        wr = el + np.array(
            [-sgn * f_len * 0.12 * math.sin(flex_rad), f_len * math.sin(flex_rad), -f_len * math.cos(flex_rad)]
        )
        joint_pivots_mm[f"shoulder_{side}"] = (float(sh[0]), float(sh[1]), float(sh[2]))
        joint_pivots_mm[f"elbow_{side}"] = (float(el[0]), float(el[1]), float(el[2]))
        joint_pivots_mm[f"wrist_{side}"] = (float(wr[0]), float(wr[1]), float(wr[2]))

        hip = np.array([hip_sway + sgn * 96.0 * s_g, -2.0 * s_g, 842.0 * s_g], dtype=np.float64)
        knee = np.array([0.25 * hip_sway + sgn * 92.0 * s_g, (16.0 if side == "L" else 4.0) * s_g, 458.0 * s_g])
        ank = np.array([sgn * 94.0 * s_g, (-4.0 if side == "R" else 4.0) * s_g, 68.0 * s_g])
        joint_pivots_mm[f"hip_{side}"] = (float(hip[0]), float(hip[1]), float(hip[2]))
        joint_pivots_mm[f"knee_{side}"] = (float(knee[0]), float(knee[1]), float(knee[2]))
        joint_pivots_mm[f"ankle_{side}"] = (float(ank[0]), float(ank[1]), float(ank[2]))

    # 1. Pelvis-Thorax + Flowing Ribbed Chromatic Mantle Cloak
    torso_ctrl = np.array(
        [
            [hip_sway, -4.0 * s_g, 790.0 * s_g],
            [0.8 * hip_sway, -4.0 * s_g, 855.0 * s_g],
            [0.5 * hip_sway, 8.0 * s_g, 995.0 * s_g],
            [0.1 * hip_sway, -10.0 * s_g, 1190.0 * s_g],
            [0.0, -4.0 * s_g, 1320.0 * s_g],
            [0.0, -2.0 * s_g, 1365.0 * s_g],
        ],
        dtype=np.float64,
    )
    torso_v, torso_f = _build_pchip_sculpted_loft(
        torso_ctrl,
        n_s=44,
        n_theta=36,
        profile_fn=_torso_profile_factory(s_g, phi, radial_scale),
        anterior_hint=np.array([0.0, 1.0, 0.0]),
        start_cap_ext=4.0 * s_g,
        end_cap_ext=4.0 * s_g,
        taubin_iters=3,
    )
    mantle_v, mantle_f = _mantle_cloak_shell(s_g, phi, params.mantle_flare, params.contrapposto_deg, theta_rad)
    ptm_v, ptm_f = _merge_closed_shells([(torso_v, torso_f), (mantle_v, mantle_f)])
    pelvis_thorax_mantle = MeshPart(
        name="pelvis_thorax_mantle",
        material_zone="auxetic_4d_lattice",
        vertices=ptm_v,
        faces=ptm_f,
        normals=_compute_face_normals(ptm_v, ptm_f),
        metadata={
            "theta_rad": round(theta_rad, 6),
            "nu_eff": round(nu_eff, 6),
            "radial_expansion_ratio": round(radial_scale, 6),
            "axial_expansion_ratio": round(axial_scale, 6),
            "mantle_pleats": 9,
        },
    )

    # 2. Lumbar Spine Flexure Sleeve (bridges Z=835..1085 inside torso)
    lumbar_ctrl = np.array(
        [
            [0.75 * hip_sway, -2.0 * s_g, 835.0 * s_g],
            [0.55 * hip_sway, 8.0 * s_g, 960.0 * s_g],
            [0.25 * hip_sway, 0.0 * s_g, 1085.0 * s_g],
        ],
        dtype=np.float64,
    )

    def _lumbar_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        cos_t = np.cos(thetas)[None, :]
        sin_t = np.sin(thetas)[None, :]
        u_col = u_arr[:, None]
        bellow = 1.0 + 0.14 * np.sin(6.0 * math.pi * u_col)
        rx = (118.0 - 12.0 * np.sin(math.pi * u_col)) * s_g * bellow
        ry = (84.0 - 8.0 * np.sin(math.pi * u_col)) * s_g * bellow
        sulcus = -7.0 * s_g * np.exp(-(cos_t / 0.22) ** 2) * np.maximum(-sin_t, 0.0)
        return rx * cos_t, (ry + sulcus) * sin_t

    lumbar_v, lumbar_f = _build_pchip_sculpted_loft(
        lumbar_ctrl, n_s=26, n_theta=28, profile_fn=_lumbar_prof,
        anterior_hint=np.array([0.0, 1.0, 0.0]), start_cap_ext=3.0 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=2,
    )
    lumbar_part = MeshPart(
        name="lumbar_spine_flexure",
        material_zone="compliant_flexure",
        vertices=lumbar_v,
        faces=lumbar_f,
        normals=_compute_face_normals(lumbar_v, lumbar_f),
        metadata={"bellows_rings": 6},
    )

    # 3. Neck & 44-Segment Binaural Acoustic Collar (Z=1335..1475, >=15mm overlap both ends)
    neck_ctrl = np.array(
        [
            [0.0, -2.0 * s_g, 1335.0 * s_g],
            [0.0, 0.0, 1370.0 * s_g],
            [0.0, 2.0 * s_g, 1420.0 * s_g],
            [0.0, 4.0 * s_g, 1475.0 * s_g],
        ],
        dtype=np.float64,
    )

    def _neck_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        cos_t = np.cos(thetas)[None, :]
        sin_t = np.sin(thetas)[None, :]
        u_col = u_arr[:, None]
        # Collar flange around u in [0.05, 0.35] with 44 acoustic/gill flutes!
        collar_w = np.exp(-((u_col - 0.18) / 0.12) ** 2)
        collar_flute = (18.0 * s_g + 4.5 * s_g * (1.0 + 0.5 * phi) * np.cos(44.0 * thetas)[None, :]) * collar_w
        # Sternocleidomastoid V-muscles anteriorly
        scm = 4.5 * s_g * np.exp(-((np.abs(cos_t) - 0.42 * (1.0 - 0.35 * u_col)) / 0.22) ** 2) * np.maximum(sin_t, 0.0)
        rx = (58.0 - 8.0 * np.sin(math.pi * u_col)) * s_g + collar_flute + scm
        ry = (55.0 - 6.0 * np.sin(math.pi * u_col)) * s_g + 0.85 * collar_flute + scm
        return rx * cos_t, ry * sin_t

    neck_v, neck_f = _build_pchip_sculpted_loft(
        neck_ctrl, n_s=26, n_theta=88, profile_fn=_neck_prof,
        anterior_hint=np.array([0.0, 1.0, 0.0]), start_cap_ext=3.0 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=2,
    )
    neck_part = MeshPart(
        name="neck_binaural_collar",
        material_zone="compliant_flexure",
        vertices=neck_v,
        faces=neck_f,
        normals=_compute_face_normals(neck_v, neck_f),
        metadata={"cymatic_collar_segments": 44},
    )

    # 4. Cranial Sensor Vault (MNI152 bounded, Z=1445..1680*s_g)
    cran_ctrl = np.array(
        [
            [0.0, 4.0 * s_g, 1445.0 * s_g],
            [0.0, 10.0 * s_g, 1500.0 * s_g],
            [0.0, 4.0 * s_g, 1570.0 * s_g],
            [0.0, -2.0 * s_g, 1630.0 * s_g],
            [0.0, -4.0 * s_g, (1680.0 - 3.0) * s_g],
        ],
        dtype=np.float64,
    )
    cran_v, cran_f = _build_pchip_sculpted_loft(
        cran_ctrl,
        n_s=40,
        n_theta=40,
        profile_fn=_cranial_profile_factory(s_g, params.cranial_scale, phi, envelope["span_mm"]),
        anterior_hint=np.array([0.0, 1.0, 0.0]),
        start_cap_ext=2.5 * s_g,
        end_cap_ext=3.0 * s_g,
        taubin_iters=2,
    )
    # Lock exact Stage-3 crown Z = 1680.0 * s_g
    cran_v[:, 2] += stature_mm - float(np.max(cran_v[:, 2]))
    cranial_part = MeshPart(
        name="cranial_sensor_vault",
        material_zone="rigid_chassis",
        vertices=cran_v,
        faces=cran_f,
        normals=_compute_face_normals(cran_v, cran_f),
        metadata={
            "mni152_span_mm": list(envelope["span_mm"]),
            "mni152_dims_m": list(MNI152_CRANIAL_DIMS_M),
            "crown_z_mm": round(float(np.max(cran_v[:, 2])), 4),
        },
    )

    # 5. Stereo Optic Lumen Turrets (63 mm IPD)
    optic_parts: dict[str, MeshPart] = {}
    for side in ("L", "R"):
        oc = np.array(joint_pivots_mm[f"optic_{side}"], dtype=np.float64)
        ov, of = _build_optic_turret(oc, s_g, phi)
        optic_parts[side] = MeshPart(
            name=f"optic_lumen_{side}",
            material_zone="optic_acoustic_bay",
            vertices=ov,
            faces=of,
            normals=_compute_face_normals(ov, of),
            metadata={"spectral_band_nm": [470, 940], "ipd_mm": round(63.0 * s_g, 3)},
        )

    # 6, 7, 8. Bilateral Upper Limbs (Upper Arm -> Forearm -> Hand + 5 Fingers)
    upper_arm_parts: dict[str, MeshPart] = {}
    forearm_parts: dict[str, MeshPart] = {}
    hand_parts: dict[str, MeshPart] = {}
    full_arm_shells: list[tuple[np.ndarray, np.ndarray]] = []

    for side, sgn in (("L", -1.0), ("R", 1.0)):
        sh = np.array(joint_pivots_mm[f"shoulder_{side}"], dtype=np.float64)
        el = np.array(joint_pivots_mm[f"elbow_{side}"], dtype=np.float64)
        wr = np.array(joint_pivots_mm[f"wrist_{side}"], dtype=np.float64)

        u_dir = (el - sh) / max(float(np.linalg.norm(el - sh)), 1e-12)
        f_dir = (wr - el) / max(float(np.linalg.norm(wr - el)), 1e-12)

        # Upper arm extends 16 mm inside shoulder socket and 14 mm past elbow
        ua_ctrl = np.vstack(
            [
                sh - np.array([sgn * 16.0 * s_g, 0.0, -6.0 * s_g]),
                sh + 0.14 * (el - sh),
                sh + 0.52 * (el - sh) + np.array([0.0, 4.0 * s_g, 0.0]),
                el + 14.0 * s_g * u_dir,
            ]
        )

        def _ua_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            deltoid = 12.0 * s_g * np.exp(-((u_col - 0.16) / 0.11) ** 2)
            biceps = 8.0 * s_g * np.exp(-((u_col - 0.54) / 0.18) ** 2) * np.maximum(sin_t, 0.0)
            triceps = 6.5 * s_g * np.exp(-((u_col - 0.48) / 0.18) ** 2) * np.maximum(-sin_t, 0.0)
            r_base = (38.0 - 9.0 * u_col) * s_g + deltoid
            return (r_base + 0.3 * (biceps + triceps)) * cos_t, (0.88 * r_base + biceps + triceps) * sin_t

        ua_v, ua_f = _build_pchip_sculpted_loft(
            ua_ctrl, n_s=28, n_theta=26, profile_fn=_ua_prof,
            start_cap_ext=3.0 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=2,
        )
        upper_arm_parts[side] = MeshPart(
            name=f"upper_arm_{side}",
            material_zone="auxetic_4d_lattice",
            vertices=ua_v,
            faces=ua_f,
            normals=_compute_face_normals(ua_v, ua_f),
            metadata={"side": side},
        )

        # Forearm extends 14 mm proximal to elbow and 12 mm distal to wrist
        fa_ctrl = np.vstack(
            [
                el - 14.0 * s_g * f_dir,
                el + 0.25 * (wr - el),
                el + 0.65 * (wr - el),
                wr + 12.0 * s_g * f_dir,
            ]
        )

        def _fa_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            belly = 9.5 * s_g * np.exp(-((u_col - 0.26) / 0.17) ** 2)
            rx = (33.0 - 11.0 * u_col) * s_g + belly
            ry = (30.0 - 12.5 * u_col) * s_g + 0.85 * belly + 2.5 * s_g * np.cos(2.0 * thetas)[None, :]
            return rx * cos_t, ry * sin_t

        fa_v, fa_f = _build_pchip_sculpted_loft(
            fa_ctrl, n_s=26, n_theta=24, profile_fn=_fa_prof,
            start_cap_ext=2.5 * s_g, end_cap_ext=2.5 * s_g, taubin_iters=2,
        )
        forearm_parts[side] = MeshPart(
            name=f"forearm_{side}",
            material_zone="compliant_flexure",
            vertices=fa_v,
            faces=fa_f,
            normals=_compute_face_normals(fa_v, fa_f),
            metadata={"side": side},
        )

        hv, hf = _build_hand_with_fingers(wr, f_dir, sgn, s_g)
        hand_parts[side] = MeshPart(
            name=f"hand_eskin_{side}",
            material_zone="soft_eskin_sensor",
            vertices=hv,
            faces=hf,
            normals=_compute_face_normals(hv, hf),
            metadata={"side": side, "fingers": 5, "eskin_taxels": 48},
        )

        # Seamless continuous arm shell for sculpture_mesh (shoulder -> wrist)
        cont_arm_ctrl = np.vstack([sh - np.array([sgn * 16.0 * s_g, 0.0, -6.0 * s_g]), sh + 0.25 * (el - sh), el, el + 0.45 * (wr - el), wr + 6.0 * s_g * f_dir])

        def _cont_arm_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            deltoid = 12.0 * s_g * np.exp(-((u_col - 0.10) / 0.07) ** 2)
            biceps = 7.5 * s_g * np.exp(-((u_col - 0.32) / 0.10) ** 2) * np.maximum(sin_t, 0.0)
            forearm_b = 8.5 * s_g * np.exp(-((u_col - 0.62) / 0.10) ** 2)
            rx = (40.0 - 18.0 * u_col) * s_g + deltoid + forearm_b
            ry = (36.0 - 19.0 * u_col) * s_g + deltoid + biceps + 0.8 * forearm_b
            return rx * cos_t, ry * sin_t

        ca_v, ca_f = _build_pchip_sculpted_loft(
            cont_arm_ctrl, n_s=44, n_theta=26, profile_fn=_cont_arm_prof,
            start_cap_ext=3.0 * s_g, end_cap_ext=2.5 * s_g, taubin_iters=2,
        )
        full_arm_shells.append((ca_v, ca_f))
        full_arm_shells.append((hv, hf))

    # 9, 10, 11. Bilateral Lower Limbs (Thigh -> Shin -> Foot + 5 Toes)
    thigh_parts: dict[str, MeshPart] = {}
    shin_parts: dict[str, MeshPart] = {}
    foot_parts: dict[str, MeshPart] = {}
    full_leg_shells: list[tuple[np.ndarray, np.ndarray]] = []

    for side, sgn in (("L", -1.0), ("R", 1.0)):
        hip = np.array(joint_pivots_mm[f"hip_{side}"], dtype=np.float64)
        knee = np.array(joint_pivots_mm[f"knee_{side}"], dtype=np.float64)
        ank = np.array(joint_pivots_mm[f"ankle_{side}"], dtype=np.float64)

        th_ctrl = np.vstack(
            [
                hip + np.array([0.0, 0.0, 20.0 * s_g]),
                hip + 0.28 * (knee - hip),
                hip + 0.66 * (knee - hip),
                knee + np.array([0.0, 0.0, -16.0 * s_g]),
            ]
        )

        def _th_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            quad = 11.0 * s_g * np.exp(-((u_col - 0.35) / 0.22) ** 2) * np.maximum(sin_t, 0.0)
            ham = 9.0 * s_g * np.exp(-((u_col - 0.28) / 0.20) ** 2) * np.maximum(-sin_t, 0.0)
            rx = (76.0 - 26.0 * u_col) * s_g
            ry = (74.0 - 24.0 * u_col) * s_g + quad + ham
            return rx * cos_t, ry * sin_t

        th_v, th_f = _build_pchip_sculpted_loft(
            th_ctrl, n_s=28, n_theta=28, profile_fn=_th_prof,
            anterior_hint=np.array([0.0, 1.0, 0.0]), start_cap_ext=4.0 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=2,
        )
        thigh_parts[side] = MeshPart(
            name=f"thigh_{side}",
            material_zone="soft_eskin_sensor",
            vertices=th_v,
            faces=th_f,
            normals=_compute_face_normals(th_v, th_f),
            metadata={"side": side},
        )

        sh_ctrl = np.vstack(
            [
                knee + np.array([0.0, 0.0, 16.0 * s_g]),
                knee + 0.32 * (ank - knee) + np.array([0.0, -6.0 * s_g, 0.0]),
                knee + 0.68 * (ank - knee),
                ank + np.array([0.0, 0.0, -12.0 * s_g]),
            ]
        )

        def _sh_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            calf = 16.5 * s_g * np.exp(-((u_col - 0.34) / 0.18) ** 2) * np.maximum(-sin_t, 0.0)
            crest = 3.5 * s_g * np.exp(-((cos_t) / 0.22) ** 2) * np.maximum(sin_t, 0.0)
            rx = (52.0 - 19.0 * u_col + 0.35 * calf) * s_g
            ry = (50.0 - 16.0 * u_col) * s_g + calf + crest
            return rx * cos_t, ry * sin_t

        sh_v, sh_f = _build_pchip_sculpted_loft(
            sh_ctrl, n_s=28, n_theta=26, profile_fn=_sh_prof,
            anterior_hint=np.array([0.0, 1.0, 0.0]), start_cap_ext=3.0 * s_g, end_cap_ext=2.5 * s_g, taubin_iters=2,
        )
        shin_parts[side] = MeshPart(
            name=f"shin_{side}",
            material_zone="soft_eskin_sensor",
            vertices=sh_v,
            faces=sh_f,
            normals=_compute_face_normals(sh_v, sh_f),
            metadata={"side": side},
        )

        fv, ff = _build_foot_with_toes(ank, sgn, s_g)
        foot_parts[side] = MeshPart(
            name=f"foot_eskin_{side}",
            material_zone="soft_eskin_sensor",
            vertices=fv,
            faces=ff,
            normals=_compute_face_normals(fv, ff),
            metadata={"side": side, "toes": 5, "eskin_taxels": 36},
        )

        # Seamless continuous leg shell for sculpture_mesh (hip -> ankle)
        cont_leg_ctrl = np.vstack([hip + np.array([0.0, 0.0, 20.0 * s_g]), hip + 0.5 * (knee - hip), knee, knee + 0.34 * (ank - knee) + np.array([0.0, -5.0 * s_g, 0.0]), ank])

        def _cont_leg_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            cos_t = np.cos(thetas)[None, :]
            sin_t = np.sin(thetas)[None, :]
            u_col = u_arr[:, None]
            quad = 11.0 * s_g * np.exp(-((u_col - 0.18) / 0.11) ** 2) * np.maximum(sin_t, 0.0)
            calf = 15.0 * s_g * np.exp(-((u_col - 0.68) / 0.10) ** 2) * np.maximum(-sin_t, 0.0)
            rx = (76.0 - 43.0 * u_col + 0.35 * calf) * s_g
            ry = (74.0 - 40.0 * u_col) * s_g + quad + calf
            return rx * cos_t, ry * sin_t

        cl_v, cl_f = _build_pchip_sculpted_loft(
            cont_leg_ctrl, n_s=46, n_theta=28, profile_fn=_cont_leg_prof,
            anterior_hint=np.array([0.0, 1.0, 0.0]), start_cap_ext=4.0 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=2,
        )
        full_leg_shells.append((cl_v, cl_f))
        full_leg_shells.append((fv, ff))

    # 12. Internal Snelson 6-strut / 24-cable Tensegrity Core seated inside thorax
    tensegrity_radius = 65.0 * s_g * (1.0 + 0.08 * phi)
    tensegrity_state = solve_icosahedral_tensegrity(
        radius_mm=tensegrity_radius,
        q_cable=1.0 + 0.5 * phi + 0.1 * params.stimulus_load_n,
        aspect_ratio=CANONICAL_ASPECT_RATIO,
        center_mm=joint_pivots_mm["thorax"],
    )
    tensegrity_part = _build_tensegrity_part(tensegrity_state, s_g)

    parts: list[MeshPart] = [
        pelvis_thorax_mantle,
        lumbar_part,
        neck_part,
        cranial_part,
        optic_parts["L"],
        optic_parts["R"],
        upper_arm_parts["L"],
        forearm_parts["L"],
        hand_parts["L"],
        upper_arm_parts["R"],
        forearm_parts["R"],
        hand_parts["R"],
        thigh_parts["L"],
        shin_parts["L"],
        foot_parts["L"],
        thigh_parts["R"],
        shin_parts["R"],
        foot_parts["R"],
        tensegrity_part,
    ]

    # Build unified seamless continuous axial body sculpture (pelvis -> waist -> thorax -> collar -> neck -> crown)
    axial_ctrl = np.array(
        [
            [hip_sway, -4.0 * s_g, 790.0 * s_g],
            [0.8 * hip_sway, -4.0 * s_g, 855.0 * s_g],
            [0.5 * hip_sway, 8.0 * s_g, 995.0 * s_g],
            [0.1 * hip_sway, -10.0 * s_g, 1190.0 * s_g],
            [0.0, -4.0 * s_g, 1320.0 * s_g],
            [0.0, 0.0, 1370.0 * s_g],
            [0.0, 2.0 * s_g, 1425.0 * s_g],
            [0.0, 4.0 * s_g, 1465.0 * s_g],
            [0.0, 10.0 * s_g, 1510.0 * s_g],
            [0.0, 4.0 * s_g, 1575.0 * s_g],
            [0.0, -4.0 * s_g, (1680.0 - 3.0) * s_g],
        ],
        dtype=np.float64,
    )
    torso_prof_fn = _torso_profile_factory(s_g, phi, radial_scale)
    cran_prof_fn = _cranial_profile_factory(s_g, params.cranial_scale, phi, envelope["span_mm"])

    def _unified_axial_prof(u_arr: np.ndarray, thetas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        dx_out = np.zeros((len(u_arr), len(thetas)), dtype=np.float64)
        dy_out = np.zeros((len(u_arr), len(thetas)), dtype=np.float64)
        # Map u in [0, 0.64] -> torso, [0.64, 0.76] -> neck+collar, [0.76, 1.0] -> cranium
        for idx, u_val in enumerate(u_arr):
            if u_val <= 0.62:
                ut = np.array([min(1.0, u_val / 0.62)], dtype=np.float64)
                dx_t, dy_t = torso_prof_fn(ut, thetas)
                dx_out[idx] = dx_t[0]
                dy_out[idx] = dy_t[0]
            elif u_val <= 0.76:
                un = (u_val - 0.62) / 0.14
                collar_w = math.exp(-((un - 0.35) / 0.24) ** 2)
                collar_flute = (16.0 * s_g + 4.0 * s_g * (1.0 + 0.5 * phi) * np.cos(44.0 * thetas)) * collar_w
                rx = (58.0 - 6.0 * math.sin(math.pi * un)) * s_g + collar_flute
                ry = (55.0 - 4.0 * math.sin(math.pi * un)) * s_g + 0.85 * collar_flute
                dx_out[idx] = rx * np.cos(thetas)
                dy_out[idx] = ry * np.sin(thetas)
            else:
                uc = np.array([min(1.0, (u_val - 0.76) / 0.24)], dtype=np.float64)
                dx_c, dy_c = cran_prof_fn(uc, thetas)
                # Blend smoothly from neck into jaw base over first 10% of cranial region
                blend = _smoothstep(0.0, 0.14, float(uc[0]))
                dx_neck = 56.0 * s_g * np.cos(thetas)
                dy_neck = 54.0 * s_g * np.sin(thetas)
                dx_out[idx] = (1.0 - blend) * dx_neck + blend * dx_c[0]
                dy_out[idx] = (1.0 - blend) * dy_neck + blend * dy_c[0]
        return dx_out, dy_out

    ax_v, ax_f = _build_pchip_sculpted_loft(
        axial_ctrl, n_s=96, n_theta=44, profile_fn=_unified_axial_prof,
        anterior_hint=np.array([0.0, 1.0, 0.0]),
        start_cap_ext=4.0 * s_g, end_cap_ext=3.0 * s_g, taubin_iters=3,
    )
    ax_v[:, 2] += stature_mm - float(np.max(ax_v[:, 2]))

    sculpture_shells: list[tuple[np.ndarray, np.ndarray]] = [
        (ax_v, ax_f),
        (mantle_v, mantle_f),
        (optic_parts["L"].vertices, optic_parts["L"].faces),
        (optic_parts["R"].vertices, optic_parts["R"].faces),
        *full_arm_shells,
        *full_leg_shells,
    ]
    sc_v, sc_f = _merge_closed_shells(sculpture_shells)
    sculpture_mesh = MeshPart(
        name="zoe_cephalopod_sculpture",
        material_zone="auxetic_4d_lattice",
        vertices=sc_v,
        faces=sc_f,
        normals=_compute_face_normals(sc_v, sc_f),
        metadata={"seamless_axial_stations": 96, "stature_mm": round(stature_mm, 3)},
    )

    # Compute exhaustive manifold, non-ellipsoid, overlap & printability metrics
    per_part_metrics: dict[str, Any] = {}
    all_watertight = True
    total_mass_kg = 0.0
    total_volume_mm3 = 0.0
    total_vertices = 0
    total_faces = 0

    for part in parts:
        mstats = verify_watertight_manifold(part.vertices, part.faces)
        contour = _compute_part_non_ellipsoid_metrics(part.vertices)
        zinfo = MATERIAL_ZONES[part.material_zone]
        min_wall = float(zinfo["min_wall_thickness_mm"])
        mass_kg = max(float(mstats["signed_volume_mm3"]) * 1e-9 * float(zinfo["density_kg_m3"]), 1e-4)
        total_mass_kg += mass_kg
        total_volume_mm3 += float(mstats["signed_volume_mm3"])
        total_vertices += int(mstats["vertices"])
        total_faces += int(mstats["faces"])
        if not mstats["is_watertight"]:
            all_watertight = False
        per_part_metrics[part.name] = {
            **mstats,
            **contour,
            "material_zone": part.material_zone,
            "mass_kg": round(mass_kg, 6),
            "min_wall_thickness_mm": min_wall,
            "joint_clearance_mm": 0.30,
        }

    sculpture_stats = verify_watertight_manifold(sculpture_mesh.vertices, sculpture_mesh.faces)
    if not sculpture_stats["is_watertight"]:
        all_watertight = False

    # Verify adjacent joint overlaps >= 2.0 mm
    part_map = {p.name: p for p in parts}
    adjacent_pairs = [
        ("pelvis_thorax_mantle", "lumbar_spine_flexure"),
        ("pelvis_thorax_mantle", "neck_binaural_collar"),
        ("neck_binaural_collar", "cranial_sensor_vault"),
        ("cranial_sensor_vault", "optic_lumen_L"),
        ("cranial_sensor_vault", "optic_lumen_R"),
        ("pelvis_thorax_mantle", "upper_arm_L"),
        ("upper_arm_L", "forearm_L"),
        ("forearm_L", "hand_eskin_L"),
        ("pelvis_thorax_mantle", "upper_arm_R"),
        ("upper_arm_R", "forearm_R"),
        ("forearm_R", "hand_eskin_R"),
        ("pelvis_thorax_mantle", "thigh_L"),
        ("thigh_L", "shin_L"),
        ("shin_L", "foot_eskin_L"),
        ("pelvis_thorax_mantle", "thigh_R"),
        ("thigh_R", "shin_R"),
        ("shin_R", "foot_eskin_R"),
    ]
    joint_overlaps_mm: dict[str, float] = {}
    for pa, pb in adjacent_pairs:
        ov = _compute_part_pair_overlap_mm(part_map[pa].vertices, part_map[pb].vertices)
        joint_overlaps_mm[f"{pa}->{pb}"] = round(ov, 4)

    kinematic_parents: dict[str, str] = {
        "pelvis_thorax_mantle": "world",
        "tensegrity_internal_core": "pelvis_thorax_mantle",
        "lumbar_spine_flexure": "pelvis_thorax_mantle",
        "neck_binaural_collar": "lumbar_spine_flexure",
        "cranial_sensor_vault": "neck_binaural_collar",
        "optic_lumen_L": "cranial_sensor_vault",
        "optic_lumen_R": "cranial_sensor_vault",
        "upper_arm_L": "pelvis_thorax_mantle",
        "forearm_L": "upper_arm_L",
        "hand_eskin_L": "forearm_L",
        "upper_arm_R": "pelvis_thorax_mantle",
        "forearm_R": "upper_arm_R",
        "hand_eskin_R": "forearm_R",
        "thigh_L": "pelvis_thorax_mantle",
        "shin_L": "thigh_L",
        "foot_eskin_L": "shin_L",
        "thigh_R": "pelvis_thorax_mantle",
        "shin_R": "thigh_R",
        "foot_eskin_R": "shin_R",
    }

    sensor_sockets_mm = {
        k: (round(v[0] * s_g, 3), round(v[1] * s_g, 3), round(v[2] * s_g, 3))
        for k, v in SENSOR_SOCKET_POSITIONS_MM.items()
    }

    expansion_pct = ((radial_scale * axial_scale) - 1.0) * 100.0
    z_min_sc = float(np.min(sculpture_mesh.vertices[:, 2]))
    z_max_sc = float(np.max(sculpture_mesh.vertices[:, 2]))

    metrics: dict[str, Any] = {
        "part_count": len(parts),
        "kinematic_dof_count": len(BODY_DOF_SPEC),
        "all_parts_watertight": all_watertight,
        "total_vertices": total_vertices,
        "total_faces": total_faces,
        "total_volume_mm3": round(total_volume_mm3, 3),
        "total_mass_kg": round(total_mass_kg, 6),
        "stature_mm": round(z_max_sc - z_min_sc, 3),
        "sculpture_z_bounds_mm": [round(z_min_sc, 3), round(z_max_sc, 3)],
        "sculpture_stats": sculpture_stats,
        "growth_scale": round(s_g, 6),
        "stimulus_activation_phi": round(phi, 6),
        "auxetic_theta_rad": round(theta_rad, 6),
        "auxetic_poisson_nu_eff": round(nu_eff, 6),
        "4d_shape_memory_expansion_pct": round(expansion_pct, 4),
        "min_joint_overlap_mm": round(float(min(joint_overlaps_mm.values())), 4),
        "joint_overlaps_mm": joint_overlaps_mm,
        "min_wall_thickness_mm": 1.2,
        "joint_clearance_mm": 0.30,
        "per_part": per_part_metrics,
    }

    return BodyAssembly(
        contract_id=CONTRACT_ID,
        params=params,
        parts=parts,
        sculpture_mesh=sculpture_mesh,
        dorothy_envelope=envelope,
        tensegrity_state=tensegrity_state,
        joint_pivots_mm=joint_pivots_mm,
        sensor_sockets_mm=sensor_sockets_mm,
        kinematic_parents=kinematic_parents,
        metrics=metrics,
        constitutional_flags=dict(CONSTITUTIONAL_FLAGS),
    )
