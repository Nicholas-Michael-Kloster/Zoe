"""Layer 4: Physics-driven Verlet/PBD flowing Renaissance mantle/chiton drapery + 4-layer assembly."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.spatial import cKDTree

from .constants import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    LayerMesh,
    MorphogenesisInputBundle,
    PoseState,
    StudioAssembly,
)
from .layer1_osteology import build_layer1_osteology, compute_joint_transforms, transform_points
from .layer2_ecorche import build_layer2_ecorche
from .layer3_surface import build_layer3_surface
from .morphogenesis_io import (
    compute_face_normals_and_areas,
    compute_surface_area_mm2,
    compute_vertex_normals,
)

CLOTH_NU: int = 44
CLOTH_NV: int = 56


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = float(np.clip((x - edge0) / max(edge1 - edge0, 1e-9), 0.0, 1.0))
    return t * t * (3.0 - 2.0 * t)


def _blended_figure_axis_frame(
    joint_transforms: dict[str, np.ndarray],
    z_r: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return blended world center and 3x3 rotation frame from collar/thorax down to thighs."""
    t_th = joint_transforms["thorax"]
    t_sp = joint_transforms["spine"]
    t_pv = joint_transforms["pelvis"]
    t_co = joint_transforms["collar"]
    t_leg_mid = 0.5 * (joint_transforms["thigh_L"] + joint_transforms["thigh_R"])

    pt_loc = np.array([0.0, 0.0, z_r], dtype=np.float64)
    if z_r >= 24.0:
        w = _smoothstep(24.0, 64.0, z_r)
        center = (1.0 - w) * transform_points(t_th, pt_loc) + w * transform_points(t_co, pt_loc)
        rot_raw = (1.0 - w) * t_th[:3, :3] + w * t_co[:3, :3]
    elif z_r >= -75.0:
        w = _smoothstep(-75.0, 10.0, z_r)
        center = (1.0 - w) * transform_points(t_sp, pt_loc) + w * transform_points(t_th, pt_loc)
        rot_raw = (1.0 - w) * t_sp[:3, :3] + w * t_th[:3, :3]
    elif z_r >= -135.0:
        w = _smoothstep(-135.0, -75.0, z_r)
        center = (1.0 - w) * transform_points(t_pv, pt_loc) + w * transform_points(t_sp, pt_loc)
        rot_raw = (1.0 - w) * t_pv[:3, :3] + w * t_sp[:3, :3]
    else:
        w = _smoothstep(-255.0, -135.0, z_r)
        c_pv = transform_points(t_pv, pt_loc)
        c_lg = (
            t_leg_mid[:3, :3] @ pt_loc + t_leg_mid[:3, 3]
        )
        center = w * c_pv + (1.0 - w) * c_lg
        rot_raw = w * t_pv[:3, :3] + (1.0 - w) * t_leg_mid[:3, :3]

    u_mat, _, vt_mat = np.linalg.svd(rot_raw)
    rot = u_mat @ vt_mat
    return center, rot


def _build_cloth_faces(n_v: int, n_u: int) -> np.ndarray:
    """Build triangulated faces for an (n_v, n_u) structured cloth grid (4,730 tris for 56x44)."""
    faces: list[list[int]] = []
    for iv in range(n_v - 1):
        row0 = iv * n_u
        row1 = (iv + 1) * n_u
        for iu in range(n_u - 1):
            a = row0 + iu
            b = row0 + iu + 1
            c = row1 + iu + 1
            d = row1 + iu
            faces.append([a, d, c])
            faces.append([a, c, b])
    return np.asarray(faces, dtype=np.int64)


def _build_layer3_collision_field(
    layer3_meshes: list[LayerMesh],
    include_centroids: bool = False,
) -> tuple[cKDTree, np.ndarray, np.ndarray]:
    """Build Layer 3 surface sample KD-tree with outward unit normals."""
    pts_list: list[np.ndarray] = []
    norms_list: list[np.ndarray] = []
    for m in layer3_meshes:
        v = m.vertices_mm
        f = m.faces
        vn = m.vertex_normals if len(m.vertex_normals) == len(v) else compute_vertex_normals(v, f)
        pts_list.append(v)
        norms_list.append(vn)
        if include_centroids:
            fn, _ = compute_face_normals_and_areas(v, f)
            centroids = np.mean(v[f], axis=1)
            pts_list.append(centroids)
            norms_list.append(fn)

    all_pts = np.concatenate(pts_list, axis=0)
    all_norms = np.concatenate(norms_list, axis=0)
    norm_lens = np.linalg.norm(all_norms, axis=1, keepdims=True)
    all_norms = all_norms / np.maximum(norm_lens, 1e-12)
    return cKDTree(all_pts), all_pts, all_norms


