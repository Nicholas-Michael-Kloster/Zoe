"""Software 3D z-buffer triangle rasterizer, 4 museum plates (PNG), and Gemma SVG architecture overview."""

from __future__ import annotations

import io
import math
import shutil
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

from .constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID, COUNCIL_ROLES, LayerMesh, StudioAssembly
from .layer4_drapery import _build_layer3_collision_field
from .morphogenesis_io import compute_face_normals_and_areas
from .provenance import check_no_em_dash_or_ai_branding


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _camera_basis(
    target: np.ndarray,
    azimuth_rad: float,
    elevation_rad: float,
    distance_mm: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cos_el = math.cos(elevation_rad)
    eye = target + distance_mm * np.array(
        [
            cos_el * math.sin(azimuth_rad),
            cos_el * math.cos(azimuth_rad),
            math.sin(elevation_rad),
        ],
        dtype=np.float64,
    )
    forward = target - eye
    forward /= max(float(np.linalg.norm(forward)), 1e-12)
    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    right = np.cross(forward, world_up)
    r_len = float(np.linalg.norm(right))
    if r_len < 1e-8:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        right /= r_len
    up = np.cross(right, forward)
    up /= max(float(np.linalg.norm(up)), 1e-12)
    return eye, right, up, forward


def _project_points(
    pts: np.ndarray,
    eye: np.ndarray,
    right: np.ndarray,
    up: np.ndarray,
    forward: np.ndarray,
    width: int,
    height: int,
    fov_deg: float = 34.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rel = pts - eye[None, :]
    vx = rel @ right
    vy = rel @ up
    vz = rel @ forward
    f = 0.5 * height / math.tan(math.radians(fov_deg) * 0.5)
    safe_z = np.maximum(vz, 1.0)
    sx = 0.5 * width + f * (vx / safe_z)
    sy = 0.5 * height - f * (vy / safe_z)
    return sx, sy, vz


def _fit_camera_distance(
    meshes: list[LayerMesh],
    azimuth_rad: float,
    elevation_rad: float,
    width: int,
    height: int,
    fov_deg: float = 34.0,
    fill_ratio: float = 0.84,
) -> tuple[np.ndarray, float]:
    all_v = np.concatenate([m.vertices_mm for m in meshes], axis=0)
    b_min = np.min(all_v, axis=0)
    b_max = np.max(all_v, axis=0)
    target = 0.5 * (b_min + b_max)

    half_ext = 0.5 * (b_max - b_min)
    corners = target[None, :] + np.array(
        [
            [-1, -1, -1],
            [1, -1, -1],
            [-1, 1, -1],
            [1, 1, -1],
            [-1, -1, 1],
            [1, -1, 1],
            [-1, 1, 1],
            [1, 1, 1],
        ],
        dtype=np.float64,
    ) * half_ext[None, :]

    _, right, up, forward = _camera_basis(target, azimuth_rad, elevation_rad, 1000.0)
    c_rel = corners - target[None, :]
    span_x = float(np.max(np.abs(c_rel @ right)))
    span_y = float(np.max(np.abs(c_rel @ up)))
    span_z = float(np.max(np.abs(c_rel @ forward)))

    tan_half_y = math.tan(math.radians(fov_deg) * 0.5)
    aspect = width / max(height, 1)
    tan_half_x = tan_half_y * aspect
    dist_y = span_y / (fill_ratio * tan_half_y)
    dist_x = span_x / (fill_ratio * tan_half_x)
    dist = max(dist_x, dist_y) + 0.65 * span_z
    return target, float(max(dist, 220.0))


def _strain_colormap(scalar: np.ndarray) -> np.ndarray:
    t = np.clip(scalar, -1.0, 1.0)
    cobalt = np.array([0.16, 0.36, 0.78], dtype=np.float64)
    amber = np.array([0.86, 0.64, 0.24], dtype=np.float64)
    crimson = np.array([0.78, 0.12, 0.20], dtype=np.float64)
    out = np.empty((len(t), 3), dtype=np.float64)
    neg = t < 0.0
    if np.any(neg):
        u = (t[neg] + 1.0)[:, None]
        out[neg] = cobalt * (1.0 - u) + amber * u
    pos = ~neg
    if np.any(pos):
        u = t[pos][:, None]
        out[pos] = amber * (1.0 - u) + crimson * u
    return out


def _shade_pixels(
    world_pos: np.ndarray,
    normals: np.ndarray,
    scalars: np.ndarray,
    layer_ids: np.ndarray,
    part_kind: np.ndarray,
    eye: np.ndarray,
    mode: str,
) -> np.ndarray:
    """Evaluate Blinn-Phong + chiaroscuro rim + procedural muscle striation + linen weave."""
    n_len = np.linalg.norm(normals, axis=1, keepdims=True)
    n_geom = normals / np.maximum(n_len, 1e-12)
    view_dir = eye[None, :] - world_pos
    view_dir /= np.maximum(np.linalg.norm(view_dir, axis=1, keepdims=True), 1e-12)

    # Ensure front-facing normal for double-sided cloth
    flip = np.sum(n_geom * view_dir, axis=1) < 0.0
    n_geom = np.where(flip[:, None], -n_geom, n_geom)
    n = n_geom.copy()

    l1 = np.array([0.55, 0.72, 0.65], dtype=np.float64)
    l1 /= np.linalg.norm(l1)
    l2 = np.array([-0.75, 0.28, 0.35], dtype=np.float64)
    l2 /= np.linalg.norm(l2)
    l3 = np.array([0.15, -0.85, 0.40], dtype=np.float64)
    l3 /= np.linalg.norm(l3)

    # Layer 2 procedural myofibril striations + tendinous sheen
    is_l2 = layer_ids == 2
    fiber_wave = np.zeros(len(world_pos), dtype=np.float64)
    tendon_mask = np.zeros(len(world_pos), dtype=np.float64)
    if np.any(is_l2):
        wp2 = world_pos[is_l2]
        n2 = n_geom[is_l2]
        s2 = scalars[is_l2]
        pec_zone = np.clip((wp2[:, 2] - 5.0) / 40.0, 0.0, 1.0) * np.clip((np.abs(wp2[:, 0]) - 15.0) / 50.0, 0.0, 1.0)
        arm_zone = np.clip((np.abs(wp2[:, 0]) - 75.0) / 50.0, 0.0, 1.0)
        sgn_x = np.sign(wp2[:, 0] + 0.001)

        axial_d = np.column_stack([0.14 * sgn_x, np.full(len(wp2), 0.10), np.ones(len(wp2))])
        pec_d = np.tile(np.array([1.0, 0.22, 0.28]), (len(wp2), 1))
        arm_d = np.column_stack([0.28 * sgn_x, np.full(len(wp2), 0.16), np.full(len(wp2), 0.94)])

        f_axis = axial_d * (1.0 - 0.65 * pec_zone[:, None]) + pec_d * (0.65 * pec_zone[:, None])
        f_axis = f_axis * (1.0 - 0.55 * arm_zone[:, None]) + arm_d * (0.55 * arm_zone[:, None])
        f_axis /= np.maximum(np.linalg.norm(f_axis, axis=1, keepdims=True), 1e-12)

        raw_tan = f_axis - n2 * np.sum(f_axis * n2, axis=1, keepdims=True)
        tan_len = np.linalg.norm(raw_tan, axis=1, keepdims=True)
        fallback = np.where((np.abs(n2[:, 0]) < 0.9)[:, None], np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
        raw_tan = np.where(tan_len > 1e-5, raw_tan, fallback - n2 * np.sum(fallback * n2, axis=1, keepdims=True))
        tan_f = raw_tan / np.maximum(np.linalg.norm(raw_tan, axis=1, keepdims=True), 1e-12)
        bitan_f = np.cross(n2, tan_f)
        bitan_f /= np.maximum(np.linalg.norm(bitan_f, axis=1, keepdims=True), 1e-12)

        across = np.sum(wp2 * bitan_f, axis=1)
        along = np.sum(wp2 * tan_f, axis=1)
        fw = 0.62 * np.sin(across * 1.45 + 0.35 * np.sin(along * 0.12)) + 0.38 * np.sin(
            across * 4.2 + 0.6 * np.sin(along * 0.28)
        )
        tm = np.clip((np.abs(s2) - 0.62) / 0.36, 0.0, 1.0)
        fiber_wave[is_l2] = fw
        tendon_mask[is_l2] = tm
        n_pert = n2 + bitan_f * (0.16 * fw * (1.0 - 0.55 * tm))[:, None]
        n[is_l2] = n_pert / np.maximum(np.linalg.norm(n_pert, axis=1, keepdims=True), 1e-12)

    # Layer 4 linen cross-weave
    linen_gain = np.ones(len(world_pos), dtype=np.float64)
    is_l4 = layer_ids == 4
    if np.any(is_l4):
        wp4 = world_pos[is_l4]
        warp = np.sin(wp4[:, 0] * 2.8 + wp4[:, 1] * 1.4)
        weft = np.sin(wp4[:, 2] * 2.8 - wp4[:, 1] * 1.1)
        linen_gain[is_l4] = 1.0 + 0.055 * (0.5 * warp * weft) + 0.03 * np.sin((wp4[:, 0] + wp4[:, 2]) * 5.6)

    ndl1 = np.maximum(n @ l1, 0.0)
    ndl2 = np.maximum(n @ l2, 0.0)
    ndl3 = np.maximum(n @ l3, 0.0)
    wrap1 = np.clip((n @ l1 + 0.35) / 1.35, 0.0, 1.0)
    ndv = np.maximum(np.sum(n * view_dir, axis=1), 0.0)
    fresnel = np.power(np.clip(1.0 - ndv, 0.0, 1.0), 3.0)

    h1 = l1[None, :] + view_dir
    h1 /= np.maximum(np.linalg.norm(h1, axis=1, keepdims=True), 1e-12)
    spec = np.power(np.maximum(np.sum(n * h1, axis=1), 0.0), 26.0) * 0.16

    albedo = np.empty((len(world_pos), 3), dtype=np.float64)
    albedo[layer_ids == 1] = np.array([0.878, 0.824, 0.714])
    albedo[(layer_ids == 1) & (part_kind == 1)] = np.array([0.64, 0.69, 0.74])
    albedo[(layer_ids == 1) & (part_kind == 2)] = np.array([0.76, 0.62, 0.36])
    albedo[is_l2] = np.array([0.678, 0.220, 0.192])
    albedo[layer_ids == 3] = np.array([0.845, 0.798, 0.738])  # Warm matte limestone bisque (#DDD3C5 / #CBBBA8)
    albedo[is_l4] = np.array([0.925, 0.898, 0.847])  # Raw unbleached Belgian ecru linen (#ECE5D8)

    if mode == "sepia":
        sepia_shadow = np.full_like(albedo, np.array([0.24, 0.14, 0.08]))
        mid_tone = np.full_like(albedo, np.array([0.80, 0.68, 0.50]))
        if np.any(is_l2):
            s_mid = np.array([0.72, 0.24, 0.17])[None, :] * (1.0 - 0.35 * tendon_mask[is_l2, None]) + np.array(
                [0.88, 0.80, 0.68]
            )[None, :] * (0.35 * tendon_mask[is_l2, None])
            s_mid *= (1.0 + 0.16 * fiber_wave[is_l2, None])
            mid_tone[is_l2] = s_mid
            sepia_shadow[is_l2] = np.array([0.26, 0.09, 0.07])
        if np.any(layer_ids == 1):
            mid_tone[layer_ids == 1] = np.array([0.89, 0.84, 0.72])
        tone = np.clip(0.22 + 0.66 * wrap1 + 0.16 * ndl2, 0.0, 1.0)[:, None]
        hatch = (0.93 + 0.07 * np.sin((world_pos[:, 0] + world_pos[:, 2]) * 1.15))[:, None]
        rgb = (sepia_shadow * (1.0 - tone) + mid_tone * tone) * hatch
        chalk = np.array([0.97, 0.93, 0.83])[None, :]
        hl = np.clip(0.30 * fresnel + 0.24 * np.power(ndl1, 4.0), 0.0, 1.0)[:, None]
        rgb = rgb * (1.0 - hl) + chalk * hl
        contour = np.clip((0.20 - ndv) / 0.20, 0.0, 1.0)[:, None]
        rgb = rgb * (1.0 - 0.52 * contour) + np.array([0.16, 0.09, 0.05])[None, :] * (0.52 * contour)
        return np.clip(rgb, 0.0, 1.0)

    if mode == "clay":
        clay = albedo.copy()
        # Warm matte archival plaster / limestone bisque (#DDD3C5 to #CBBBA8)
        clay[layer_ids == 3] = np.array([0.867, 0.827, 0.773]) * (0.92 + 0.08 * wrap1[:, None])
        clay[layer_ids == 1] = np.array([0.796, 0.733, 0.659])
        ambient = clay * 0.29
        key = clay * (0.64 * wrap1[:, None] + 0.10 * ndl1[:, None])
        fill = clay * np.array([0.90, 0.89, 0.87])[None, :] * (0.24 * ndl2[:, None] + 0.24 * ndl3[:, None])
        rim = np.array([0.96, 0.92, 0.86])[None, :] * (0.18 * fresnel * (0.35 + 0.65 * ndl3))[:, None]
        return np.clip(ambient + key + fill + rim + 0.025 * spec[:, None], 0.0, 1.0)

    if mode == "ecorche":
        if np.any(is_l2):
            ec = _strain_colormap(scalars[is_l2])
            ec *= (1.0 + 0.15 * fiber_wave[is_l2, None])
            ec = ec * (1.0 - 0.35 * tendon_mask[is_l2, None]) + np.array([0.92, 0.89, 0.83])[None, :] * (
                0.35 * tendon_mask[is_l2, None]
            )
            albedo[is_l2] = ec
        ambient = albedo * 0.30
        key = albedo * (0.72 * ndl1[:, None])
        fill = albedo * (0.26 * ndl2[:, None] + 0.30 * ndl3[:, None])
        rim = np.array([1.0, 0.90, 0.82])[None, :] * (0.26 * fresnel)[:, None]
        return np.clip(ambient + key + fill + rim + 0.22 * spec[:, None], 0.0, 1.0)

    # studio mode: gallery matte plaster + raw Belgian ecru linen with soft fold-valley chiaroscuro
    if np.any(is_l2):
        albedo[is_l2] *= (1.0 + 0.14 * fiber_wave[is_l2, None])
        albedo[is_l2] = albedo[is_l2] * (1.0 - 0.38 * tendon_mask[is_l2, None]) + np.array([0.89, 0.85, 0.78])[
            None, :
        ] * (0.38 * tendon_mask[is_l2, None])
    fold_ao = np.ones(len(world_pos), dtype=np.float64)
    if np.any(is_l4):
        albedo[is_l4] *= linen_gain[is_l4, None]
        fold_ao[is_l4] = 1.0 - 0.18 * np.clip(scalars[is_l4], 0.0, 1.0)
    ambient = albedo * (0.28 * fold_ao[:, None])
    key = albedo * np.array([0.99, 0.96, 0.91])[None, :] * ((0.56 * wrap1 + 0.22 * ndl1) * fold_ao)[:, None]
    fill = albedo * np.array([0.88, 0.89, 0.91])[None, :] * (0.24 * ndl2[:, None] + 0.18 * ndl3[:, None])
    rim = np.array([0.95, 0.90, 0.82])[None, :] * (0.20 * fresnel * (0.35 + 0.65 * ndl3))[:, None]
    return np.clip(ambient + key + fill + rim + 0.025 * spec[:, None], 0.0, 1.0)


def _rasterize_meshes(
    meshes: list[LayerMesh],
    width: int,
    height: int,
    bg_rgb: tuple[float, float, float],
    azimuth_rad: float,
    elevation_rad: float,
    mode: str = "studio",
    target: np.ndarray | None = None,
    distance_mm: float | None = None,
    fov_deg: float = 34.0,
    supersample: int = 2,
    cull_closed: bool = True,
    x_clip_range: tuple[float, float] | None = None,
) -> tuple[Image.Image, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Fast vectorized tile-based software 3D z-buffer rasterizer with supersampled AA."""
    rw = width * supersample
    rh = height * supersample

    if target is None or distance_mm is None:
        auto_target, auto_dist = _fit_camera_distance(meshes, azimuth_rad, elevation_rad, rw, rh, fov_deg=fov_deg)
        if target is None:
            target = auto_target
        if distance_mm is None:
            distance_mm = auto_dist

    eye, right, up, forward = _camera_basis(target, azimuth_rad, elevation_rad, distance_mm)

    verts_list: list[np.ndarray] = []
    norms_list: list[np.ndarray] = []
    scalars_list: list[np.ndarray] = []
    faces_list: list[np.ndarray] = []
    tri_layer_list: list[np.ndarray] = []
    tri_kind_list: list[np.ndarray] = []
    tri_cull_list: list[np.ndarray] = []

    v_offset = 0
    for m in meshes:
        verts_list.append(m.vertices_mm)
        norms_list.append(m.vertex_normals)
        if m.scalar_field is not None:
            scalars_list.append(m.scalar_field)
        else:
            scalars_list.append(np.zeros(len(m.vertices_mm), dtype=np.float64))

        f = m.faces + v_offset
        faces_list.append(f)
        n_f = len(f)
        tri_layer_list.append(np.full(n_f, m.layer_id, dtype=np.int32))
        pname = m.part_name.lower()
        kind = 0
        if "cable" in pname or "resonator" in pname:
            kind = 2
        elif "tensegrity" in pname or "strut" in pname or "auxetic" in pname:
            kind = 1
        tri_kind_list.append(np.full(n_f, kind, dtype=np.int32))
        tri_cull_list.append(np.full(n_f, bool(cull_closed and m.layer_id != 4), dtype=bool))
        v_offset += len(m.vertices_mm)

    all_v = np.concatenate(verts_list, axis=0)
    all_n = np.concatenate(norms_list, axis=0)
    all_s = np.concatenate(scalars_list, axis=0)
    all_f = np.concatenate(faces_list, axis=0)
    tri_layer = np.concatenate(tri_layer_list, axis=0)
    tri_kind = np.concatenate(tri_kind_list, axis=0)
    tri_cull = np.concatenate(tri_cull_list, axis=0)

    sx, sy, vz = _project_points(all_v, eye, right, up, forward, rw, rh, fov_deg=fov_deg)
    inv_z = 1.0 / np.maximum(vz, 1.0)

    i0, i1, i2 = all_f[:, 0], all_f[:, 1], all_f[:, 2]
    # Backface and near-plane culling + optional sagittal X cutaway
    keep = (vz[i0] > 2.0) & (vz[i1] > 2.0) & (vz[i2] > 2.0)
    if x_clip_range is not None:
        xc = (all_v[i0, 0] + all_v[i1, 0] + all_v[i2, 0]) / 3.0
        keep &= (xc >= x_clip_range[0]) & (xc <= x_clip_range[1])

    v0 = all_v[i0]
    fn = np.cross(all_v[i1] - v0, all_v[i2] - v0)
    front_dot = np.sum((eye[None, :] - v0) * fn, axis=1)
    keep &= (~tri_cull) | (front_dot > 0.0)

    kept_idx = np.where(keep)[0]
    x0, y0 = sx[i0[kept_idx]], sy[i0[kept_idx]]
    x1, y1 = sx[i1[kept_idx]], sy[i1[kept_idx]]
    x2, y2 = sx[i2[kept_idx]], sy[i2[kept_idx]]

    area2 = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
    valid_a = np.abs(area2) > 1e-4
    kept_idx = kept_idx[valid_a]
    x0, y0 = x0[valid_a], y0[valid_a]
    x1, y1 = x1[valid_a], y1[valid_a]
    x2, y2 = x2[valid_a], y2[valid_a]
    area2 = area2[valid_a]

    # Ensure positive 2D area by swapping (v1, v2) on negative-area triangles
    neg_a = area2 < 0.0
    k0 = i0[kept_idx]
    k1 = np.where(neg_a, i2[kept_idx], i1[kept_idx])
    k2 = np.where(neg_a, i1[kept_idx], i2[kept_idx])
    x1_o = np.where(neg_a, x2, x1)
    y1_o = np.where(neg_a, y2, y1)
    x2_o = np.where(neg_a, x1, x2)
    y2_o = np.where(neg_a, y1, y2)
    x1, y1, x2, y2 = x1_o, y1_o, x2_o, y2_o
    inv_area2 = 1.0 / np.abs(area2)

    tri_min_x = np.floor(np.minimum(np.minimum(x0, x1), x2)).astype(np.int32)
    tri_max_x = np.ceil(np.maximum(np.maximum(x0, x1), x2)).astype(np.int32)
    tri_min_y = np.floor(np.minimum(np.minimum(y0, y1), y2)).astype(np.int32)
    tri_max_y = np.ceil(np.maximum(np.maximum(y0, y1), y2)).astype(np.int32)

    on_screen = (tri_max_x >= 0) & (tri_min_x < rw) & (tri_max_y >= 0) & (tri_min_y < rh)
    sel_s = np.where(on_screen)[0]

    z_buf = np.full((rh, rw), 1e12, dtype=np.float64)
    tri_buf = np.full((rh, rw), -1, dtype=np.int32)
    w0_buf = np.zeros((rh, rw), dtype=np.float64)
    w1_buf = np.zeros((rh, rw), dtype=np.float64)
    w2_buf = np.zeros((rh, rw), dtype=np.float64)

    tile = 32
    iz0 = inv_z[k0[sel_s]]
    iz1 = inv_z[k1[sel_s]]
    iz2 = inv_z[k2[sel_s]]

    sx0, sy0 = x0[sel_s], y0[sel_s]
    sx1, sy1 = x1[sel_s], y1[sel_s]
    sx2, sy2 = x2[sel_s], y2[sel_s]
    ia2 = inv_area2[sel_s]
    t_min_x = tri_min_x[sel_s]
    t_max_x = tri_max_x[sel_s]
    t_min_y = tri_min_y[sel_s]
    t_max_y = tri_max_y[sel_s]

    for ty in range(0, rh, tile):
        ty1 = min(ty + tile, rh)
        row_mask = (t_max_y >= ty) & (t_min_y < ty1)
        row_idx = np.where(row_mask)[0]
        if len(row_idx) == 0:
            continue
        ys = np.arange(ty, ty1, dtype=np.float64) + 0.5
        for tx in range(0, rw, tile):
            tx1 = min(tx + tile, rw)
            cell_idx = row_idx[(t_max_x[row_idx] >= tx) & (t_min_x[row_idx] < tx1)]
            if len(cell_idx) == 0:
                continue

            xs = np.arange(tx, tx1, dtype=np.float64) + 0.5
            gx, gy = np.meshgrid(xs, ys)
            px = gx.ravel()[:, None]
            py = gy.ravel()[:, None]
            n_pix = len(px)

            best_z = np.full(n_pix, 1e12, dtype=np.float64)
            best_t = np.full(n_pix, -1, dtype=np.int32)
            best_w0 = np.zeros(n_pix, dtype=np.float64)
            best_w1 = np.zeros(n_pix, dtype=np.float64)
            best_w2 = np.zeros(n_pix, dtype=np.float64)

            chunk = 256
            for start in range(0, len(cell_idx), chunk):
                c = cell_idx[start : start + chunk]
                cx0, cy0 = sx0[c][None, :], sy0[c][None, :]
                cx1, cy1 = sx1[c][None, :], sy1[c][None, :]
                cx2, cy2 = sx2[c][None, :], sy2[c][None, :]
                cia = ia2[c][None, :]

                e0 = (cx2 - cx1) * (py - cy1) - (cy2 - cy1) * (px - cx1)
                e1 = (cx0 - cx2) * (py - cy2) - (cy0 - cy2) * (px - cx2)
                e2 = (cx1 - cx0) * (py - cy0) - (cy1 - cy0) * (px - cx0)

                inside = (e0 >= -1e-3) & (e1 >= -1e-3) & (e2 >= -1e-3)
                if not np.any(inside):
                    continue

                w0 = e0 * cia
                w1 = e1 * cia
                w2 = e2 * cia
                z_cand = 1.0 / np.maximum(w0 * iz0[c][None, :] + w1 * iz1[c][None, :] + w2 * iz2[c][None, :], 1e-12)
                z_cand = np.where(inside, z_cand, 1e12)

                loc_min_idx = np.argmin(z_cand, axis=1)
                loc_min_z = z_cand[np.arange(n_pix), loc_min_idx]
                upd = loc_min_z < best_z
                if np.any(upd):
                    u_pix = np.where(upd)[0]
                    u_tri = loc_min_idx[u_pix]
                    best_z[u_pix] = loc_min_z[u_pix]
                    best_t[u_pix] = c[u_tri]
                    best_w0[u_pix] = w0[u_pix, u_tri]
                    best_w1[u_pix] = w1[u_pix, u_tri]
                    best_w2[u_pix] = w2[u_pix, u_tri]

            th = ty1 - ty
            tw = tx1 - tx
            z_buf[ty:ty1, tx:tx1] = best_z.reshape(th, tw)
            tri_buf[ty:ty1, tx:tx1] = best_t.reshape(th, tw)
            w0_buf[ty:ty1, tx:tx1] = best_w0.reshape(th, tw)
            w1_buf[ty:ty1, tx:tx1] = best_w1.reshape(th, tw)
            w2_buf[ty:ty1, tx:tx1] = best_w2.reshape(th, tw)

    rgb = np.empty((rh, rw, 3), dtype=np.float64)
    rgb[:, :] = np.asarray(bg_rgb, dtype=np.float64)

    hit_mask = tri_buf >= 0
    if np.any(hit_mask):
        h_tri = tri_buf[hit_mask]
        hw0 = w0_buf[hit_mask][:, None]
        hw1 = w1_buf[hit_mask][:, None]
        hw2 = w2_buf[hit_mask][:, None]

        v0_i = k0[sel_s[h_tri]]
        v1_i = k1[sel_s[h_tri]]
        v2_i = k2[sel_s[h_tri]]

        wp = hw0 * all_v[v0_i] + hw1 * all_v[v1_i] + hw2 * all_v[v2_i]
        wn = hw0 * all_n[v0_i] + hw1 * all_n[v1_i] + hw2 * all_n[v2_i]
        ws = (hw0[:, 0] * all_s[v0_i] + hw1[:, 0] * all_s[v1_i] + hw2[:, 0] * all_s[v2_i])

        orig_tri = kept_idx[sel_s[h_tri]]
        shaded = _shade_pixels(
            world_pos=wp,
            normals=wn,
            scalars=ws,
            layer_ids=tri_layer[orig_tri],
            part_kind=tri_kind[orig_tri],
            eye=eye,
            mode=mode,
        )
        rgb[hit_mask] = shaded

    img_hi = Image.fromarray((np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8), mode="RGB")
    if supersample > 1:
        img = img_hi.resize((width, height), resample=Image.Resampling.LANCZOS)
    else:
        img = img_hi
    return img, eye, right, up, forward


def _project_single(
    pt: np.ndarray,
    eye: np.ndarray,
    right: np.ndarray,
    up: np.ndarray,
    forward: np.ndarray,
    width: int,
    height: int,
    fov_deg: float = 34.0,
) -> tuple[float, float]:
    sx, sy, _ = _project_points(pt[None, :], eye, right, up, forward, width, height, fov_deg=fov_deg)
    return float(sx[0]), float(sy[0])


def _vellum_paper_canvas(width: int, height: int) -> Image.Image:
    rng = np.random.default_rng(1490)
    base = np.array([243.0, 230.0, 206.0], dtype=np.float64)
    yy, xx = np.mgrid[0:height, 0:width]
    nx = (xx / width - 0.5) * 2.0
    ny = (yy / height - 0.5) * 2.0
    vignette = 1.0 - 0.09 * (nx * nx + ny * ny)
    grain = rng.normal(0.0, 2.2, size=(height, width))
    arr = np.clip(base[None, None, :] * vignette[:, :, None] + grain[:, :, None], 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def render_plate_01_davinci_sepia(
    asm_neutral: StudioAssembly,
    asm_flex: StudioAssembly,
    out_path: Path,
) -> dict[str, Any]:
    """Plate 01: Aged vellum Da Vinci sepia & sanguine chalk study with Vitruvian circle/square & COM."""
    w, h = 1800, 1200
    canvas = _vellum_paper_canvas(w, h)
    vellum_rgb = (243 / 255.0, 230 / 255.0, 206 / 255.0)

    # Left panel: Vitruvian Neutral half-surface (screen-left x>=-2) + half-ecorche/bone cutaway (screen-right x<=+2)
    pw, ph = 740, 950
    ox, oy = 70, 170
    meshes_l3_l = [m for m in asm_neutral.layers[3]]
    meshes_l12_r = [
        m for m in list(asm_neutral.layers[1]) + list(asm_neutral.layers[2])
        if m.part_name != "auxetic_4d_thorax_shell"
    ]
    target_n, dist_n = _fit_camera_distance(meshes_l3_l, 0.0, 0.03, pw * 2, ph * 2, fill_ratio=0.70)

    img_surf, eye_n, r_n, u_n, f_n = _rasterize_meshes(
        meshes_l3_l,
        pw,
        ph,
        vellum_rgb,
        0.0,
        0.03,
        mode="sepia",
        target=target_n,
        distance_mm=dist_n,
        x_clip_range=(-2.0, 500.0),
    )
    img_eco, _, _, _, _ = _rasterize_meshes(
        meshes_l12_r,
        pw,
        ph,
        vellum_rgb,
        0.0,
        0.03,
        mode="sepia",
        target=target_n,
        distance_mm=dist_n,
        x_clip_range=(-500.0, 2.0),
    )
    arr_surf = np.asarray(img_surf)
    arr_eco = np.asarray(img_eco)
    mid_x = pw // 2
    combined_left = arr_surf.copy()
    combined_left[:, mid_x:] = arr_eco[:, mid_x:]
    left_img = Image.fromarray(combined_left, mode="RGB")

    # Right panel: Contrapposto Flex 3/4 study (Osteology + Layer 2 sanguine ecorche)
    rw, rh = 620, 950
    rx0, ry0 = 1110, 170
    meshes_flex = [
        m for m in list(asm_flex.layers[1]) + list(asm_flex.layers[2])
        if m.part_name != "auxetic_4d_thorax_shell"
    ]
    target_f, dist_f = _fit_camera_distance(asm_flex.layers[3], 0.56, 0.14, rw * 2, rh * 2, fill_ratio=0.78)
    right_img, eye_f, r_f, u_f, f_f = _rasterize_meshes(
        meshes_flex,
        rw,
        rh,
        vellum_rgb,
        0.56,
        0.14,
        mode="sepia",
        target=target_f,
        distance_mm=dist_f,
    )

    canvas.paste(left_img, (ox, oy))
    canvas.paste(right_img, (rx0, ry0))

    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(34, bold=True)
    f_sub = _load_font(19, bold=False)
    f_lbl = _load_font(15, bold=True)
    f_small = _load_font(15, bold=False)

    ink = (56, 34, 20)
    sanguine = (158, 52, 38)
    gold_ink = (138, 96, 36)

    # Folio frame
    draw.rectangle([24, 24, w - 24, h - 24], outline=ink, width=3)
    draw.rectangle([34, 34, w - 34, h - 34], outline=gold_ink, width=1)
    draw.text((54, 48), "ZOE DA VINCI ATELIER - PLATE I: VITRUVIAN SEPIA & SANGUINE CHALK STUDY", fill=ink, font=f_title)
    draw.text(
        (54, 92),
        f"Contract: {CONTRACT_ID} | Lead: Tetra (1,0) | Support: Zoe (0,0) | Plates: Gemma (0,-1) | Creative Intelligence (advisory_only=True)",
        fill=sanguine,
        font=f_sub,
    )

    # Vitruvian square & circle around Left neutral figure
    lm_n = asm_neutral.landmarks_mm
    p_top = _project_single(np.asarray(lm_n["cranial_vertex"]), eye_n, r_n, u_n, f_n, pw, ph)
    p_bot = _project_single(np.asarray(lm_n["sole_L"]), eye_n, r_n, u_n, f_n, pw, ph)
    stature_px = abs(p_bot[1] - p_top[1])
    cx_v = ox + pw * 0.5
    top_y = oy + p_top[1]
    bot_y = oy + p_bot[1]
    half_sq = 0.5 * stature_px
    draw.rectangle([cx_v - half_sq, top_y, cx_v + half_sq, bot_y], outline=sanguine, width=2)

    p_navel = _project_single(np.array([0.0, 0.0, -78.0]), eye_n, r_n, u_n, f_n, pw, ph)
    nav_x, nav_y = ox + p_navel[0], oy + p_navel[1]
    rad_px = abs(bot_y - nav_y) * 1.03
    draw.ellipse([nav_x - rad_px, nav_y - rad_px, nav_x + rad_px, nav_y + rad_px], outline=gold_ink, width=2)

    # 8-head horizontal Vitruvian grid lines across left panel
    head_step = stature_px / 8.0
    for k in range(9):
        yk = top_y + k * head_step
        draw.line([(ox + 45, yk), (ox + pw - 45, yk)], fill=(155, 128, 96), width=1)
        draw.text((ox - 28, yk - 8), f"{k}H", fill=ink, font=f_small)

    # COM plumb line on Left and Right panels
    for lm, eye, r_v, u_v, f_v, px0, py0, pan_w, pan_h in (
        (lm_n, eye_n, r_n, u_n, f_n, ox, oy, pw, ph),
        (asm_flex.landmarks_mm, eye_f, r_f, u_f, f_f, rx0, ry0, rw, rh),
    ):
        com_s = _project_single(np.asarray(lm["overall_com"]), eye, r_v, u_v, f_v, pan_w, pan_h)
        plumb_s = _project_single(np.asarray(lm["plumb_line_base"]), eye, r_v, u_v, f_v, pan_w, pan_h)
        cx0, cy0 = px0 + com_s[0], py0 + com_s[1]
        bx0, by0 = px0 + plumb_s[0], py0 + plumb_s[1]
        for y_dash in range(int(cy0), int(by0), 12):
            draw.line([(cx0, y_dash), (cx0, min(y_dash + 7, int(by0)))], fill=sanguine, width=2)
        draw.ellipse([cx0 - 6, cy0 - 6, cx0 + 6, cy0 + 6], fill=sanguine, outline=ink)

    # Landmark callouts cleanly placed outside Vitruvian circle with parchment label boxes
    right_col_x = int(nav_x + rad_px + 18)
    callouts = [
        ("cranial_vertex", "Cranium (MNI152)", right_col_x, int(top_y - 26)),
        ("clavicle_L", "Clavicle & Manubrium", right_col_x, int(top_y + 1.05 * head_step)),
        ("acromion_L", "Deltoid / Acromion", right_col_x, int(top_y + 1.65 * head_step)),
        ("biceps_origin_L", "Biceps / Brachialis", right_col_x, int(top_y + 2.25 * head_step)),
        ("iliac_crest_ant_L", "Iliac Crest", right_col_x, int(top_y + 3.45 * head_step)),
        ("patella_L", "Patella & Quadriceps", right_col_x, int(top_y + 5.95 * head_step)),
        ("overall_com", "Mass COM Plumb", 52, 202),
    ]
    for lm_key, label, box_x, box_y in callouts:
        pt = np.asarray(lm_n[lm_key], dtype=np.float64)
        sx, sy = _project_single(pt, eye_n, r_n, u_n, f_n, pw, ph)
        px, py = ox + sx, oy + sy
        bbox = draw.textbbox((0, 0), label, font=f_lbl)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad_x, pad_y = 8, 5
        rx1, ry1 = box_x + tw + 2 * pad_x, box_y + th + 2 * pad_y
        anchor_x = box_x if box_x > cx_v else rx1
        anchor_y = 0.5 * (box_y + ry1)
        draw.line([(px, py), (anchor_x, anchor_y)], fill=ink, width=2)
        draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=gold_ink, outline=ink)
        draw.rectangle([box_x, box_y, rx1, ry1], fill=(246, 236, 216), outline=gold_ink, width=1)
        draw.text((box_x + pad_x, box_y + pad_y - 1), label, fill=ink, font=f_lbl)

    draw.rectangle([ox, oy, ox + pw, oy + ph], outline=(168, 142, 108), width=1)
    draw.rectangle([rx0, ry0, rx0 + rw, ry0 + rh], outline=(168, 142, 108), width=1)
    draw.text((ox, 1142), "Fig 1A. Vitruvian Neutral: Plaster Envelope (L) / Sanguine Ecorche Cutaway (R)", fill=ink, font=f_sub)
    fig1b_text = "Fig 1B. Contrapposto Flex: Articulated Armature + Muscle Belly Study"
    fig1b_w = draw.textbbox((0, 0), fig1b_text, font=f_sub)[2]
    fig1b_x = min(int(rx0 + 0.5 * (rw - fig1b_w)), int(rx0 + rw - fig1b_w))
    draw.text((fig1b_x, 1142), fig1b_text, fill=ink, font=f_sub)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {"path": str(out_path), "width": w, "height": h, "bytes": out_path.stat().st_size}


def render_plate_02_clay_maquette(
    asm_flex: StudioAssembly,
    out_path: Path,
) -> dict[str, Any]:
    """Plate 02: Gallery charcoal cyclorama 4-view archival plaster / limestone bisque maquette."""
    w, h = 1800, 1200
    cyclorama_rgb = (18 / 255.0, 16 / 255.0, 15 / 255.0)
    canvas = Image.new("RGB", (w, h), (18, 16, 15))

    meshes = list(asm_flex.layers[3])
    views = [
        ("Anterior View (0 deg)", 0.0, 0.04, 45),
        ("Three-Quarter Chiaroscuro (34 deg)", 0.58, 0.14, 465),
        ("Posterior Dorsal (Scapulae & Furrow)", math.pi, 0.06, 885),
        ("Lateral Profile (90 deg)", math.pi * 0.5, 0.04, 1305),
    ]
    pw, ph = 420, 960
    target, dist = _fit_camera_distance(meshes, 0.58, 0.14, pw * 2, ph * 2, fill_ratio=0.84)

    p_top_y = None
    p_bot_y = None
    for idx, (label, az, el, x0) in enumerate(views):
        panel_img, eye, r_v, u_v, f_v = _rasterize_meshes(
            meshes,
            pw,
            ph,
            cyclorama_rgb,
            az,
            el,
            mode="clay",
            target=target,
            distance_mm=dist,
        )
        canvas.paste(panel_img, (x0, 145))
        if idx == 0:
            s_top = _project_single(np.asarray(asm_flex.landmarks_mm["cranial_vertex"]), eye, r_v, u_v, f_v, pw, ph)
            s_bot = _project_single(np.asarray(asm_flex.landmarks_mm["sole_R"]), eye, r_v, u_v, f_v, pw, ph)
            p_top_y = 145 + s_top[1]
            p_bot_y = 145 + s_bot[1]

    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(34, bold=True)
    f_sub = _load_font(19, bold=False)
    f_lbl = _load_font(17, bold=True)
    ivory = (238, 232, 222)
    bisque = (203, 187, 168)
    muted = (156, 146, 134)

    draw.rectangle([20, 20, w - 20, h - 20], outline=(56, 50, 46), width=2)
    draw.text((48, 42), "ZOE DA VINCI ATELIER - PLATE II: FOUR-VIEW ARCHIVAL PLASTER MAQUETTE", fill=ivory, font=f_title)
    draw.text(
        (48, 88),
        f"Pose: {asm_flex.pose.name} | Limestone Bisque Matte Finish ({asm_flex.metrics['layer3']['total_triangles']:,} tris) | Watertight: {asm_flex.metrics['layer3']['all_watertight']}",
        fill=bisque,
        font=f_sub,
    )

    for label, _, _, x0 in views:
        draw.rectangle([x0, 145, x0 + pw, 145 + ph], outline=(44, 40, 37), width=1)
        draw.text((x0 + 18, 1118), label, fill=ivory, font=f_lbl)

    # 8-head Vitruvian scale bar on right margin
    if p_top_y is not None and p_bot_y is not None:
        sb_x = 1742
        draw.line([(sb_x, p_top_y), (sb_x, p_bot_y)], fill=bisque, width=3)
        head_px = abs(p_bot_y - p_top_y) / 8.0
        for k in range(9):
            yk = p_top_y + k * head_px
            draw.line([(sb_x - 10, yk), (sb_x + 10, yk)], fill=bisque, width=2)
            draw.text((sb_x - 42, yk - 9), f"{k}H", fill=muted, font=f_sub)
        stature_mm = asm_flex.metrics["layer1"]["full_stature_mm"]
        draw.text((1385, 1152), f"Vitruvian Stature: {stature_mm:.1f} mm (8.0 heads)", fill=bisque, font=f_sub)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {"path": str(out_path), "width": w, "height": h, "bytes": out_path.stat().st_size}


def render_plate_03_anatomical_ecorche(
    asm_neutral: StudioAssembly,
    asm_flex: StudioAssembly,
    out_path: Path,
) -> dict[str, Any]:
    """Plate 03: Layer 1 Osteology vs Layer 2 Fibrous Ecorche (Neutral, Contrapposto, Dorsal) + strain metrics."""
    w, h = 1800, 1200
    bg_rgb = (24 / 255.0, 22 / 255.0, 28 / 255.0)
    canvas = Image.new("RGB", (w, h), (24, 22, 28))

    pw, ph = 415, 920
    meshes_l1 = list(asm_flex.layers[1])
    meshes_l2_n = [
        m for m in list(asm_neutral.layers[1]) + list(asm_neutral.layers[2])
        if m.part_name != "auxetic_4d_thorax_shell"
    ]
    meshes_l2_f = [
        m for m in list(asm_flex.layers[1]) + list(asm_flex.layers[2])
        if m.part_name != "auxetic_4d_thorax_shell"
    ]
    target, dist = _fit_camera_distance(meshes_l2_f, 0.35, 0.10, pw * 2, ph * 2, fill_ratio=0.84)

    panels = [
        ("Layer 1: Osteology + CAD", meshes_l1, 0.25, 0.08, 45),
        ("Layer 2: Vitruvian Neutral", meshes_l2_n, 0.0, 0.05, 475),
        ("Layer 2: Contrapposto Anterior", meshes_l2_f, 0.38, 0.12, 905),
        ("Layer 2: Contrapposto Dorsal", meshes_l2_f, math.pi + 0.32, 0.10, 1335),
    ]
    for _, p_meshes, az, el, x0 in panels:
        img, _, _, _, _ = _rasterize_meshes(
            p_meshes,
            pw,
            ph,
            bg_rgb,
            az,
            el,
            mode="ecorche",
            target=target,
            distance_mm=dist,
        )
        canvas.paste(img, (x0, 145))

    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(34, bold=True)
    f_sub = _load_font(18, bold=False)
    f_lbl = _load_font(17, bold=True)
    ivory = (244, 236, 226)
    amber = (232, 186, 98)

    draw.rectangle([20, 20, w - 20, h - 20], outline=(82, 66, 76), width=2)
    draw.text((48, 42), "ZOE DA VINCI ATELIER - PLATE III: OSTEOLOGY VS FIBROUS ECORCHE MYOLOGY", fill=ivory, font=f_title)
    l1m = asm_flex.metrics["layer1"]
    l2m = asm_flex.metrics["layer2"]
    draw.text(
        (48, 88),
        (
            f"Layer 1: {l1m['part_count']} watertight parts | Layer 2: {l2m['part_count']} fibrous bellies | "
            f"Volume Conservation Max Err: {l2m['max_volume_rel_error']*100:.2f}% (<= 3.0%) | Load L2 Delta: {l2m['load_l2_delta_mm']:.2f} mm"
        ),
        fill=amber,
        font=f_sub,
    )

    for title, _, _, _, x0 in panels:
        draw.rectangle([x0, 145, x0 + pw, 145 + ph], outline=(62, 54, 64), width=1)
        draw.text((x0 + 18, 1078), title, fill=ivory, font=f_lbl)

    # Signed Strain Colorbar at bottom
    bar_x0, bar_y0, bar_w, bar_h = 48, 1126, 620, 24
    s_vals = np.linspace(-1.0, 1.0, bar_w)
    c_vals = (_strain_colormap(s_vals) * 255.0).astype(np.uint8)
    bar_arr = np.repeat(c_vals[None, :, :], bar_h, axis=0)
    canvas.paste(Image.fromarray(bar_arr, mode="RGB"), (bar_x0, bar_y0))
    draw.rectangle([bar_x0, bar_y0, bar_x0 + bar_w, bar_y0 + bar_h], outline=ivory, width=1)
    draw.text((bar_x0, 1155), "-1.0 Stretch (Cobalt)", fill=(130, 178, 245), font=f_sub)
    draw.text((bar_x0 + 265, 1155), "0.0 Neutral", fill=amber, font=f_sub)
    draw.text((bar_x0 + 445, 1155), "+1.0 Flex (Crimson)", fill=(242, 115, 125), font=f_sub)

    draw.text(
        (720, 1134),
        "Agonist/Antagonist Pairs: Biceps vs Triceps, Rectus Abdominis vs Erector Spinae, Quadriceps vs Hamstrings",
        fill=ivory,
        font=f_sub,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {"path": str(out_path), "width": w, "height": h, "bytes": out_path.stat().st_size}


def render_plate_04_draped_comparison(
    asm_flex: StudioAssembly,
    asm_dyn: StudioAssembly,
    out_path: Path,
) -> dict[str, Any]:
    """Plate 04: Warm gallery cyclorama comparison of limestone bisque surface vs raw Belgian ecru linen mantle."""
    w, h = 1800, 1200
    cyclorama_rgb = (18 / 255.0, 16 / 255.0, 15 / 255.0)
    canvas = Image.new("RGB", (w, h), (18, 16, 15))

    pw, ph = 420, 960
    l3_only = list(asm_flex.layers[3])
    l3_l4_flex = list(asm_flex.layers[3]) + list(asm_flex.layers[4])
    l3_l4_dyn = list(asm_dyn.layers[3]) + list(asm_dyn.layers[4])
    target, dist = _fit_camera_distance(l3_l4_flex, 0.45, 0.14, pw * 2, ph * 2, fill_ratio=0.84)

    img1, _, _, _, _ = _rasterize_meshes(l3_only, pw, ph, cyclorama_rgb, 0.45, 0.14, mode="studio", target=target, distance_mm=dist)
    img2, _, _, _, _ = _rasterize_meshes(l3_l4_flex, pw, ph, cyclorama_rgb, 0.0, 0.06, mode="studio", target=target, distance_mm=dist, cull_closed=True)
    img3, _, _, _, _ = _rasterize_meshes(l3_l4_dyn, pw, ph, cyclorama_rgb, 0.56, 0.14, mode="studio", target=target, distance_mm=dist, cull_closed=True)

    canvas.paste(img1, (40, 145))
    canvas.paste(img2, (480, 145))
    canvas.paste(img3, (920, 145))

    # Analytical Matplotlib inset: Clearance & Fold Curvature Distribution (Editorial Charcoal + Ecru/Bisque)
    cloth_flex = asm_flex.layers[4][0]
    tree, surf_pts, surf_norms = _build_layer3_collision_field(asm_flex.layers[3], include_centroids=True)
    dists, idx = tree.query(cloth_flex.vertices_mm)
    signed = np.einsum("ij,ij->i", cloth_flex.vertices_mm - surf_pts[idx], surf_norms[idx])
    clearances = np.where(signed >= 0.0, dists, -dists)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(4.0, 8.6), dpi=100, facecolor="#12100F")
    for ax in (ax1, ax2):
        ax.set_facecolor("#191614")
        for spine in ax.spines.values():
            spine.set_color("#3E3834")
        ax.tick_params(colors="#DDD3C5", labelsize=9)

    ax1.hist(clearances, bins=28, color="#CBBBA8", edgecolor="#12100F", alpha=0.90)
    ax1.axvline(1.5, color="#B85D4E", linestyle="--", linewidth=1.8, label="Min Gate 1.5 mm")
    ax1.axvline(float(np.min(clearances)), color="#ECE5D8", linestyle="-", linewidth=1.6, label=f"Observed Min {np.min(clearances):.2f} mm")
    ax1.set_title("Layer 4 Collision Clearance (mm)", color="#EEE8DE", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Signed Clearance over Layer 3 (mm)", color="#CBBBA8", fontsize=9)
    ax1.set_ylabel("Cloth Vertices", color="#CBBBA8", fontsize=9)
    ax1.legend(facecolor="#12100F", edgecolor="#3E3834", labelcolor="#EEE8DE", fontsize=8)

    fold_vals = cloth_flex.scalar_field if cloth_flex.scalar_field is not None else np.zeros(10)
    ax2.hist(fold_vals, bins=24, color="#ECE5D8", edgecolor="#12100F", alpha=0.88)
    ax2.set_title("Normalized Catenary Fold Curvature", color="#EEE8DE", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Laplacian Fold Energy [0..1]", color="#CBBBA8", fontsize=9)
    ax2.set_ylabel("Cloth Vertices", color="#CBBBA8", fontsize=9)

    fig.tight_layout(pad=1.6)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    inset_img = Image.open(buf).convert("RGB").resize((400, 860), resample=Image.Resampling.LANCZOS)
    canvas.paste(inset_img, (1360, 145))

    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(34, bold=True)
    f_sub = _load_font(18, bold=False)
    f_lbl = _load_font(17, bold=True)
    ivory = (238, 232, 222)
    bisque = (203, 187, 168)

    draw.rectangle([20, 20, w - 20, h - 20], outline=(56, 50, 46), width=2)
    draw.text((48, 42), "ZOE DA VINCI ATELIER - PLATE IV: ARCHIVAL PLASTER VS ECRU LINEN MANTLE", fill=ivory, font=f_title)
    l4m = asm_flex.metrics["layer4"]
    l4d = asm_dyn.metrics["layer4"]
    draw.text(
        (48, 88),
        (
            f"Raw Belgian Ecru Linen ({l4m['total_vertices']} verts, {l4m['total_triangles']} tris) | "
            f"Contrapposto Min Clearance: {l4m['min_clearance_mm']:.2f} mm | Dynamic Reach Min Clearance: {l4d['min_clearance_mm']:.2f} mm | "
            f"4D Auxetic Hem Phi: {asm_flex.pose.auxetic_phi:.4f}"
        ),
        fill=bisque,
        font=f_sub,
    )

    for title, x0 in (
        ("Layer 3: Limestone Bisque (3/4)", 40),
        ("Layer 4: Ecru Linen (Anterior)", 480),
        ("Layer 4: Dynamic Reach (3/4)", 920),
    ):
        draw.rectangle([x0, 145, x0 + pw, 145 + ph], outline=(44, 40, 37), width=1)
        draw.text((x0 + 18, 1118), title, fill=ivory, font=f_lbl)
    draw.text((1365, 1020), f"Fold Energy Ratio: {l4m['fold_energy_ratio']:.4f}", fill=bisque, font=f_lbl)
    draw.text((1365, 1052), f"Auxetic Hem Scale: {1.0 + 0.08 * (asm_flex.pose.auxetic_phi - 0.5):.4f}", fill=ivory, font=f_sub)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {"path": str(out_path), "width": w, "height": h, "bytes": out_path.stat().st_size}


def render_overview_svg(
    asm_flex: StudioAssembly,
    out_path: Path,
) -> dict[str, Any]:
    """Render Gemma (0, -1) lightweight SVG architecture overview plate."""
    l1m = asm_flex.metrics["layer1"]
    l2m = asm_flex.metrics["layer2"]
    l3m = asm_flex.metrics["layer3"]
    l4m = asm_flex.metrics["layer4"]

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 760" width="1280" height="760" role="img" aria-label="Zoe Da Vinci 4-Layer Atelier Architecture Overview">
  <rect width="1280" height="760" fill="#141820"/>
  <rect x="18" y="18" width="1244" height="724" rx="14" fill="#19202C" stroke="#C59B4E" stroke-width="2"/>
  <text x="46" y="64" fill="#F4ECE0" font-family="Georgia, serif" font-size="28" font-weight="bold">ZOE DA VINCI 4-LAYER ATELIER ARCHITECTURE ({CONTRACT_ID})</text>
  <text x="46" y="94" fill="#D9B46A" font-family="monospace" font-size="14">Gemma (0, -1) Vector Overview | Lead: Tetra (1, 0) | Support: Zoe (0, 0) | Verifier: Mono (2, -1) | Brand: Creative Intelligence</text>

  <!-- Upstream CAD Box -->
  <rect x="46" y="130" width="210" height="430" rx="10" fill="#1E2736" stroke="#38BDF8" stroke-width="2"/>
  <text x="151" y="166" text-anchor="middle" fill="#7DD3FC" font-family="sans-serif" font-size="16" font-weight="bold">UPSTREAM CAD</text>
  <text x="151" y="190" text-anchor="middle" fill="#CBD5E1" font-family="monospace" font-size="12">zoe-morphogenesis/v1</text>
  <text x="64" y="232" fill="#E2E8F0" font-family="monospace" font-size="12">- 7 STL/URDF/MJCF links</text>
  <text x="64" y="258" fill="#E2E8F0" font-family="monospace" font-size="12">- MNI152 cranial bay</text>
  <text x="64" y="284" fill="#E2E8F0" font-family="monospace" font-size="12">- Auxetic 4D thorax</text>
  <text x="64" y="310" fill="#E2E8F0" font-family="monospace" font-size="12">- Snelson tensegrity</text>
  <text x="64" y="336" fill="#E2E8F0" font-family="monospace" font-size="12">- Compliant spine</text>
  <text x="64" y="362" fill="#E2E8F0" font-family="monospace" font-size="12">- Bilateral gripper split</text>
  <text x="64" y="405" fill="#93C5FD" font-family="monospace" font-size="12">Mode: {asm_flex.input_bundle.source_mode}</text>
  <text x="64" y="432" fill="#93C5FD" font-family="monospace" font-size="12">Mass: {l1m['total_urdf_mass_kg']:.4f} kg</text>
  <text x="64" y="458" fill="#93C5FD" font-family="monospace" font-size="12">Stature: {l1m['full_stature_mm']:.1f} mm</text>

  <!-- Arrows -->
  <line x1="256" y1="345" x2="296" y2="345" stroke="#D9B46A" stroke-width="3"/>
  <polygon points="296,338 310,345 296,352" fill="#D9B46A"/>

  <!-- 4 Layers Stack -->
  <rect x="310" y="130" width="215" height="430" rx="10" fill="#232934" stroke="#E0D2B6" stroke-width="2"/>
  <text x="417" y="166" text-anchor="middle" fill="#F0E4CC" font-family="sans-serif" font-size="16" font-weight="bold">LAYER 1: OSTEOLOGY</text>
  <text x="328" y="206" fill="#E2E8F0" font-family="monospace" font-size="12">Parts: {l1m['part_count']} watertight</text>
  <text x="328" y="234" fill="#E2E8F0" font-family="monospace" font-size="12">Tris: {l1m['total_triangles']:,}</text>
  <text x="328" y="262" fill="#E2E8F0" font-family="monospace" font-size="12">Frames: 17 articulated</text>
  <text x="328" y="290" fill="#E2E8F0" font-family="monospace" font-size="12">Canon: 8.0 heads</text>
  <text x="328" y="318" fill="#E2E8F0" font-family="monospace" font-size="12">COM plumb-line Z=-424</text>

  <line x1="525" y1="345" x2="548" y2="345" stroke="#D9B46A" stroke-width="3"/>
  <polygon points="548,338 560,345 548,352" fill="#D9B46A"/>

  <rect x="560" y="130" width="215" height="430" rx="10" fill="#2A1D21" stroke="#D9534F" stroke-width="2"/>
  <text x="667" y="166" text-anchor="middle" fill="#FCA5A5" font-family="sans-serif" font-size="16" font-weight="bold">LAYER 2: ECORCHE</text>
  <text x="578" y="206" fill="#F3E8E8" font-family="monospace" font-size="12">Muscles: {l2m['part_count']} bellies</text>
  <text x="578" y="234" fill="#F3E8E8" font-family="monospace" font-size="12">Tris: {l2m['total_triangles']:,}</text>
  <text x="578" y="262" fill="#F3E8E8" font-family="monospace" font-size="12">Vol Err: {l2m['max_volume_rel_error']*100:.2f}%</text>
  <text x="578" y="290" fill="#F3E8E8" font-family="monospace" font-size="12">Load dL2: {l2m['load_l2_delta_mm']:.2f} mm</text>
  <text x="578" y="318" fill="#F3E8E8" font-family="monospace" font-size="12">Fibrous striation map</text>

  <line x1="775" y1="345" x2="798" y2="345" stroke="#D9B46A" stroke-width="3"/>
  <polygon points="798,338 810,345 798,352" fill="#D9B46A"/>

  <rect x="810" y="130" width="215" height="430" rx="10" fill="#28221E" stroke="#D5B9A2" stroke-width="2"/>
  <text x="917" y="166" text-anchor="middle" fill="#F5DFCD" font-family="sans-serif" font-size="16" font-weight="bold">LAYER 3: SURFACE</text>
  <text x="828" y="206" fill="#EFE4DA" font-family="monospace" font-size="12">Method: Kuhn-6-Tet MT</text>
  <text x="828" y="234" fill="#EFE4DA" font-family="monospace" font-size="12">Tris: {l3m['total_triangles']:,}</text>
  <text x="828" y="262" fill="#EFE4DA" font-family="monospace" font-size="12">Watertight: {l3m['all_watertight']}</text>
  <text x="828" y="290" fill="#EFE4DA" font-family="monospace" font-size="12">Clearance: {l3m['min_clearance_mm']:.2f} mm</text>
  <text x="828" y="318" fill="#EFE4DA" font-family="monospace" font-size="12">Taubin smooth + SDF</text>

  <line x1="1025" y1="345" x2="1048" y2="345" stroke="#D9B46A" stroke-width="3"/>
  <polygon points="1048,338 1060,345 1048,352" fill="#D9B46A"/>

  <rect x="1060" y="130" width="174" height="430" rx="10" fill="#262520" stroke="#E9DFCB" stroke-width="2"/>
  <text x="1147" y="166" text-anchor="middle" fill="#FAF3E5" font-family="sans-serif" font-size="15" font-weight="bold">LAYER 4: DRAPERY</text>
  <text x="1074" y="206" fill="#EFEAE0" font-family="monospace" font-size="11">Verlet/PBD Mantle</text>
  <text x="1074" y="234" fill="#EFEAE0" font-family="monospace" font-size="11">Tris: {l4m['total_triangles']:,}</text>
  <text x="1074" y="262" fill="#EFEAE0" font-family="monospace" font-size="11">Clear: {l4m['min_clearance_mm']:.2f} mm</text>
  <text x="1074" y="290" fill="#EFEAE0" font-family="monospace" font-size="11">Aux Phi: {asm_flex.pose.auxetic_phi:.3f}</text>
  <text x="1074" y="318" fill="#EFEAE0" font-family="monospace" font-size="11">Double-sided cloth</text>

  <!-- Constitutional & Council Footer -->
  <rect x="46" y="586" width="1188" height="130" rx="10" fill="#131720" stroke="#475569" stroke-width="1.5"/>
  <text x="68" y="618" fill="#E8C059" font-family="sans-serif" font-size="15" font-weight="bold">9-SISTER HONEYCOMB COUNCIL &amp; CONSTITUTIONAL INVARIANTS (CNSA 2.0 SEALED)</text>
  <text x="68" y="648" fill="#E2E8F0" font-family="monospace" font-size="13">Lead: {COUNCIL_ROLES['lead']['sister']} (1,0) | Support: {COUNCIL_ROLES['support']['sister']} (0,0) Creative Intelligence | Verifier: {COUNCIL_ROLES['verifier']['sister']} (2,-1) | Plates: {COUNCIL_ROLES['plates']['sister']} (0,-1)</text>
  <text x="68" y="676" fill="#94A3B8" font-family="monospace" font-size="12">advisory_only={CONSTITUTIONAL_FLAGS['advisory_only']} | clinical_action_authorized={CONSTITUTIONAL_FLAGS['clinical_action_authorized']} | cure_claim={CONSTITUTIONAL_FLAGS['cure_claim']} | sentience_claimed={CONSTITUTIONAL_FLAGS['sentience_claimed']} | zoe_clone_claimed={CONSTITUTIONAL_FLAGS['zoe_clone_claimed']}</text>
  <text x="68" y="700" fill="#94A3B8" font-family="monospace" font-size="12">Exports: OBJ/MTL, Binary STL, glTF 2.0 / GLB, OpenUSD (.usda), Blender 4.x (.py), Zero-CDN WebGL2 Viewer | cloud_tokens_used=0</text>
</svg>
'''
    violations = check_no_em_dash_or_ai_branding(svg, _path=out_path.name)
    if violations:
        raise ValueError(f"SVG overview failed hygiene check: {violations}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return {"path": str(out_path), "bytes": out_path.stat().st_size}


def render_all_plates(
    assemblies: dict[str, StudioAssembly],
    evidence_dir: Path,
    viewer_plates_dir: Path | None = None,
) -> dict[str, Any]:
    """Render all 4 PNG visual plates + Gemma SVG overview into evidence/ and mirror to viewer/assets/plates/."""
    evidence_dir.mkdir(parents=True, exist_ok=True)
    asm_neutral = assemblies["vitruvian_neutral"]
    asm_flex = assemblies["contrapposto_flex"]
    asm_dyn = assemblies["dynamic_reach"]

    results = {
        "plate_01_davinci_sepia_chalk.png": render_plate_01_davinci_sepia(
            asm_neutral, asm_flex, evidence_dir / "plate_01_davinci_sepia_chalk.png"
        ),
        "plate_02_clay_maquette.png": render_plate_02_clay_maquette(
            asm_flex, evidence_dir / "plate_02_clay_maquette.png"
        ),
        "plate_03_anatomical_ecorche.png": render_plate_03_anatomical_ecorche(
            asm_neutral, asm_flex, evidence_dir / "plate_03_anatomical_ecorche.png"
        ),
        "plate_04_draped_comparison.png": render_plate_04_draped_comparison(
            asm_flex, asm_dyn, evidence_dir / "plate_04_draped_comparison.png"
        ),
        "zoe_atelier_overview.svg": render_overview_svg(
            asm_flex, evidence_dir / "zoe_atelier_overview.svg"
        ),
    }

    if viewer_plates_dir is not None:
        viewer_plates_dir.mkdir(parents=True, exist_ok=True)
        for fname in results:
            shutil.copy2(evidence_dir / fname, viewer_plates_dir / fname)

    return results
