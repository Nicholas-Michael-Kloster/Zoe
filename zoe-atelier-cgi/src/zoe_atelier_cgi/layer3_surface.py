"""Layer 3: Continuous seamless full-figure slender Renaissance SDF + vectorized Kuhn Marching Tetrahedra."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree

from .constants import (
    CONSTITUTIONAL_FLAGS,
    LayerMesh,
    MorphogenesisInputBundle,
    PoseState,
)
from .morphogenesis_io import (
    compute_signed_volume_mm3,
    compute_surface_area_mm2,
    compute_vertex_normals,
    is_watertight_manifold,
)

# 6 Kuhn tetrahedra partitioning unit cube corners (dx, dy, dz) in {0, 1}^3
# Corner index mapping: idx = dx * 4 + dy * 2 + dz
_CUBE_CORNERS = np.array(
    [
        [0, 0, 0],  # 0: c0
        [1, 0, 0],  # 1: c1
        [1, 1, 0],  # 2: c2
        [0, 1, 0],  # 3: c3
        [0, 0, 1],  # 4: c4
        [1, 0, 1],  # 5: c5
        [1, 1, 1],  # 6: c6
        [0, 1, 1],  # 7: c7
    ],
    dtype=np.int64,
)

# Each tetrahedron (p0, p1, p2, p3) has det([p1-p0, p2-p0, p3-p0]) = +1 > 0
_KUHN_TETS = np.array(
    [
        [0, 1, 2, 6],
        [0, 2, 3, 6],
        [0, 3, 7, 6],
        [0, 7, 4, 6],
        [0, 4, 5, 6],
        [0, 5, 1, 6],
    ],
    dtype=np.int64,
)

# Even-permutation canonical corner orders (a, b, c, d) for each 4-bit inside mask (1..14)
_MT_CASE_TABLE: dict[int, tuple[tuple[int, int], ...]] = {
    1: ((0, 1), (0, 2), (0, 3)),
    2: ((1, 0), (1, 3), (1, 2)),
    4: ((2, 0), (2, 1), (2, 3)),
    8: ((3, 0), (3, 2), (3, 1)),
    14: ((0, 1), (0, 3), (0, 2)),
    13: ((1, 0), (1, 2), (1, 3)),
    11: ((2, 0), (2, 3), (2, 1)),
    7: ((3, 0), (3, 1), (3, 2)),
    3: ((0, 2), (0, 3), (1, 3), (0, 2), (1, 3), (1, 2)),
    5: ((0, 3), (0, 1), (2, 1), (0, 3), (2, 1), (2, 3)),
    9: ((0, 1), (0, 2), (3, 2), (0, 1), (3, 2), (3, 1)),
    6: ((1, 0), (1, 3), (2, 3), (1, 0), (2, 3), (2, 0)),
    10: ((1, 2), (1, 0), (3, 0), (1, 2), (3, 0), (3, 2)),
    12: ((2, 0), (2, 1), (3, 1), (2, 0), (3, 1), (3, 0)),
}


def _smin(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    """Polynomial smooth minimum (C1 continuous organic blending)."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def _smax(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    """Polynomial smooth maximum for subtle anatomical hollows/grooves."""
    return -_smin(-a, -b, k)


def _sd_capsule(
    pts: np.ndarray,
    a_xyz: tuple[float, float, float],
    b_xyz: tuple[float, float, float],
    r0: float,
    r1: float,
) -> np.ndarray:
    """Tapered capsule SDF in local coordinates."""
    a = np.asarray(a_xyz, dtype=np.float64)
    b = np.asarray(b_xyz, dtype=np.float64)
    ba = b - a
    ba_dot = max(float(np.dot(ba, ba)), 1e-12)
    pa = pts - a[None, :]
    t = np.clip((pa @ ba) / ba_dot, 0.0, 1.0)
    proj = pa - t[:, None] * ba[None, :]
    return np.linalg.norm(proj, axis=1) - (r0 + t * (r1 - r0))


def _sd_ellipsoid(
    pts: np.ndarray,
    center: tuple[float, float, float],
    radii: tuple[float, float, float],
) -> np.ndarray:
    """Inigo Quilez approximate ellipsoid SDF in local coordinates."""
    c = np.asarray(center, dtype=np.float64)
    r = np.asarray(radii, dtype=np.float64)
    q = pts - c[None, :]
    qr = q / r[None, :]
    k0 = np.linalg.norm(qr, axis=1)
    k1 = np.linalg.norm(q / (r * r)[None, :], axis=1)
    safe_k1 = np.maximum(k1, 1e-12)
    sd = k0 * (k0 - 1.0) / safe_k1
    return np.where(k0 > 1e-9, sd, -float(np.min(r)))


def _sd_tapered_elliptical_segment(
    pts: np.ndarray,
    a_xyz: tuple[float, float, float],
    b_xyz: tuple[float, float, float],
    rx0: float,
    ry0: float,
    rx1: float,
    ry1: float,
) -> np.ndarray:
    """Anisotropic elliptical-cross-section tapered capsule SDF along an arbitrary 3D segment."""
    a = np.asarray(a_xyz, dtype=np.float64)
    b = np.asarray(b_xyz, dtype=np.float64)
    ba = b - a
    len_ba = max(float(np.linalg.norm(ba)), 1e-9)
    u = ba / len_ba

    ref = np.array([1.0, 0.0, 0.0], dtype=np.float64) if abs(u[0]) < 0.8 else np.array([0.0, 1.0, 0.0], dtype=np.float64)
    ax2 = np.cross(u, ref)
    ax2 /= max(float(np.linalg.norm(ax2)), 1e-12)
    ax1 = np.cross(ax2, u)
    ax1 /= max(float(np.linalg.norm(ax1)), 1e-12)
    if abs(ax1[0]) < abs(ax2[0]):
        ax1, ax2 = ax2, -ax1

    pa = pts - a[None, :]
    z_proj = pa @ u
    t = np.clip(z_proj / len_ba, 0.0, 1.0)
    clamped_z = t * len_ba
    dz = z_proj - clamped_z
    dx = pa @ ax1
    dy = pa @ ax2

    rx = rx0 + t * (rx1 - rx0)
    ry = ry0 + t * (ry1 - ry0)
    rz = np.minimum(rx, ry)

    k0 = np.sqrt((dx / rx) ** 2 + (dy / ry) ** 2 + (dz / rz) ** 2)
    k1 = np.sqrt((dx / (rx * rx)) ** 2 + (dy / (ry * ry)) ** 2 + (dz / (rz * rz)) ** 2)
    return np.where(k0 > 1e-9, k0 * (k0 - 1.0) / np.maximum(k1, 1e-12), -rz)


def _to_local(pts: np.ndarray, mat4: np.ndarray) -> np.ndarray:
    """Transform world points (N, 3) into a rigid SE(3) frame's local rest coordinates."""
    rot = mat4[:3, :3]
    trans = mat4[:3, 3]
    return (pts - trans[None, :]) @ rot