def _project_outside_layer3(
    pos: np.ndarray,
    pinned: np.ndarray,
    tree: cKDTree,
    surf_pts: np.ndarray,
    surf_norms: np.ndarray,
    d_clear_mm: float = 2.0,
) -> np.ndarray:
    """Project any unpinned cloth vertex closer than d_clear_mm strictly outside Layer 3."""
    free_idx = np.where(~pinned)[0]
    if len(free_idx) == 0:
        return pos

    free_pos = pos[free_idx]
    dists, idx = tree.query(free_pos)
    q = surf_pts[idx]
    n = surf_norms[idx]
    signed_dist = np.einsum("ij,ij->i", free_pos - q, n)

    need = (signed_dist < d_clear_mm) | (dists < d_clear_mm)
    if np.any(need):
        push_idx = free_idx[need]
        pos[push_idx] = q[need] + (d_clear_mm + 0.15) * n[need]
    return pos


def _build_edge_batches(
    n_v: int,
    n_u: int,
    rest_pos: np.ndarray,
    auxetic_phi: float,
) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
    """Build 2-color vectorized Gauss-Seidel PBD constraint batches (struct, shear, bend)."""
    batches: list[tuple[np.ndarray, np.ndarray, np.ndarray, float]] = []

    def _edge_scale(v_mid: np.ndarray, is_horizontal: bool) -> np.ndarray:
        # 4D auxetic hem coupling at v >= 0.65 plus subtle Renaissance waist-tie cinch at v ~ 0.42
        aux_ramp = np.clip((v_mid - 0.65) / 0.12, 0.0, 1.0)
        aux_fac = 1.0 + aux_ramp * (0.08 * (auxetic_phi - 0.5))
        if is_horizontal:
            waist_cinch = 1.0 - 0.06 * np.exp(-((v_mid - 0.42) / 0.06) ** 2)
            return aux_fac * waist_cinch
        return aux_fac

    def _add_batch(ia_list: list[int], ib_list: list[int], stiffness: float, is_horizontal: bool) -> None:
        if not ia_list:
            return
        ia = np.asarray(ia_list, dtype=np.int64)
        ib = np.asarray(ib_list, dtype=np.int64)
        va = ia // n_u
        vb = ib // n_u
        v_mid = 0.5 * (va + vb) / max(n_v - 1, 1)
        rest_len = np.linalg.norm(rest_pos[ib] - rest_pos[ia], axis=1) * _edge_scale(v_mid, is_horizontal)
        batches.append((ia, ib, rest_len, stiffness))

    # 1. Structural horizontal (2 parity passes)
    for parity in (0, 1):
        ia_l, ib_l = [], []
        for iv in range(n_v):
            for iu in range(parity, n_u - 1, 2):
                ia_l.append(iv * n_u + iu)
                ib_l.append(iv * n_u + iu + 1)
        _add_batch(ia_l, ib_l, 0.85, is_horizontal=True)

    # 2. Structural vertical (2 parity passes)
    for parity in (0, 1):
        ia_l, ib_l = [], []
        for iv in range(parity, n_v - 1, 2):
            for iu in range(n_u):
                ia_l.append(iv * n_u + iu)
                ib_l.append((iv + 1) * n_u + iu)
        _add_batch(ia_l, ib_l, 0.85, is_horizontal=False)

    # 3. Shear diagonals
    for parity in (0, 1):
        ia_1, ib_1, ia_2, ib_2 = [], [], [], []
        for iv in range(parity, n_v - 1, 2):
            for iu in range(n_u - 1):
                ia_1.append(iv * n_u + iu)
                ib_1.append((iv + 1) * n_u + iu + 1)
                ia_2.append((iv + 1) * n_u + iu)
                ib_2.append(iv * n_u + iu + 1)
        _add_batch(ia_1, ib_1, 0.45, is_horizontal=False)
        _add_batch(ia_2, ib_2, 0.45, is_horizontal=False)

    # 4. Bending 2-hop springs
    for parity in (0, 1):
        ia_h, ib_h = [], []
        for iv in range(n_v):
            for iu in range(parity, n_u - 2, 2):
                ia_h.append(iv * n_u + iu)
                ib_h.append(iv * n_u + iu + 2)
        _add_batch(ia_h, ib_h, 0.30, is_horizontal=True)

        ia_v, ib_v = [], []
        for iv in range(parity, n_v - 2, 2):
            for iu in range(n_u):
                ia_v.append(iv * n_u + iu)
                ib_v.append((iv + 2) * n_u + iu)
        _add_batch(ia_v, ib_v, 0.30, is_horizontal=False)

    return batches


