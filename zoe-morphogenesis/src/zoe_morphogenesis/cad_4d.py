"""4D stimulus-responsive CAD morphogenesis and watertight manifold builders."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .constants import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    MATERIAL_ZONES,
    load_dorothy_cranial_envelope,
)
from .tensegrity import (
    TensegrityCore,
    auxetic_poisson_ratio,
    solve_icosahedral_tensegrity,
)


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


@dataclass
class MorphogenesisParams:
    """Validated parametric inputs for 4D somatic CAD morphogenesis."""

    stage: int = 3
    stage_t: float | None = None
    stimulus_thermal: float = 0.65
    stimulus_photonic: float = 0.50
    stimulus_hydration: float = 0.40
    stimulus_load_n: float = 1.5
    cranial_scale: float = 1.0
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

        scale_val = _check_finite_float("cranial_scale", self.cranial_scale)
        if scale_val <= 0.0:
            raise ValueError(f"cranial_scale must be > 0.0, got {scale_val}")
        self.cranial_scale = scale_val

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

    def stage_scale(self) -> float:
        """Developmental somatic scale factor s(t) in [0.35, 1.0]."""
        assert self.stage_t is not None
        return float(0.35 + 0.65 * self.stage_t)


@dataclass
class MeshPart:
    """Watertight indexed manifold mesh component for one anatomical/material zone."""

    name: str
    material_zone: str
    vertices: np.ndarray
    faces: np.ndarray
    normals: np.ndarray
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MorphologyAssembly:
    """Complete multi-material 4D morphogenesis CAD assembly and geometric metrics."""

    contract_id: str
    params: MorphogenesisParams
    parts: list[MeshPart]
    dorothy_envelope: dict[str, Any]
    tensegrity_state: TensegrityCore
    metrics: dict[str, Any]
    constitutional_flags: dict[str, Any]


def _compute_face_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    v0 = vertices[faces[:, 0]]
    v1 = vertices[faces[:, 1]]
    v2 = vertices[faces[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    lengths = np.linalg.norm(cross, axis=1, keepdims=True)
    safe_lengths = np.where(lengths > 1e-18, lengths, 1.0)
    return cross / safe_lengths


def _mesh_manifold_stats(vertices: np.ndarray, faces: np.ndarray) -> dict[str, Any]:
    """Verify watertight edge-manifold topology, volume, area, and Euler characteristic."""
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

    # Signed volume via divergence theorem: (1/6) * sum(v0 . (v1 x v2))
    signed_vol = float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)

    # Directed half-edges (u, v) and undirected edges (min(u,v), max(u,v))
    e0 = np.stack([tris[:, 0], tris[:, 1]], axis=1)
    e1 = np.stack([tris[:, 1], tris[:, 2]], axis=1)
    e2 = np.stack([tris[:, 2], tris[:, 0]], axis=1)
    directed = np.vstack([e0, e1, e2])
    undirected = np.sort(directed, axis=1)

    # Sort directed edges and undirected edges via 64-bit packed keys (valid for n_verts < 2^31)
    scale = max(n_verts + 1, 1)
    dir_keys = directed[:, 0] * scale + directed[:, 1]
    rev_keys = directed[:, 1] * scale + directed[:, 0]
    undir_keys = undirected[:, 0] * scale + undirected[:, 1]

    _, undir_counts = np.unique(undir_keys, return_counts=True)
    _, dir_counts = np.unique(dir_keys, return_counts=True)

    n_edges = int(undir_counts.shape[0])
    all_deg2 = bool(np.all(undir_counts == 2))
    all_dir_unique = bool(np.all(dir_counts == 1))
    # Every directed half-edge must have its opposite half-edge present
    sorted_dir = np.sort(dir_keys)
    idx = np.searchsorted(sorted_dir, rev_keys)
    idx_clipped = np.minimum(idx, sorted_dir.shape[0] - 1)
    has_opposite = bool(np.all(sorted_dir[idx_clipped] == rev_keys))

    edge_manifold_closed = bool(all_deg2 and all_dir_unique and has_opposite)
    euler = int(n_verts - n_edges + n_faces)
    is_watertight = bool(
        finite_coords
        and valid_indices
        and non_degenerate
        and edge_manifold_closed
        and signed_vol > 0.0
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


def _orthonormal_frame(axis: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    z = np.asarray(axis, dtype=np.float64)
    norm = float(np.linalg.norm(z))
    if norm < 1e-12:
        raise ValueError("Zero-length axis in _orthonormal_frame")
    z = z / norm
    ref = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    u = np.cross(ref, z)
    u = u / float(np.linalg.norm(u))
    v = np.cross(z, u)
    return u, v, z


def _build_capped_cylinder(
    p0: np.ndarray,
    p1: np.ndarray,
    radius: float,
    n_seg: int = 12,
) -> tuple[np.ndarray, np.ndarray]:
    """Build a watertight, outward-oriented capped cylinder from p0 to p1."""
    axis = p1 - p0
    u, v, _ = _orthonormal_frame(axis)
    angles = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    offsets = np.outer(np.cos(angles) * radius, u) + np.outer(np.sin(angles) * radius, v)

    bot_ring = p0[None, :] + offsets
    top_ring = p1[None, :] + offsets
    verts = np.vstack([p0[None, :], bot_ring, top_ring, p1[None, :]])

    bot_center = 0
    top_center = 1 + 2 * n_seg
    faces: list[list[int]] = []
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        b0 = 1 + j
        b1 = 1 + jn
        t0 = 1 + n_seg + j
        t1 = 1 + n_seg + jn
        faces.append([bot_center, b1, b0])
        faces.append([b0, b1, t1])
        faces.append([b0, t1, t0])
        faces.append([t0, t1, top_center])

    return verts, np.asarray(faces, dtype=np.int64)


def _merge_disjoint_meshes(
    meshes: list[tuple[np.ndarray, np.ndarray]],
) -> tuple[np.ndarray, np.ndarray]:
    """Merge independent closed manifold meshes cleanly without sharing vertices."""
    vert_blocks: list[np.ndarray] = []
    face_blocks: list[np.ndarray] = []
    offset = 0
    for v, f in meshes:
        vert_blocks.append(v)
        face_blocks.append(f + offset)
        offset += int(v.shape[0])
    return np.vstack(vert_blocks), np.vstack(face_blocks)


def _build_swept_closed_tube(
    centers: np.ndarray,
    radii_u: np.ndarray,
    radii_v: np.ndarray,
    n_seg: int = 16,
) -> tuple[np.ndarray, np.ndarray]:
    """Build a watertight capped tube swept along a 3D centerline."""
    n_rings = int(centers.shape[0])
    angles = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    cos_a = np.cos(angles)
    sin_a = np.sin(angles)

    # Parallel-transported frames along centers to avoid twist jumps
    tangents = np.zeros_like(centers)
    tangents[0] = centers[1] - centers[0]
    tangents[-1] = centers[-1] - centers[-2]
    if n_rings > 2:
        tangents[1:-1] = centers[2:] - centers[:-2]
    tangents = tangents / np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-12)

    u_prev, v_prev, t_prev = _orthonormal_frame(tangents[0])
    ring_verts: list[np.ndarray] = []
    for k in range(n_rings):
        tk = tangents[k]
        if k > 0:
            rot_axis = np.cross(t_prev, tk)
            sin_ang = float(np.linalg.norm(rot_axis))
            cos_ang = float(np.clip(np.dot(t_prev, tk), -1.0, 1.0))
            if sin_ang > 1e-10:
                ax = rot_axis / sin_ang
                # Rodrigues rotation of u_prev
                u_prev = (
                    u_prev * cos_ang
                    + np.cross(ax, u_prev) * sin_ang
                    + ax * np.dot(ax, u_prev) * (1.0 - cos_ang)
                )
            u_prev = u_prev - tk * np.dot(u_prev, tk)
            u_prev = u_prev / max(float(np.linalg.norm(u_prev)), 1e-12)
            v_prev = np.cross(tk, u_prev)
            t_prev = tk
        ring = (
            centers[k][None, :]
            + np.outer(cos_a * radii_u[k], u_prev)
            + np.outer(sin_a * radii_v[k], v_prev)
        )
        ring_verts.append(ring)

    verts = np.vstack([centers[0][None, :]] + ring_verts + [centers[-1][None, :]])
    bot_center = 0
    top_center = 1 + n_rings * n_seg
    faces: list[list[int]] = []

    for j in range(n_seg):
        jn = (j + 1) % n_seg
        faces.append([bot_center, 1 + jn, 1 + j])

    for k in range(n_rings - 1):
        base0 = 1 + k * n_seg
        base1 = 1 + (k + 1) * n_seg
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            a0, a1 = base0 + j, base0 + jn
            b0, b1 = base1 + j, base1 + jn
            faces.append([a0, a1, b1])
            faces.append([a0, b1, b0])

    last_base = 1 + (n_rings - 1) * n_seg
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        faces.append([last_base + j, last_base + jn, top_center])

    return verts, np.asarray(faces, dtype=np.int64)


def _build_toroidal_shell(
    rings_outer: list[np.ndarray],
    rings_inner: list[np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """Build a watertight thick-walled hollow tube (genus-1 closed manifold).

    rings_outer[k] and rings_inner[k] each have shape (n_seg, 3) ordered CCW
    around the local +Z axis for rings stacked monotonically from bottom (k=0)
    to top (k=n_z-1).
    """
    n_z = len(rings_outer)
    n_seg = int(rings_outer[0].shape[0])
    outer_all = np.vstack(rings_outer)
    inner_all = np.vstack(rings_inner)
    verts = np.vstack([outer_all, inner_all])
    inner_offset = n_z * n_seg

    faces: list[list[int]] = []
    # Outer wall (+radial normal)
    for k in range(n_z - 1):
        b0 = k * n_seg
        b1 = (k + 1) * n_seg
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            faces.append([b0 + j, b0 + jn, b1 + jn])
            faces.append([b0 + j, b1 + jn, b1 + j])

    # Inner wall (-radial normal, facing interior bore)
    for k in range(n_z - 1):
        b0 = inner_offset + k * n_seg
        b1 = inner_offset + (k + 1) * n_seg
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            faces.append([b0 + j, b1 + jn, b0 + jn])
            faces.append([b0 + j, b1 + j, b1 + jn])

    # Bottom cap (-Z normal) connecting outer[0] and inner[0]
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        o0, o1 = j, jn
        i0, i1 = inner_offset + j, inner_offset + jn
        faces.append([o0, i1, o1])
        faces.append([o0, i0, i1])

    # Top cap (+Z normal) connecting outer[-1] and inner[-1]
    top_o = (n_z - 1) * n_seg
    top_i = inner_offset + (n_z - 1) * n_seg
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        o0, o1 = top_o + j, top_o + jn
        i0, i1 = top_i + j, top_i + jn
        faces.append([o0, o1, i1])
        faces.append([o0, i1, i0])

    return verts, np.asarray(faces, dtype=np.int64)


def _build_cranial_sensor_bay(
    envelope: dict[str, Any],
    cranial_scale: float,
    stage_scale: float,
    phi: float,
    z_center: float,
) -> MeshPart:
    """Sculpted watertight MNI152-proportioned cranial sensor bay."""
    span = envelope["span_mm"]
    # Proportioned half-axes from Dorothy MNI152 stereotaxic span
    rx = 0.50 * float(span[0]) * 0.56 * cranial_scale * stage_scale
    ry = 0.50 * float(span[1]) * 0.56 * cranial_scale * stage_scale
    rz = 0.50 * float(span[2]) * 0.56 * cranial_scale * stage_scale

    n_lat = 18
    n_lon = 32
    lat_angles = np.linspace(-0.46 * math.pi, 0.46 * math.pi, n_lat)
    lon_angles = np.linspace(0.0, 2.0 * math.pi, n_lon, endpoint=False)

    verts_list: list[np.ndarray] = [np.array([[0.0, 0.0, -rz + z_center]], dtype=np.float64)]
    for lat in lat_angles:
        c_lat = math.cos(lat)
        s_lat = math.sin(lat)
        ring = np.zeros((n_lon, 3), dtype=np.float64)
        for j, lon in enumerate(lon_angles):
            # Subtle visor facet + harmonic sensor ridge modulated by 4D stimulus phi
            visor_flatten = 1.0 - 0.08 * max(0.0, math.sin(lon)) * (c_lat**2)
            ridge = 1.0 + 0.025 * (1.0 + 0.6 * phi) * math.cos(4.0 * lon) * (c_lat**2)
            ring[j, 0] = rx * c_lat * math.cos(lon) * ridge
            ring[j, 1] = ry * c_lat * math.sin(lon) * visor_flatten
            ring[j, 2] = z_center + rz * s_lat
        verts_list.append(ring)
    verts_list.append(np.array([[0.0, 0.0, rz + z_center]], dtype=np.float64))

    verts = np.vstack(verts_list)
    bot_pole = 0
    top_pole = 1 + n_lat * n_lon
    faces: list[list[int]] = []

    for j in range(n_lon):
        jn = (j + 1) % n_lon
        faces.append([bot_pole, 1 + jn, 1 + j])

    for i in range(n_lat - 1):
        b0 = 1 + i * n_lon
        b1 = 1 + (i + 1) * n_lon
        for j in range(n_lon):
            jn = (j + 1) % n_lon
            faces.append([b0 + j, b0 + jn, b1 + jn])
            faces.append([b0 + j, b1 + jn, b1 + j])

    last_ring = 1 + (n_lat - 1) * n_lon
    for j in range(n_lon):
        jn = (j + 1) % n_lon
        faces.append([last_ring + j, last_ring + jn, top_pole])

    faces_arr = np.asarray(faces, dtype=np.int64)
    normals = _compute_face_normals(verts, faces_arr)
    return MeshPart(
        name="cranial_sensor_bay",
        material_zone="rigid_chassis",
        vertices=verts,
        faces=faces_arr,
        normals=normals,
        metadata={
            "mni152_span_mm": list(span),
            "semi_axes_mm": [round(rx, 4), round(ry, 4), round(rz, 4)],
            "center_z_mm": round(z_center, 4),
        },
    )


def _build_tensegrity_meshes(
    core: TensegrityCore,
    stage_scale: float,
) -> tuple[MeshPart, MeshPart]:
    """Build watertight meshes for the 6 compression struts and 24 tension cables."""
    strut_r = 2.8 * stage_scale
    cable_r = 1.05 * stage_scale

    strut_meshes: list[tuple[np.ndarray, np.ndarray]] = []
    for i, j in core.struts:
        p0 = core.nodes_mm[int(i)]
        p1 = core.nodes_mm[int(j)]
        strut_meshes.append(_build_capped_cylinder(p0, p1, radius=strut_r, n_seg=12))
    s_verts, s_faces = _merge_disjoint_meshes(strut_meshes)
    s_part = MeshPart(
        name="tensegrity_core_struts",
        material_zone="rigid_chassis",
        vertices=s_verts,
        faces=s_faces,
        normals=_compute_face_normals(s_verts, s_faces),
        metadata={"strut_count": int(core.struts.shape[0]), "strut_radius_mm": round(strut_r, 4)},
    )

    cable_meshes: list[tuple[np.ndarray, np.ndarray]] = []
    for i, j in core.cables:
        p0 = core.nodes_mm[int(i)]
        p1 = core.nodes_mm[int(j)]
        # Inset slightly from node center to keep cable solids cleanly separated from strut endcaps
        d = p1 - p0
        unit_d = d / max(float(np.linalg.norm(d)), 1e-12)
        inset = 1.2 * strut_r
        cable_meshes.append(
            _build_capped_cylinder(p0 + inset * unit_d, p1 - inset * unit_d, radius=cable_r, n_seg=8)
        )
    c_verts, c_faces = _merge_disjoint_meshes(cable_meshes)
    c_part = MeshPart(
        name="tensegrity_cables",
        material_zone="soft_actuator_tendon",
        vertices=c_verts,
        faces=c_faces,
        normals=_compute_face_normals(c_verts, c_faces),
        metadata={"cable_count": int(core.cables.shape[0]), "cable_radius_mm": round(cable_r, 4)},
    )
    return s_part, c_part


def _build_auxetic_thorax_shell(
    radius_mm: float,
    phi: float,
    stage_scale: float,
    z_center: float,
) -> tuple[MeshPart, float, float]:
    """Build a closed 4D re-entrant auxetic thorax shell responding to stimulus Phi."""
    # Re-entrant angle theta shifts from -0.58 rad (compact) toward -0.22 rad (expanded)
    theta_rad = -0.58 + 0.36 * phi
    h_over_l = 1.6
    nu_eff = auxetic_poisson_ratio(theta_rad, h_over_l=h_over_l)

    # Transverse auxetic expansion increases as theta opens under stimulus Phi
    radial_scale = math.cos(theta_rad) / math.cos(-0.58)
    axial_scale = (h_over_l + math.sin(theta_rad)) / (h_over_l + math.sin(-0.58))

    r_mean = radius_mm * 0.96 * radial_scale
    wall_t = 4.2 * stage_scale
    height = 84.0 * stage_scale * axial_scale
    n_z = 11
    n_seg = 48  # 8 re-entrant azimuthal lobes * 6 points per lobe

    z_vals = np.linspace(z_center - 0.5 * height, z_center + 0.5 * height, n_z)
    angles = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)

    rings_outer: list[np.ndarray] = []
    rings_inner: list[np.ndarray] = []
    lobe_amp = 4.5 * stage_scale * (1.0 - 0.35 * phi)
    for k, z in enumerate(z_vals):
        axial_phase = math.pi * k / (n_z - 1)
        # Re-entrant waist profile: pinches inward at mid-height and opens under Phi
        waist = 1.0 - 0.14 * (1.0 - 0.55 * phi) * math.sin(axial_phase)
        r_out_ring = np.zeros((n_seg, 3), dtype=np.float64)
        r_in_ring = np.zeros((n_seg, 3), dtype=np.float64)
        for j, a in enumerate(angles):
            # Re-entrant corrugated wave around circumference (8 cells)
            corr = lobe_amp * math.cos(8.0 * a + 0.35 * math.sin(2.0 * axial_phase))
            r_o = r_mean * waist + corr + 0.5 * wall_t
            r_i = max(8.0, r_o - wall_t)
            r_out_ring[j] = [r_o * math.cos(a), r_o * math.sin(a), z]
            r_in_ring[j] = [r_i * math.cos(a), r_i * math.sin(a), z]
        rings_outer.append(r_out_ring)
        rings_inner.append(r_in_ring)

    verts, faces = _build_toroidal_shell(rings_outer, rings_inner)
    normals = _compute_face_normals(verts, faces)
    part = MeshPart(
        name="auxetic_4d_thorax_shell",
        material_zone="auxetic_4d_lattice",
        vertices=verts,
        faces=faces,
        normals=normals,
        metadata={
            "theta_rad": round(theta_rad, 6),
            "theta_deg": round(math.degrees(theta_rad), 4),
            "h_over_l": h_over_l,
            "nu_eff": round(nu_eff, 6),
            "radial_expansion_ratio": round(radial_scale, 6),
            "axial_expansion_ratio": round(axial_scale, 6),
        },
    )
    return part, theta_rad, nu_eff


def _build_compliant_spine_flexures(
    params: MorphogenesisParams,
    phi: float,
    stage_scale: float,
    z_top: float,
    z_bottom: float,
) -> tuple[MeshPart, float]:
    """Build 5 curved leaf-spring compliant flexure segments along the spine."""
    # Curvature kappa (1/mm) programmed by 4D stimulus & external load
    kappa = (0.0022 * phi + 0.00045 * min(params.stimulus_load_n, 10.0)) / max(stage_scale, 0.35)
    n_segments = 5
    z_edges = np.linspace(z_bottom, z_top, n_segments + 1)

    flexure_meshes: list[tuple[np.ndarray, np.ndarray]] = []
    for idx in range(n_segments):
        z0 = float(z_edges[idx])
        z1 = float(z_edges[idx + 1])
        # Leave small axial gap between adjacent leaf-spring flexure modules
        gap = 0.09 * (z1 - z0)
        za = z0 + gap
        zb = z1 - gap
        n_slices = 7
        zs = np.linspace(za, zb, n_slices)
        centers = np.zeros((n_slices, 3), dtype=np.float64)
        for s_i, z in enumerate(zs):
            dz = z - z_bottom
            centers[s_i, 0] = 0.0
            centers[s_i, 1] = 0.5 * kappa * (dz * dz)
            centers[s_i, 2] = float(z)
        ru = np.full(n_slices, 11.5 * stage_scale, dtype=np.float64)
        rv = np.full(n_slices, 5.2 * stage_scale, dtype=np.float64)
        flexure_meshes.append(_build_swept_closed_tube(centers, ru, rv, n_seg=14))

    verts, faces = _merge_disjoint_meshes(flexure_meshes)
    normals = _compute_face_normals(verts, faces)
    part = MeshPart(
        name="compliant_spine_flexures",
        material_zone="compliant_flexure",
        vertices=verts,
        faces=faces,
        normals=normals,
        metadata={
            "flexure_count": n_segments,
            "curvature_inv_mm": round(kappa, 6),
        },
    )
    return part, kappa


def _build_soft_gripper_limbs(
    params: MorphogenesisParams,
    phi: float,
    stage_scale: float,
    thorax_radius_mm: float,
    z_shoulder: float,
) -> MeshPart:
    """Build bilateral articulated soft-tendon manipulator limbs."""
    limb_meshes: list[tuple[np.ndarray, np.ndarray]] = []
    # Inflation & curl angle modulated by photonic + hydration stimuli
    curl_angle = 0.55 + 0.95 * (0.5 * params.stimulus_photonic + 0.5 * params.stimulus_hydration)
    arm_len = 86.0 * stage_scale
    n_pts = 18
    s_grid = np.linspace(0.0, 1.0, n_pts)

    for side in (-1.0, 1.0):
        centers = np.zeros((n_pts, 3), dtype=np.float64)
        ru = np.zeros(n_pts, dtype=np.float64)
        rv = np.zeros(n_pts, dtype=np.float64)
        x_start = side * (thorax_radius_mm * 0.92)
        for k, s in enumerate(s_grid):
            ang = curl_angle * (s**1.25)
            reach = arm_len * s
            centers[k, 0] = x_start + side * reach * math.cos(0.42 * ang)
            centers[k, 1] = 26.0 * stage_scale * math.sin(ang)
            centers[k, 2] = z_shoulder - 18.0 * stage_scale * s - 12.0 * stage_scale * math.sin(ang)
            # Pneumatic bellows ribs along the soft actuator chamber
            bellow = 1.0 + 0.16 * (1.0 + 0.4 * phi) * (math.sin(6.0 * math.pi * s) ** 2)
            taper = 1.0 - 0.42 * s
            r_base = 6.2 * stage_scale * taper * bellow
            ru[k] = r_base
            rv[k] = 0.85 * r_base
        limb_meshes.append(_build_swept_closed_tube(centers, ru, rv, n_seg=14))

    verts, faces = _merge_disjoint_meshes(limb_meshes)
    normals = _compute_face_normals(verts, faces)
    return MeshPart(
        name="soft_gripper_limbs",
        material_zone="soft_actuator_tendon",
        vertices=verts,
        faces=faces,
        normals=normals,
        metadata={
            "limb_count": 2,
            "curl_angle_rad": round(curl_angle, 6),
            "arm_length_mm": round(arm_len, 4),
        },
    )


def _build_acoustic_resonator_44(
    phi: float,
    stage_scale: float,
    z_collar: float,
) -> MeshPart:
    """Build a watertight 44-segment cymatic acoustic resonator collar (zoe-body heritage)."""
    n_segments = 44
    n_tube = 12
    major_r = 29.0 * stage_scale * (1.0 + 0.08 * phi)
    minor_r_base = 4.6 * stage_scale

    phi_angles = np.linspace(0.0, 2.0 * math.pi, n_segments, endpoint=False)
    tube_angles = np.linspace(0.0, 2.0 * math.pi, n_tube, endpoint=False)

    verts = np.zeros((n_segments * n_tube, 3), dtype=np.float64)
    for i, a in enumerate(phi_angles):
        # 44-segment cymatic harmonic modulation (modes 4 and 11)
        cymatic_mod = 1.0 + 0.14 * (0.5 + 0.5 * phi) * math.cos(11.0 * a)
        r_maj = major_r + 1.8 * stage_scale * math.sin(4.0 * a)
        r_min = minor_r_base * cymatic_mod
        ca, sa = math.cos(a), math.sin(a)
        for j, b in enumerate(tube_angles):
            cb, sb = math.cos(b), math.sin(b)
            rad = r_maj + r_min * cb
            idx = i * n_tube + j
            verts[idx, 0] = rad * ca
            verts[idx, 1] = rad * sa
            verts[idx, 2] = z_collar + r_min * sb

    faces: list[list[int]] = []
    for i in range(n_segments):
        inext = (i + 1) % n_segments
        for j in range(n_tube):
            jnext = (j + 1) % n_tube
            v00 = i * n_tube + j
            v10 = inext * n_tube + j
            v11 = inext * n_tube + jnext
            v01 = i * n_tube + jnext
            faces.append([v00, v10, v11])
            faces.append([v00, v11, v01])

    faces_arr = np.asarray(faces, dtype=np.int64)
    normals = _compute_face_normals(verts, faces_arr)
    return MeshPart(
        name="acoustic_resonator_44",
        material_zone="auxetic_4d_lattice",
        vertices=verts,
        faces=faces_arr,
        normals=normals,
        metadata={
            "cymatic_segments": n_segments,
            "major_radius_mm": round(major_r, 4),
            "minor_radius_mm": round(minor_r_base, 4),
        },
    )


def generate_morphology(
    params: MorphogenesisParams,
    dorothy_envelope: dict[str, Any] | None = None,
) -> MorphologyAssembly:
    """Generate the complete 7-part watertight 4D morphology and exact geometric metrics."""
    if not isinstance(params, MorphogenesisParams):
        raise TypeError("params must be a MorphogenesisParams instance")

    envelope = dorothy_envelope if dorothy_envelope is not None else load_dorothy_cranial_envelope()
    phi = params.stimulus_activation()
    stage_scale = params.stage_scale()

    thorax_radius = 65.0 * stage_scale * (1.0 + 0.08 * phi)
    thorax_z = 0.0
    cranial_z = 115.0 * stage_scale * params.cranial_scale
    collar_z = 64.0 * stage_scale
    spine_top_z = 52.0 * stage_scale
    spine_bot_z = -56.0 * stage_scale

    tensegrity_state = solve_icosahedral_tensegrity(
        radius_mm=thorax_radius,
        q_cable=1.0 + 0.5 * phi + 0.1 * params.stimulus_load_n,
        aspect_ratio=0.5,
        center_mm=(0.0, 0.0, thorax_z),
    )

    cranial_part = _build_cranial_sensor_bay(
        envelope=envelope,
        cranial_scale=params.cranial_scale,
        stage_scale=stage_scale,
        phi=phi,
        z_center=cranial_z,
    )
    strut_part, cable_part = _build_tensegrity_meshes(tensegrity_state, stage_scale=stage_scale)
    thorax_part, theta_rad, nu_eff = _build_auxetic_thorax_shell(
        radius_mm=thorax_radius,
        phi=phi,
        stage_scale=stage_scale,
        z_center=thorax_z,
    )
    spine_part, kappa_inv_mm = _build_compliant_spine_flexures(
        params=params,
        phi=phi,
        stage_scale=stage_scale,
        z_top=spine_top_z,
        z_bottom=spine_bot_z,
    )
    limb_part = _build_soft_gripper_limbs(
        params=params,
        phi=phi,
        stage_scale=stage_scale,
        thorax_radius_mm=thorax_radius,
        z_shoulder=24.0 * stage_scale,
    )
    resonator_part = _build_acoustic_resonator_44(
        phi=phi,
        stage_scale=stage_scale,
        z_collar=collar_z,
    )

    parts = [
        cranial_part,
        strut_part,
        cable_part,
        thorax_part,
        spine_part,
        limb_part,
        resonator_part,
    ]

    # Compute baseline t=0, zero-stimulus curvature for 4D curvature delta
    baseline_params = MorphogenesisParams(
        stage=0,
        stage_t=0.0,
        stimulus_thermal=0.0,
        stimulus_photonic=0.0,
        stimulus_hydration=0.0,
        stimulus_load_n=params.stimulus_load_n,
        cranial_scale=params.cranial_scale,
        seed=params.seed,
    )
    baseline_phi = baseline_params.stimulus_activation()
    baseline_scale = baseline_params.stage_scale()
    baseline_kappa = (
        0.0022 * baseline_phi + 0.00045 * min(baseline_params.stimulus_load_n, 10.0)
    ) / max(baseline_scale, 0.35)
    curvature_delta = float(kappa_inv_mm - baseline_kappa)

    per_part_stats: dict[str, Any] = {}
    all_verts_list: list[np.ndarray] = []
    total_verts = 0
    total_tris = 0
    total_vol = 0.0
    total_area = 0.0
    total_mass_kg = 0.0
    all_watertight = True

    for part in parts:
        stats = _mesh_manifold_stats(part.vertices, part.faces)
        zone = MATERIAL_ZONES[part.material_zone]
        density = float(zone["density_kg_m3"])
        part_mass_kg = float(stats["signed_volume_mm3"] * 1e-9 * density)
        stats["material_zone"] = part.material_zone
        stats["mass_kg"] = part_mass_kg
        per_part_stats[part.name] = stats
        all_verts_list.append(part.vertices)
        total_verts += stats["vertices"]
        total_tris += stats["faces"]
        total_vol += stats["signed_volume_mm3"]
        total_area += stats["surface_area_mm2"]
        total_mass_kg += part_mass_kg
        if not stats["is_watertight"]:
            all_watertight = False

    stacked_verts = np.vstack(all_verts_list)
    bb_min = stacked_verts.min(axis=0)
    bb_max = stacked_verts.max(axis=0)
    bb_span = bb_max - bb_min

    metrics = {
        "part_count": len(parts),
        "total_vertices": total_verts,
        "total_triangles": total_tris,
        "all_parts_watertight": all_watertight,
        "total_signed_volume_mm3": float(total_vol),
        "total_surface_area_mm2": float(total_area),
        "total_mass_kg": float(total_mass_kg),
        "bounding_box_mm": {
            "min": [round(float(x), 4) for x in bb_min],
            "max": [round(float(x), 4) for x in bb_max],
            "span": [round(float(x), 4) for x in bb_span],
        },
        "stimulus_activation_phi": float(phi),
        "stage_scale_factor": float(stage_scale),
        "auxetic_theta_rad": float(theta_rad),
        "auxetic_poisson_nu_eff": float(nu_eff),
        "spine_curvature_inv_mm": float(kappa_inv_mm),
        "morphogenetic_curvature_delta_inv_mm": float(curvature_delta),
        "tensegrity_residual_frobenius": float(tensegrity_state.residual_frobenius),
        "tensegrity_q_ratio": float(tensegrity_state.q_strut / tensegrity_state.q_cable),
        "per_part": per_part_stats,
    }

    return MorphologyAssembly(
        contract_id=CONTRACT_ID,
        params=params,
        parts=parts,
        dorothy_envelope=envelope,
        tensegrity_state=tensegrity_state,
        metrics=metrics,
        constitutional_flags=dict(CONSTITUTIONAL_FLAGS),
    )