def _transform_pt(mat4: np.ndarray, xyz: tuple[float, float, float]) -> tuple[float, float, float]:
    """Transform a single 3D point by 4x4 SE(3) matrix and return as float tuple."""
    p = mat4[:3, :3] @ np.asarray(xyz, dtype=np.float64) + mat4[:3, 3]
    return (float(p[0]), float(p[1]), float(p[2]))


def _evaluate_full_figure_sdf(
    pts: np.ndarray,
    joint_transforms: dict[str, np.ndarray],
) -> np.ndarray:
    """Evaluate pure smooth analytical Renaissance anatomical SDF (zero vertex-sphere artifacts)."""
    # 1. Cranial & Serene Classical Greek/Renaissance Portrait Anatomy
    p_cr = _to_local(pts, joint_transforms["cranial"])
    d_cranium = _sd_ellipsoid(p_cr, (0.0, -3.5, 117.5), (40.5, 47.5, 37.5))
    d_face_mask = _sd_tapered_elliptical_segment(p_cr, (0.0, 12.0, 108.0), (0.0, 22.0, 82.0), 35.0, 32.0, 20.5, 22.0)
    d_head = _smin(d_cranium, d_face_mask, 8.5)

    # Gentle cheekbones
    d_zyg_l = _sd_ellipsoid(p_cr, (-21.0, 28.0, 105.0), (8.0, 6.0, 7.0))
    d_zyg_r = _sd_ellipsoid(p_cr, (21.0, 28.0, 105.0), (8.0, 6.0, 7.0))
    d_head = _smin(d_head, np.minimum(d_zyg_l, d_zyg_r), 6.5)

    # Gentle brow ridge (cleanly enclosing tucked facial_brow_zygoma_arch)
    d_brow = _sd_capsule(p_cr, (-16.0, 40.5, 120.5), (16.0, 40.5, 120.5), 4.8, 4.8)
    d_head = _smin(d_head, d_brow, 5.5)

    # Subtle orbital eye shadows (strictly superficial outside brow arch)
    d_orb_l = _sd_ellipsoid(p_cr, (-15.0, 43.5, 114.2), (6.5, 3.5, 4.2))
    d_orb_r = _sd_ellipsoid(p_cr, (15.0, 43.5, 114.2), (6.5, 3.5, 4.2))
    d_head = _smax(d_head, -np.minimum(d_orb_l, d_orb_r), 4.0)

    # Classical straight nasal bridge, maxilla & nostrils
    d_nose = _sd_capsule(p_cr, (0.0, 40.0, 119.5), (0.0, 47.5, 103.8), 3.2, 3.5)
    d_maxilla = _sd_ellipsoid(p_cr, (0.0, 38.0, 97.5), (11.5, 7.5, 7.0))
    d_nostril = np.minimum(
        _sd_ellipsoid(p_cr, (-3.5, 44.5, 103.5), (2.8, 2.8, 2.4)),
        _sd_ellipsoid(p_cr, (3.5, 44.5, 103.5), (2.8, 2.8, 2.4)),
    )
    d_head = _smin(d_head, _smin(d_nose, d_nostril, 2.5), 3.5)
    d_head = _smin(d_head, d_maxilla, 4.5)

    # Serene lips, chin, jawline, and ears
    d_lip_u = _sd_capsule(p_cr, (-7.5, 39.5, 93.5), (7.5, 39.5, 93.5), 2.2, 2.2)
    d_lip_l = _sd_capsule(p_cr, (-6.2, 38.5, 89.2), (6.2, 38.5, 89.2), 2.2, 2.2)
    d_chin = _sd_ellipsoid(p_cr, (0.0, 31.0, 80.5), (9.0, 7.0, 5.5))
    d_jaw_l = _sd_capsule(p_cr, (-25.0, 8.0, 89.0), (-11.0, 27.0, 82.0), 7.8, 6.8)
    d_jaw_r = _sd_capsule(p_cr, (25.0, 8.0, 89.0), (11.0, 27.0, 82.0), 7.8, 6.8)
    d_ears = np.minimum(
        _sd_ellipsoid(p_cr, (-39.0, -2.0, 105.0), (4.0, 7.8, 12.5)),
        _sd_ellipsoid(p_cr, (39.0, -2.0, 105.0), (4.0, 7.8, 12.5)),
    )
    d_head = _smin(d_head, np.minimum(d_lip_u, d_lip_l), 3.0)
    d_head = _smin(d_head, np.minimum(d_chin, np.minimum(d_jaw_l, d_jaw_r)), 5.5)
    d_head = _smin(d_head, d_ears, 3.2)
    # Occipital skull base supporting cranial_sensor_bay cleanly without thickening front neck
    d_occiput = _sd_ellipsoid(p_cr, (0.0, -14.5, 91.0), (24.0, 17.5, 13.5))
    d_head = _smin(d_head, d_occiput, 6.0)

    # 2. Slender Graceful Neck, SCM V-notch, Suprasternal Notch & Posterior Trapezius Slope
    p_co = _to_local(pts, joint_transforms["collar"])
    d_neck = _sd_tapered_elliptical_segment(p_co, (0.0, -2.0, 42.0), (0.0, 1.0, 88.0), 19.5, 18.5, 19.0, 18.0)

    t_th = joint_transforms["thorax"]
    t_cr = joint_transforms["cranial"]
    t_sp = joint_transforms["spine"]
    t_pv = joint_transforms["pelvis"]

    p_th = _to_local(pts, t_th)
    d_scm_l = _sd_capsule(
        pts, _transform_pt(t_th, (-7.0, 21.0, 47.0)), _transform_pt(t_cr, (-25.0, -9.0, 85.0)), 4.8, 4.4
    )
    d_scm_r = _sd_capsule(
        pts, _transform_pt(t_th, (7.0, 21.0, 47.0)), _transform_pt(t_cr, (25.0, -9.0, 85.0)), 4.8, 4.4
    )
    d_neck = _smin(d_neck, np.minimum(d_scm_l, d_scm_r), 4.5)
    d_supra_notch = _sd_ellipsoid(p_th, (0.0, 35.5, 47.5), (6.5, 3.5, 4.2))
    d_neck = _smax(d_neck, -d_supra_notch, 3.5)

    # 3. Slender Athletic Torso: Chest -> Waist -> Pelvis (cleanly enclosing ribcage & dorsal spine)
    d_chest = _sd_tapered_elliptical_segment(p_th, (0.0, 2.5, -44.0), (0.0, 2.5, 40.0), 58.0, 38.5, 69.0, 41.5)
    d_clav_l = _sd_capsule(p_th, (-9.0, 29.0, 47.0), (-66.0, 4.0, 38.0), 6.2, 6.6)
    d_clav_r = _sd_capsule(p_th, (9.0, 29.0, 47.0), (66.0, 4.0, 38.0), 6.2, 6.6)
    d_trap_l = _sd_capsule(
        pts, _transform_pt(t_cr, (-8.0, -19.5, 78.0)), _transform_pt(t_th, (-56.0, -8.0, 34.0)), 9.8, 8.5
    )
    d_trap_r = _sd_capsule(
        pts, _transform_pt(t_cr, (8.0, -19.5, 78.0)), _transform_pt(t_th, (56.0, -8.0, 34.0)), 9.8, 8.5
    )
    d_pec_l = _sd_ellipsoid(p_th, (-29.0, 29.0, 22.0), (26.0, 12.0, 17.5))
    d_pec_r = _sd_ellipsoid(p_th, (29.0, 29.0, 22.0), (26.0, 12.0, 17.5))
    d_scap_l = _sd_ellipsoid(p_th, (-32.0, -26.5, 16.0), (19.0, 11.5, 22.0))
    d_scap_r = _sd_ellipsoid(p_th, (32.0, -26.5, 16.0), (19.0, 11.5, 22.0))

    d_torso = _smin(d_chest, np.minimum(d_clav_l, d_clav_r), 5.0)
    d_torso = _smin(d_torso, np.minimum(d_trap_l, d_trap_r), 10.5)
    d_torso = _smin(d_torso, np.minimum(d_pec_l, d_pec_r), 8.5)
    d_torso = _smin(d_torso, np.minimum(d_scap_l, d_scap_r), 8.5)

    # Smooth waist taper, dorsal spine-tracking core, oblique & latissimus bridges, and rounded pelvis
    p_sp = _to_local(pts, t_sp)
    p_pv = _to_local(pts, t_pv)
    d_waist = _sd_tapered_elliptical_segment(p_sp, (0.0, 1.0, -86.0), (0.0, 1.5, -20.0), 55.0, 38.5, 61.5, 39.5)
    d_spine_dorsal = _sd_tapered_elliptical_segment(
        p_sp, (0.0, -10.5, -48.0), (0.0, -10.5, 56.0), 27.5, 28.5, 22.5, 26.5
    )
    d_oblique_l = _sd_capsule(
        pts, _transform_pt(t_th, (-43.0, 11.0, -14.0)), _transform_pt(t_pv, (-44.0, 14.0, -90.0)), 11.5, 11.5
    )
    d_oblique_r = _sd_capsule(
        pts, _transform_pt(t_th, (43.0, 11.0, -14.0)), _transform_pt(t_pv, (44.0, 14.0, -90.0)), 11.5, 11.5
    )
    d_lat_l = _sd_capsule(
        pts,
        _transform_pt(t_sp, (-16.0, -22.0, -48.0)),
        _transform_pt(joint_transforms["limb_L"], (-64.0, -4.0, 16.0)),
        13.5,
        13.5,
    )
    d_lat_r = _sd_capsule(
        pts,
        _transform_pt(t_sp, (16.0, -22.0, -48.0)),
        _transform_pt(joint_transforms["limb_R"], (64.0, -4.0, 16.0)),
        13.5,
        13.5,
    )
    d_pelvis_core = _sd_tapered_elliptical_segment(p_pv, (0.0, 0.5, -138.0), (0.0, 1.0, -84.0), 58.5, 39.0, 56.5, 38.0)
    d_iliac_l = _sd_capsule(p_pv, (-42.0, 14.0, -90.0), (-48.0, -14.0, -92.0), 10.5, 11.5)
    d_iliac_r = _sd_capsule(p_pv, (42.0, 14.0, -90.0), (48.0, -14.0, -92.0), 10.5, 11.5)
    d_glut_l = _sd_ellipsoid(p_pv, (-26.0, -16.0, -124.0), (23.0, 21.0, 24.0))
    d_glut_r = _sd_ellipsoid(p_pv, (26.0, -16.0, -124.0), (23.0, 21.0, 24.0))

    d_lower_torso = _smin(d_waist, d_spine_dorsal, 10.0)
    d_lower_torso = _smin(d_lower_torso, np.minimum(d_oblique_l, d_oblique_r), 9.5)
    d_lower_torso = _smin(d_lower_torso, np.minimum(d_lat_l, d_lat_r), 10.0)
    d_lower_torso = _smin(d_lower_torso, d_pelvis_core, 11.0)
    d_lower_torso = _smin(d_lower_torso, np.minimum(d_iliac_l, d_iliac_r), 11.0)
    d_lower_torso = _smin(d_lower_torso, np.minimum(d_glut_l, d_glut_r), 10.5)

    # Gentle sculptural linea alba & dorsal spinal shadow (strictly superficial, zero deep trench/dots)
    d_linea = _sd_capsule(p_sp, (0.0, 42.5, -16.0), (0.0, 40.5, -108.0), 1.6, 1.5)
    d_furrow = _sd_capsule(p_sp, (0.0, -37.5, 36.0), (0.0, -36.5, -106.0), 2.0, 2.0)
    d_torso = _smin(d_torso, d_lower_torso, 11.0)
    d_torso = _smax(d_torso, -d_linea, 4.5)
    d_torso = _smax(d_torso, -d_furrow, 4.5)

    # Blend Head + Neck + Torso cleanly (no neck-swallowing!)
    d_axial = _smin(d_head, d_neck, 5.5)
    d_axial = _smin(d_axial, d_torso, 7.5)

    # 4. Bilateral Upper Limbs: Deltoid-to-Wrist Taper + Cross-Joint Biceps/Forearm Bridges + Palms & 5 Fingers
    d_body = d_axial
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        t_arm = joint_transforms[f"limb_{side}"]
        t_fore = joint_transforms[f"forearm_{side}"]
        t_hand = joint_transforms[f"hand_{side}"]
        p_arm = _to_local(pts, t_arm)
        p_fore = _to_local(pts, t_fore)
        p_hand = _to_local(pts, t_hand)

        d_deltoid = _sd_ellipsoid(p_arm, (sgn * 70.0, 2.0, 16.0), (18.5, 17.5, 22.5))
        d_uarm = _sd_tapered_elliptical_segment(
            p_arm, (sgn * 68.0, 2.0, 16.0), (sgn * 100.0, 4.0, -54.0), 17.8, 22.0, 14.5, 18.0
        )
        d_fore = _sd_tapered_elliptical_segment(
            p_fore, (sgn * 100.0, 4.0, -54.0), (sgn * 114.0, 18.0, -138.0), 14.5, 16.0, 10.8, 9.5
        )
        d_biceps_flex = _sd_capsule(
            pts,
            _transform_pt(t_arm, (sgn * 70.0, 10.0, 18.0)),
            _transform_pt(t_fore, (sgn * 104.0, 14.0, -72.0)),
            11.0,
            11.0,
        )
        d_flex_carpi = _sd_capsule(
            pts,
            _transform_pt(t_arm, (sgn * 96.0, 4.0, -54.0)),
            _transform_pt(t_hand, (sgn * 113.0, 18.0, -142.0)),
            9.5,
            8.5,
        )
        d_palm = _sd_ellipsoid(p_hand, (sgn * 115.5, 19.5, -152.0), (9.2, 13.0, 17.0))

        digit_specs = (
            (4.5, 8.0, -146.0, 12.5, -172.0, 5.4),
            (2.8, 4.0, -163.0, 5.2, -184.5, 5.0),
            (0.0, 0.5, -164.5, 0.8, -188.5, 5.0),
            (-2.8, -3.2, -163.5, -4.2, -184.5, 4.8),
            (-5.5, -6.5, -161.5, -8.2, -178.5, 4.6),
        )
        d_digits = _sd_capsule(
            p_hand,
            (sgn * 115.5, 19.0 + digit_specs[0][0], digit_specs[0][2]),
            (sgn * 118.0, 21.5 + digit_specs[0][3], digit_specs[0][4]),
            digit_specs[0][5] * 1.1,
            digit_specs[0][5] * 0.92,
        )
        for dy0, _dy1, z0, dy2, z2, dr in digit_specs[1:]:
            d_dig = _sd_capsule(
                p_hand,
                (sgn * 115.5, 19.0 + dy0, z0),
                (sgn * 118.0, 21.5 + dy2, z2),
                dr * 1.05,
                dr * 0.90,
            )
            d_digits = _smin(d_digits, d_dig, 1.4)

        d_arm_full = _smin(d_deltoid, d_uarm, 7.5)
        d_arm_full = _smin(d_arm_full, d_fore, 6.0)
        d_arm_full = _smin(d_arm_full, d_biceps_flex, 6.5)
        d_arm_full = _smin(d_arm_full, d_flex_carpi, 5.5)
        d_arm_full = _smin(d_arm_full, d_palm, 4.2)
        d_arm_full = _smin(d_arm_full, d_digits, 2.4)
        d_body = _smin(d_body, d_arm_full, 8.5)

    # 5. Bilateral Lower Limbs: Thigh, Patella, Popliteal Fossa, Calf, Malleoli & Foot
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        p_thg = _to_local(pts, joint_transforms[f"thigh_{side}"])
        p_shn = _to_local(pts, joint_transforms[f"shin_{side}"])
        p_ft = _to_local(pts, joint_transforms[f"foot_{side}"])

        d_thigh = _sd_tapered_elliptical_segment(
            p_thg, (sgn * 40.0, 0.0, -134.0), (sgn * 38.0, 2.0, -276.0), 30.5, 33.5, 23.5, 26.5
        )
        d_quad_belly = _sd_ellipsoid(p_thg, (sgn * 40.0, 12.0, -202.0), (23.0, 24.5, 52.0))
        d_patella = _sd_ellipsoid(p_shn, (sgn * 38.0, 17.5, -275.0), (11.0, 7.5, 11.5))
        d_popliteal = _sd_ellipsoid(p_shn, (sgn * 38.0, -18.5, -278.0), (6.5, 4.0, 7.5))

        d_calf_upper = _sd_ellipsoid(p_shn, (sgn * 38.0, -6.5, -326.0), (21.8, 26.2, 54.0))
        d_achilles = _sd_tapered_elliptical_segment(
            p_shn, (sgn * 38.0, -11.0, -338.0), (sgn * 38.0, -13.0, -408.0), 14.0, 16.2, 10.8, 11.6
        )
        d_shin = _sd_tapered_elliptical_segment(
            p_shn, (sgn * 38.0, 4.0, -276.0), (sgn * 38.0, -1.0, -400.0), 22.5, 24.0, 16.0, 18.5
        )
        d_malleoli = np.minimum(
            _sd_ellipsoid(p_ft, (sgn * 47.0, -2.5, -400.0), (5.5, 6.0, 6.5)),
            _sd_ellipsoid(p_ft, (sgn * 29.5, -1.0, -398.0), (5.5, 6.0, 6.5)),
        )

        d_heel = _sd_ellipsoid(p_ft, (sgn * 38.0, -16.0, -416.0), (11.5, 12.0, 10.0))
        d_arch = _sd_tapered_elliptical_segment(
            p_ft, (sgn * 38.0, -8.0, -415.0), (sgn * 39.5, 32.0, -418.0), 11.5, 9.5, 13.5, 7.8
        )
        d_toes = _sd_ellipsoid(p_ft, (sgn * 40.0, 38.0, -420.0), (13.2, 11.5, 6.5))
        d_foot = _smin(_smin(d_heel, d_arch, 5.2), d_toes, 4.8)

        d_leg = _smin(d_thigh, d_quad_belly, 9.5)
        d_leg = _smin(d_leg, d_shin, 7.5)
        d_leg = _smin(d_leg, d_patella, 4.2)
        d_leg = _smax(d_leg, -d_popliteal, 2.8)
        d_leg = _smin(d_leg, _smin(d_calf_upper, d_achilles, 7.5), 8.5)
        d_leg = _smin(d_leg, d_malleoli, 3.2)
        d_leg = _smin(d_leg, d_foot, 6.0)

        d_body = _smin(d_body, d_leg, 9.5)

    return d_body