def _compute_fold_curvature_energy(pos: np.ndarray, n_v: int, n_u: int) -> tuple[np.ndarray, float]:
    """Compute per-vertex discrete Laplacian fold curvature magnitude (mm) and global mean."""
    grid = pos.reshape(n_v, n_u, 3)
    lap = np.zeros_like(grid)

    avg_int = 0.25 * (grid[:-2, 1:-1] + grid[2:, 1:-1] + grid1[:-1, :-2] if False else 0)
    avg_int = 0.25 * (grid[:-2, 1:-1] + grid[2:, 1:-1] + grid[1:-1, :-2] + grid[1:-1, 2:])
    lap[1:-1, 1:-1] = grid[1:-1, 1:-1] - avg_int

    lap[0, 1:-1] = grid[0, 1:-1] - 0.5 * (grid[0, :-2] + grid[0, 2:])
    lap[-1, 1:-1] = grid[-1, 1:-1] - 0.5 * (grid[-1, :-2] + grid[-1, 2:])
    lap[1:-1, 0] = grid[1:-1, 0] - 0.5 * (grid[:-2, 0] + grid[2:, 0])
    lap[1:-1, -1] = grid[1:-1, -1] - 0.5 * (grid[:-2, -1] + grid[2:, -1])

    curv = np.linalg.norm(lap.reshape(-1, 3), axis=1)
    return curv, float(np.mean(curv))


def compute_cloth_clearance_mm(
    cloth_mesh: LayerMesh,
    layer3_meshes: list[LayerMesh],
) -> float:
    """Compute minimum signed clearance (mm) of cloth vertices outside Layer 3 surface."""
    tree, surf_pts, surf_norms = _build_layer3_collision_field(layer3_meshes, include_centroids=True)
    dists, idx = tree.query(cloth_mesh.vertices_mm)
    signed = np.einsum("ij,ij->i", cloth_mesh.vertices_mm - surf_pts[idx], surf_norms[idx])
    signed_clearance = np.where(signed >= 0.0, dists, -dists)
    return float(np.min(signed_clearance))