def _extract_kuhn_marching_tetrahedra(
    origin_mm: np.ndarray,
    grid_h_mm: float,
    nx_f: int,
    ny_f: int,
    nz_f: int,
    joint_transforms: dict[str, np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """2-level narrow-band vectorized Kuhn 6-Tetrahedra Marching Tetrahedra extraction."""
    coarse_h = 2.0 * grid_h_mm
    nx_c, ny_c, nz_c = nx_f // 2, ny_f // 2, nz_f // 2

    gx_c = origin_mm[0] + coarse_h * np.arange(nx_c + 1, dtype=np.float64)
    gy_c = origin_mm[1] + coarse_h * np.arange(ny_c + 1, dtype=np.float64)
    gz_c = origin_mm[2] + coarse_h * np.arange(nz_c + 1, dtype=np.float64)
    cx, cy, cz = np.meshgrid(gx_c, gy_c, gz_c, indexing="ij")
    coarse_pts = np.column_stack([cx.ravel(), cy.ravel(), cz.ravel()])
    coarse_sdf = _evaluate_full_figure_sdf(coarse_pts, joint_transforms)
    coarse_sdf = coarse_sdf.reshape(nx_c + 1, ny_c + 1, nz_c + 1)

    c000 = coarse_sdf[:-1, :-1, :-1]
    c100 = coarse_sdf[1:, :-1, :-1]
    c110 = coarse_sdf[1:, 1:, :-1]
    c010 = coarse_sdf[:-1, 1:, :-1]
    c001 = coarse_sdf[:-1, :-1, 1:]
    c101 = coarse_sdf[1:, :-1, 1:]
    c111 = coarse_sdf[1:, 1:, 1:]
    c011 = coarse_sdf[:-1, 1:, 1:]

    c_min = np.minimum(
        np.minimum(np.minimum(c000, c100), np.minimum(c110, c010)),
        np.minimum(np.minimum(c001, c101), np.minimum(c111, c011)),
    )
    c_max = np.maximum(
        np.maximum(np.maximum(c000, c100), np.maximum(c110, c010)),
        np.maximum(np.maximum(c001, c101), np.maximum(c111, c011)),
    )
    band = coarse_h * 0.95 + 1.5
    active_c = np.argwhere((c_min <= band) & (c_max >= -band))
    if len(active_c) == 0:
        raise ValueError("Empty narrow band in Layer 3 SDF")

    sub_offsets = np.mgrid[0:2, 0:2, 0:2].reshape(3, -1).T
    fine_cubes = (active_c[:, None, :] * 2 + sub_offsets[None, :, :]).reshape(-1, 3)

    sy = nz_f + 1
    sx = (ny_f + 1) * (nz_f + 1)
    cube_corner_ijk = fine_cubes[:, None, :] + _CUBE_CORNERS[None, :, :]
    cube_corner_flat = (
        cube_corner_ijk[:, :, 0] * sx + cube_corner_ijk[:, :, 1] * sy + cube_corner_ijk[:, :, 2]
    )

    uniq_nodes, inv_flat = np.unique(cube_corner_flat.ravel(), return_inverse=True)
    node_ix = uniq_nodes // sx
    rem = uniq_nodes % sx
    node_iy = rem // sy
    node_iz = rem % sy
    fine_pts = origin_mm[None, :] + grid_h_mm * np.column_stack([node_ix, node_iy, node_iz]).astype(np.float64)

    fine_sdf = _evaluate_full_figure_sdf(fine_pts, joint_transforms)
    fine_sdf = np.where(np.abs(fine_sdf) < 1e-6, 1e-6, fine_sdf)

    cube_sdf = fine_sdf[inv_flat].reshape(-1, 8)
    cross_mask = (np.min(cube_sdf, axis=1) < 0.0) & (np.max(cube_sdf, axis=1) > 0.0)
    cross_cubes_flat = cube_corner_flat[cross_mask]

    tets_flat = cross_cubes_flat[:, _KUHN_TETS].reshape(-1, 4)
    tets_local = np.searchsorted(uniq_nodes, tets_flat)
    tet_sdf = fine_sdf[tets_local]
    tet_inside = tet_sdf < 0.0
    tet_masks = (
        tet_inside[:, 0].astype(np.int64)
        | (tet_inside[:, 1].astype(np.int64) << 1)
        | (tet_inside[:, 2].astype(np.int64) << 2)
        | (tet_inside[:, 3].astype(np.int64) << 3)
    )

    edge_pairs_list: list[np.ndarray] = []
    for mask_val, pattern in _MT_CASE_TABLE.items():
        sel = tet_masks == mask_val
        if not np.any(sel):
            continue
        sub_tets = tets_local[sel]
        idx_arr = np.asarray(pattern, dtype=np.int64)
        u = sub_tets[:, idx_arr[:, 0]].reshape(-1)
        v = sub_tets[:, idx_arr[:, 1]].reshape(-1)
        edge_pairs_list.append(np.column_stack([u, v]))

    all_edge_pairs = np.concatenate(edge_pairs_list, axis=0)
    e_lo = np.minimum(all_edge_pairs[:, 0], all_edge_pairs[:, 1])
    e_hi = np.maximum(all_edge_pairs[:, 0], all_edge_pairs[:, 1])
    n_u = len(uniq_nodes)
    edge_keys = e_lo * n_u + e_hi

    uniq_edge_keys, tri_inv = np.unique(edge_keys, return_inverse=True)
    u_idx = uniq_edge_keys // n_u
    v_idx = uniq_edge_keys % n_u

    su = fine_sdf[u_idx]
    sv = fine_sdf[v_idx]
    alpha = (su / (su - sv))[:, None]
    verts = (1.0 - alpha) * fine_pts[u_idx] + alpha * fine_pts[v_idx]
    faces = tri_inv.reshape(-1, 3).astype(np.int64)
    return verts, faces


def _sparse_taubin_smooth(
    verts: np.ndarray,
    faces: np.ndarray,
    iterations: int = 5,
    lam: float = 0.50,
    mu: float = -0.52,
) -> np.ndarray:
    """Fast vectorized scipy.sparse non-shrinking Taubin smoothing."""
    n = len(verts)
    rows = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2], faces[:, 1], faces[:, 2], faces[:, 0]])
    cols = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0], faces[:, 0], faces[:, 1], faces[:, 2]])
    adj = sparse.csr_matrix((np.ones(len(rows), dtype=np.float64), (rows, cols)), shape=(n, n))
    adj.sum_duplicates()
    adj.data[:] = 1.0
    deg = np.asarray(adj.sum(axis=1)).ravel()
    inv_deg = sparse.diags(1.0 / np.maximum(deg, 1.0))
    avg_op = inv_deg @ adj

    cur = verts.copy()
    for _ in range(iterations):
        cur = cur + lam * (avg_op @ cur - cur)
        cur = cur + mu * (avg_op @ cur - cur)
    return cur