def build_layer4_drapery(
    pose: PoseState,
    layer3_meshes: list[LayerMesh],
    layer1_landmarks: dict[str, list[float]] | None = None,
    *,
    n_steps: int = 120,
    dt_s: float = 1.0 / 240.0,
    pbd_iterations: int = 10,
    d_clear_mm: float = 2.0,
) -> dict[str, Any]:
    """Simulate flowing Renaissance chiton/mantle drapery over full-figure Layer 3 surface.

    Parameters
    ----------
    pose:
        Validated `PoseState` driving gravity, kinematic acceleration, and `auxetic_phi`.
    layer3_meshes:
        List of Layer 3 `LayerMesh` surfaces used for strict `cKDTree` collision projection.
    layer1_landmarks:
        Optional Layer 1 landmarks dict (retained for interface symmetry).
    n_steps:
        Deterministic Verlet substeps (default 120).
    dt_s:
        Substep time increment in seconds (default 1/240 s).
    pbd_iterations:
        Position-Based Dynamics constraint iterations per substep (default 10).
    d_clear_mm:
        Minimum outward surface collision clearance target in millimeters (default 2.0 mm).

    Returns
    -------
    dict[str, Any]
        Dictionary with keys ``layer_id`` (4), ``layer_name`` (``"layer4_drapery"``), ``pose``,
        ``meshes`` (single ``LayerMesh`` ``layer4_renaissance_mantle`` with 2,464 vertices and
        4,730 triangles), ``metrics``, and ``constitutional_flags``.
    """
    _ = layer1_landmarks
    n_u, n_v = CLOTH_NU, CLOTH_NV
    joint_transforms = compute_joint_transforms(pose)
    full_tree, full_pts, full_norms = _build_layer3_collision_field(layer3_meshes)

    pos0 = np.zeros((n_v * n_u, 3), dtype=np.float64)
    pinned = np.zeros(n_v * n_u, dtype=bool)

    for iv in range(n_v):
        v_norm = iv / max(n_v - 1, 1)
        for iu in range(n_u):
            u_norm = iu / max(n_u - 1, 1)
            theta = -0.28 * math.pi + u_norm * (1.68 * math.pi)
            # Classical diagonal neckline peaking at left shoulder fibula clasp (u ~ 0.56, z ~ +54 mm)
            z_top = 12.0 + 42.0 * math.exp(-((u_norm - 0.56) / 0.22) ** 2)
            # Asymmetric cascade down to mid-thigh / knee (z in [-255, -215] mm)
            z_bot = -248.0 + 18.0 * math.cos(math.pi * u_norm) + 8.0 * math.sin(2.0 * math.pi * u_norm)
            z_r = (1.0 - v_norm) * z_top + v_norm * z_bot

            center, rot = _blended_figure_axis_frame(joint_transforms, z_r)
            # Smooth slender anatomical wrap envelope avoiding inter-leg collapse below pelvis
            if z_r >= -90.0:
                rx_env, ry_env = 68.0, 42.0
            else:
                rx_env, ry_env = 64.0, 40.0
            dir_rad = rot @ np.array([rx_env * math.cos(theta), ry_env * math.sin(theta), 0.0], dtype=np.float64)
            probe = center + dir_rad

            _, q_idx = full_tree.query(probe)
            q_pt = full_pts[q_idx]
            q_n = full_norms[q_idx]

            # If below pelvis, blend outward skirt radius smoothly so hem hangs naturally over legs
            pleat = 2.4 * math.sin(9.0 * math.pi * u_norm) * math.sqrt(v_norm)
            skirt_flare = 8.0 * max(0.0, v_norm - 0.45)
            candidate = probe if z_r < -140.0 else q_pt
            out_dir = (dir_rad / max(float(np.linalg.norm(dir_rad)), 1e-9)) if z_r < -140.0 else q_n

            idx = iv * n_u + iu
            pos0[idx] = candidate + (3.6 + skirt_flare + pleat) * out_dir

            # Pin left shoulder/collar fibula clasp & right diagonal waist/hip gather
            if iv <= 1 and 0.48 <= u_norm <= 0.62:
                pinned[idx] = True
            if iv in (24, 25) and 0.06 <= u_norm <= 0.14:
                pinned[idx] = True

    # Ensure every vertex (including pinned anchors) starts cleanly outside Layer 3 >= d_clear_mm
    dense_tree, dense_pts, dense_norms = _build_layer3_collision_field(layer3_meshes, include_centroids=True)
    for _ in range(3):
        dists_all, idx_all = dense_tree.query(pos0)
        signed_all = np.einsum("ij,ij->i", pos0 - dense_pts[idx_all], dense_norms[idx_all])
        bad_init = (signed_all < d_clear_mm + 0.6) | (dists_all < d_clear_mm + 0.6)
        if not np.any(bad_init):
            break
        pos0[bad_init] = dense_pts[idx_all[bad_init]] + (d_clear_mm + 0.8) * dense_norms[idx_all[bad_init]]

    faces = _build_cloth_faces(n_v, n_u)
    batches = _build_edge_batches(n_v, n_u, pos0, auxetic_phi=pose.auxetic_phi)

    g_mm = np.asarray(pose.gravity_m_s2, dtype=np.float64) * 1000.0
    a_kin_mm = np.asarray(pose.acceleration_m_s2, dtype=np.float64) * 1000.0
    breeze_mm = np.array([220.0, -110.0, 0.0], dtype=np.float64)
    a_ext = g_mm - a_kin_mm + breeze_mm

    pos = pos0.copy()
    prev_pos = pos0.copy()
    damping = 0.985
    dt2 = dt_s * dt_s
    free_mask = ~pinned

    for _step in range(n_steps):
        vel = (pos - prev_pos) * damping
        prev_pos = pos.copy()
        pos[free_mask] = pos[free_mask] + vel[free_mask] + a_ext[None, :] * dt2

        for _it in range(pbd_iterations):
            for ia, ib, rest_len, stiffness in batches:
                delta = pos[ib] - pos[ia]
                dist = np.linalg.norm(delta, axis=1)
                safe_dist = np.maximum(dist, 1e-9)
                corr = ((dist - rest_len) / safe_dist)[:, None] * delta * stiffness

                pa_free = free_mask[ia]
                pb_free = free_mask[ib]
                both = pa_free & pb_free
                only_a = pa_free & (~pb_free)
                only_b = (~pa_free) & pb_free

                if np.any(both):
                    pos[ia[both]] += 0.5 * corr[both]
                    pos[ib[both]] -= 0.5 * corr[both]
                if np.any(only_a):
                    pos[ia[only_a]] += corr[only_a]
                if np.any(only_b):
                    pos[ib[only_b]] -= corr[only_b]

            if _it == pbd_iterations - 1:
                pos = _project_outside_layer3(pos, pinned, full_tree, full_pts, full_norms, d_clear_mm=d_clear_mm)

    # Final equilibrium & strict collision polish against dense surface samples
    for _ in range(4):
        for ia, ib, rest_len, stiffness in batches[:4]:
            delta = pos[ib] - pos[ia]
            dist = np.linalg.norm(delta, axis=1)
            corr = ((dist - rest_len) / np.maximum(dist, 1e-9))[:, None] * delta * (0.4 * stiffness)
            pa_free = free_mask[ia]
            pb_free = free_mask[ib]
            both = pa_free & pb_free
            pos[ia[both]] += 0.5 * corr[both]
            pos[ib[both]] -= 0.5 * corr[both]
        pos = _project_outside_layer3(pos, pinned, dense_tree, dense_pts, dense_norms, d_clear_mm=d_clear_mm + 0.15)
    # Extra projection sweeps always along outward Layer 3 normal, falling back to strictly-clear cloth neighbors for pinches
    for sweep in range(20):
        free_idx = np.where(~pinned)[0]
        dists_f, idx_f = dense_tree.query(pos[free_idx])
        q_f = dense_pts[idx_f]
        n_f = dense_norms[idx_f]
        signed_f = np.einsum("ij,ij->i", pos[free_idx] - q_f, n_f)
        need_f = (signed_f < d_clear_mm) | (dists_f < d_clear_mm)
        if not np.any(need_f):
            break
        push_idx = free_idx[need_f]
        if sweep < 4 or (sweep < 14 and sweep % 2 == 0):
            pos[push_idx] = q_f[need_f] + (d_clear_mm + 0.50) * n_f[need_f]
        elif sweep < 14:
            # Pull trapped pinch vertices toward nearest strictly-clear cloth vertex before re-projecting
            dists_all, idx_all = dense_tree.query(pos)
            signed_all = np.einsum("ij,ij->i", pos - dense_pts[idx_all], dense_norms[idx_all])
            safe_mask = (signed_all >= d_clear_mm + 0.50) & (dists_all >= d_clear_mm + 0.50)
            safe_pts = pos[safe_mask]
            if len(safe_pts) > 0:
                safe_tree = cKDTree(safe_pts)
                _, s_idx = safe_tree.query(pos[push_idx])
                pull_dir = safe_pts[s_idx] - pos[push_idx]
                pull_len = np.linalg.norm(pull_dir, axis=1, keepdims=True)
                unit_pull = np.where(pull_len > 1e-6, pull_dir / np.maximum(pull_len, 1e-6), n_f[need_f])
                pos[push_idx] = pos[push_idx] + np.minimum(pull_len, 10.0) * unit_pull
            else:
                pos[push_idx] = q_f[need_f] + (d_clear_mm + 0.50) * n_f[need_f]
        else:
            # Final pinch guarantee: project outward if clear, else relocate directly to nearest strictly-clear vertex
            cand = q_f[need_f] + (d_clear_mm + 0.50) * n_f[need_f]
            c_dists, c_idx = dense_tree.query(cand)
            c_signed = np.einsum("ij,ij->i", cand - dense_pts[c_idx], dense_norms[c_idx])
            cand_ok = (c_signed >= d_clear_mm) & (c_dists >= d_clear_mm)
            pos[push_idx[cand_ok]] = cand[cand_ok]
            still_bad = push_idx[~cand_ok]
            if len(still_bad) > 0:
                dists_all, idx_all = dense_tree.query(pos)
                signed_all = np.einsum("ij,ij->i", pos - dense_pts[idx_all], dense_norms[idx_all])
                safe_mask = (signed_all >= d_clear_mm + 0.50) & (dists_all >= d_clear_mm + 0.50)
                safe_pts = pos[safe_mask]
                if len(safe_pts) > 0:
                    safe_tree = cKDTree(safe_pts)
                    _, s_idx = safe_tree.query(pos[still_bad])
                    pos[still_bad] = safe_pts[s_idx]

    curv_field, mean_fold_curv = _compute_fold_curvature_energy(pos, n_v, n_u)
    max_curv = float(np.max(curv_field))
    scalar_field = np.clip(curv_field / max(max_curv, 1e-6), 0.0, 1.0)
    normals = compute_vertex_normals(pos, faces)

    cloth_mesh = LayerMesh(
        layer_id=4,
        layer_name="layer4_drapery",
        part_name="layer4_renaissance_mantle",
        material_key="mat_layer4_drapery",
        vertices_mm=pos,
        faces=faces,
        vertex_normals=normals,
        scalar_field=scalar_field,
        watertight=False,
        metadata={
            "grid_nu": n_u,
            "grid_nv": n_v,
            "pinned_vertex_count": int(np.sum(pinned)),
            "auxetic_phi": pose.auxetic_phi,
            "auxetic_hem_scale": 1.0 + 0.08 * (pose.auxetic_phi - 0.5),
            "surface_area_mm2": compute_surface_area_mm2(pos, faces),
        },
    )

    min_clearance_mm = compute_cloth_clearance_mm(cloth_mesh, layer3_meshes)
    fold_energy_ratio = float(mean_fold_curv / max(compute_surface_area_mm2(pos, faces) ** 0.5 / 100.0, 1e-6))

    return {
        "layer_id": 4,
        "layer_name": "layer4_drapery",
        "pose": pose,
        "meshes": [cloth_mesh],
        "metrics": {
            "part_count": 1,
            "total_vertices": len(pos),
            "total_triangles": len(faces),
            "pinned_vertex_count": int(np.sum(pinned)),
            "min_clearance_mm": min_clearance_mm,
            "mean_fold_curvature_mm": mean_fold_curv,
            "fold_energy_ratio": fold_energy_ratio,
            "auxetic_phi": pose.auxetic_phi,
            "n_steps": n_steps,
            "dt_s": dt_s,
            "pbd_iterations": pbd_iterations,
        },
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
    }