def _point_in_closed_mesh_ray_parity(points: np.ndarray, v_out: np.ndarray, f_out: np.ndarray) -> np.ndarray:
    """Fast exact 2D-XY-grid-accelerated +Z ray-parity inside/outside test."""
    v0 = v_out[f_out[:, 0]]
    v1 = v_out[f_out[:, 1]]
    v2 = v_out[f_out[:, 2]]

    tri_min_x = np.minimum(np.minimum(v0[:, 0], v1[:, 0]), v2[:, 0])
    tri_max_x = np.maximum(np.maximum(v0[:, 0], v1[:, 0]), v2[:, 0])
    tri_min_y = np.minimum(np.minimum(v0[:, 1], v1[:, 1]), v2[:, 1])
    tri_max_y = np.maximum(np.maximum(v0[:, 1], v1[:, 1]), v2[:, 1])
    tri_max_z = np.maximum(np.maximum(v0[:, 2], v1[:, 2]), v2[:, 2])

    e1 = v1 - v0
    e2 = v2 - v0
    hx = -e2[:, 1]
    hy = e2[:, 0]
    det = e1[:, 0] * hx + e1[:, 1] * hy
    valid_tri = np.abs(det) > 1e-12

    inside = np.zeros(len(points), dtype=bool)
    if len(points) == 0:
        return inside

    x_min = float(np.min(tri_min_x))
    x_max = float(np.max(tri_max_x))
    y_min = float(np.min(tri_min_y))
    y_max = float(np.max(tri_max_y))
    span_x = max(x_max - x_min, 1e-6)
    span_y = max(y_max - y_min, 1e-6)

    px_all = points[:, 0] + 1.3719e-7
    py_all = points[:, 1] + 2.7183e-7
    pz_all = points[:, 2]

    in_xy = (px_all >= x_min) & (px_all <= x_max) & (py_all >= y_min) & (py_all <= y_max)
    active_pts = np.where(in_xy)[0]
    if len(active_pts) == 0:
        return inside

    grid_n = 24
    dx = span_x / grid_n
    dy = span_y / grid_n

    p_ix = np.clip(((px_all[active_pts] - x_min) / dx).astype(np.int64), 0, grid_n - 1)
    p_iy = np.clip(((py_all[active_pts] - y_min) / dy).astype(np.int64), 0, grid_n - 1)
    p_cell = p_ix * grid_n + p_iy

    order = np.argsort(p_cell)
    sorted_cells = p_cell[order]
    sorted_pts = active_pts[order]
    uniq_cells, cell_starts, cell_counts = np.unique(sorted_cells, return_index=True, return_counts=True)

    t_ix0 = np.clip(((tri_min_x - x_min) / dx).astype(np.int64), 0, grid_n - 1)
    t_ix1 = np.clip(((tri_max_x - x_min) / dx).astype(np.int64), 0, grid_n - 1)
    t_iy0 = np.clip(((tri_min_y - y_min) / dy).astype(np.int64), 0, grid_n - 1)
    t_iy1 = np.clip(((tri_max_y - y_min) / dy).astype(np.int64), 0, grid_n - 1)

    for c_id, c_start, c_len in zip(uniq_cells, cell_starts, cell_counts):
        cx = int(c_id) // grid_n
        cy = int(c_id) % grid_n
        t_idx_all = np.where(
            valid_tri & (t_ix0 <= cx) & (t_ix1 >= cx) & (t_iy0 <= cy) & (t_iy1 >= cy)
        )[0]
        if len(t_idx_all) == 0:
            continue

        pts_idx = sorted_pts[c_start : c_start + c_len]
        px = px_all[pts_idx, None]
        py = py_all[pts_idx, None]
        pz = pz_all[pts_idx, None]

        cand = (
            (tri_min_x[t_idx_all][None, :] <= px)
            & (px <= tri_max_x[t_idx_all][None, :])
            & (tri_min_y[t_idx_all][None, :] <= py)
            & (py <= tri_max_y[t_idx_all][None, :])
            & (tri_max_z[t_idx_all][None, :] > pz)
        )
        b_loc, t_loc = np.where(cand)
        if len(b_loc) == 0:
            continue

        t_idx = t_idx_all[t_loc]
        inv_det = 1.0 / det[t_idx]
        sx = px_all[pts_idx[b_loc]] - v0[t_idx, 0]
        sy = py_all[pts_idx[b_loc]] - v0[t_idx, 1]
        sz = pz_all[pts_idx[b_loc]] - v0[t_idx, 2]

        u = (sx * hx[t_idx] + sy * hy[t_idx]) * inv_det
        hit = (u >= 0.0) & (u <= 1.0)
        if not np.any(hit):
            continue

        b_loc = b_loc[hit]
        t_idx = t_idx[hit]
        inv_det = inv_det[hit]
        sx, sy, sz = sx[hit], sy[hit], sz[hit]
        u = u[hit]

        qz = sx * e1[t_idx, 1] - sy * e1[t_idx, 0]
        v = qz * inv_det
        hit2 = (v >= 0.0) & (u + v <= 1.0)
        if not np.any(hit2):
            continue

        b_loc = b_loc[hit2]
        t_idx = t_idx[hit2]
        inv_det = inv_det[hit2]
        sx, sy, sz = sx[hit2], sy[hit2], sz[hit2]

        qx = sy * e1[t_idx, 2] - sz * e1[t_idx, 1]
        qy = sz * e1[t_idx, 0] - sx * e1[t_idx, 2]
        qz2 = sx * e1[t_idx, 1] - sy * e1[t_idx, 0]
        t_hit = (e2[t_idx, 0] * qx + e2[t_idx, 1] * qy + e2[t_idx, 2] * qz2) * inv_det

        pos_hits = b_loc[t_hit > 0.0]
        counts = np.bincount(pos_hits, minlength=c_len)
        inside[pts_idx] = (counts & 1) == 1

    return inside


def _point_to_triangle_min_dists(points: np.ndarray, v_out: np.ndarray, f_out: np.ndarray) -> np.ndarray:
    """Fast Euclidean distance from points to triangle mesh vertices + centroids."""
    v0 = v_out[f_out[:, 0]]
    v1 = v_out[f_out[:, 1]]
    v2 = v_out[f_out[:, 2]]
    samples = np.concatenate([v_out, (v0 + v1 + v2) / 3.0], axis=0)
    tree = cKDTree(samples)
    dists, _ = tree.query(points)
    return dists


def compute_enclosure_clearance_mm(
    outer_mesh: LayerMesh,
    inner_meshes: list[LayerMesh],
) -> float:
    """Compute signed minimum clearance (mm): positive when all inner vertices lie inside outer_mesh."""
    if not inner_meshes:
        return 0.0
    inner_verts = np.concatenate([m.vertices_mm for m in inner_meshes], axis=0)
    v_out = outer_mesh.vertices_mm
    f_out = outer_mesh.faces

    inside = _point_in_closed_mesh_ray_parity(inner_verts, v_out, f_out)
    dists = _point_to_triangle_min_dists(inner_verts, v_out, f_out)
    signed_clearance = np.where(inside, dists, -dists)
    return float(np.min(signed_clearance))