def assemble_all_layers(
    bundle: MorphogenesisInputBundle,
    pose: PoseState,
) -> StudioAssembly:
    """Execute the full 4-layer Da Vinci assembly (Layer 1 -> Layer 2 -> Layer 3 -> Layer 4)."""
    l1 = build_layer1_osteology(bundle, pose)
    l2 = build_layer2_ecorche(bundle, pose, l1)
    l3 = build_layer3_surface(
        bundle=bundle,
        pose=pose,
        layer1_meshes=l1["meshes"],
        layer1_landmarks=l1["landmarks_mm"],
        joint_transforms=l1["joint_transforms"],
        layer2_meshes=l2["meshes"],
    )
    l4 = build_layer4_drapery(
        pose=pose,
        layer3_meshes=l3["meshes"],
        layer1_landmarks=l1["landmarks_mm"],
    )

    layers = {
        1: l1["meshes"],
        2: l2["meshes"],
        3: l3["meshes"],
        4: l4["meshes"],
    }
    metrics = {
        "layer1": l1["metrics"],
        "layer2": l2["metrics"],
        "layer3": l3["metrics"],
        "layer4": l4["metrics"],
        "total_vertices": int(sum(len(m.vertices_mm) for ms in layers.values() for m in ms)),
        "total_triangles": int(sum(len(m.faces) for ms in layers.values() for m in ms)),
    }

    return StudioAssembly(
        contract_id=CONTRACT_ID,
        pose=pose,
        input_bundle=bundle,
        landmarks_mm=l1["landmarks_mm"],
        joint_transforms=l1["joint_transforms"],
        layers=layers,
        metrics=metrics,
        constitutional_flags=dict(CONSTITUTIONAL_FLAGS),
    )