def _enforce_surface_clearance(
    verts: np.ndarray,
    faces: np.ndarray,
    inner_pts: np.ndarray,
    trigger_mm: float = 1.25,
) -> np.ndarray:
    """Apply smooth geometry-directed Gaussian clearance push where signed < trigger_mm."""
    def _step_push(cur_verts: np.ndarray, target_mm: float, max_step_mm: float = 2.20) -> np.ndarray:
        inside = _point_in_closed_mesh_ray_parity(inner_pts, cur_verts, faces)
        dists = _point_to_triangle_min_dists(inner_pts, cur_verts, faces)
        signed = np.where(inside, dists, -dists)
        bad_idx = np.where(signed < target_mm)[0]
        if len(bad_idx) == 0:
            return cur_verts

        v_tree = cKDTree(cur_verts)
        v_norms = compute_vertex_normals(cur_verts, faces)
        push_vec = np.zeros_like(cur_verts)
        best_mag = np.zeros(len(cur_verts), dtype=np.float64)

        for p_idx in bad_idx:
            p = inner_pts[p_idx]
            s_val = float(signed[p_idx])
            deficit = min((target_mm - s_val) + 0.45, max_step_mm)
            nbr_dists, nbr_ids = v_tree.query(p, k=32)

            v0 = cur_verts[int(nbr_ids[0])]
            ref_n = v_norms[int(nbr_ids[0])]
            raw_u0 = (v0 - p) if s_val >= 0.0 else (p - v0)
            u0 = raw_u0 / max(float(np.linalg.norm(raw_u0)), 1e-9)

            same_side = (v_norms[nbr_ids] @ ref_n) > 0.35
            if float(np.dot(ref_n, u0)) >= 0.20:
                valid = same_side & ((v_norms[nbr_ids] @ u0) > 0.10)
                dirs = v_norms[nbr_ids]
            else:
                # Crease/inverted normal: translate the local patch uniformly in u0 instead of into p
                valid = same_side
                dirs = np.broadcast_to(u0, (len(nbr_ids), 3))

            if np.any(valid):
                sel_ids = nbr_ids[valid]
                sel_dists = nbr_dists[valid]
                sel_dirs = dirs[valid]
                weights = np.exp(-0.5 * (sel_dists / 11.0) ** 2)
                mags = deficit * weights
                for vid, mag, dvec in zip(sel_ids, mags, sel_dirs):
                    vi = int(vid)
                    if mag > best_mag[vi]:
                        best_mag[vi] = mag
                        push_vec[vi] = mag * dvec

        return cur_verts + push_vec

    cur = verts.copy()
    for _ in range(16):
        nxt = _step_push(cur, trigger_mm, max_step_mm=2.40)
        if nxt is cur:
            break
        cur = _sparse_taubin_smooth(nxt, faces, iterations=1, lam=0.40, mu=-0.42)

    # Gentle polish pass followed by non-shrinking clearance verification passes
    nxt = _step_push(cur, 1.45, max_step_mm=2.20)
    if nxt is not cur:
        cur = _sparse_taubin_smooth(nxt, faces, iterations=1, lam=0.30, mu=-0.32)

    for _ in range(8):
        nxt = _step_push(cur, 1.30, max_step_mm=2.00)
        if nxt is cur:
            break
        cur = nxt

    return cur


def build_layer3_surface(
    bundle: MorphogenesisInputBundle,
    pose: PoseState,
    layer1_meshes: list[LayerMesh],
    layer1_landmarks: dict[str, list[float]],
    joint_transforms: dict[str, np.ndarray],
    layer2_meshes: list[LayerMesh],
    *,
    grid_pitch_mm: float = 4.2,
) -> dict[str, Any]:
    """Build single seamless watertight slender full-figure Layer 3 surface via Kuhn Marching Tetrahedra."""
    _ = (bundle, layer1_landmarks)

    all_inner_meshes = list(layer1_meshes) + list(layer2_meshes)
    inner_pts = np.concatenate([m.vertices_mm for m in all_inner_meshes], axis=0)

    b_min = np.min(inner_pts, axis=0) - 24.0
    b_max = np.max(inner_pts, axis=0) + 24.0
    coarse_h = 2.0 * grid_pitch_mm
    span = b_max - b_min
    nx_c = int(math.ceil(span[0] / coarse_h)) + 1
    ny_c = int(math.ceil(span[1] / coarse_h)) + 1
    nz_c = int(math.ceil(span[2] / coarse_h)) + 1

    verts, faces = _extract_kuhn_marching_tetrahedra(
        origin_mm=b_min,
        grid_h_mm=grid_pitch_mm,
        nx_f=2 * nx_c,
        ny_f=2 * ny_c,
        nz_f=2 * nz_c,
        joint_transforms=joint_transforms,
    )

    verts = _sparse_taubin_smooth(verts, faces, iterations=5, lam=0.50, mu=-0.52)
    verts = _enforce_surface_clearance(verts, faces, inner_pts, trigger_mm=1.25)

    normals = compute_vertex_normals(verts, faces)
    wt = is_watertight_manifold(verts, faces)
    signed_vol = compute_signed_volume_mm3(verts, faces)
    surf_area = compute_surface_area_mm2(verts, faces)

    surface_mesh = LayerMesh(
        layer_id=3,
        layer_name="layer3_surface",
        part_name="layer3_full_figure_envelope",
        material_key="mat_layer3_surface",
        vertices_mm=verts,
        faces=faces,
        vertex_normals=normals,
        scalar_field=np.zeros(len(verts), dtype=np.float64),
        watertight=wt,
        metadata={
            "grid_pitch_mm": grid_pitch_mm,
            "extraction_method": "kuhn_6tet_marching_tetrahedra",
            "signed_volume_mm3": signed_vol,
            "surface_area_mm2": surf_area,
        },
    )

    min_clearance_mm = compute_enclosure_clearance_mm(surface_mesh, all_inner_meshes)

    return {
        "layer_id": 3,
        "layer_name": "layer3_surface",
        "pose": pose,
        "meshes": [surface_mesh],
        "metrics": {
            "part_count": 1,
            "total_vertices": len(verts),
            "total_triangles": len(faces),
            "all_watertight": wt,
            "min_clearance_mm": min_clearance_mm,
            "part_clearances_mm": {"layer3_full_figure_envelope": min_clearance_mm},
            "grid_pitch_mm": grid_pitch_mm,
            "signed_volume_mm3": signed_vol,
        },
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
    }
