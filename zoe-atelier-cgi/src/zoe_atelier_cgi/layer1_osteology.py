"""Layer 1: Full-stature 8-head Vitruvian articulated osteology, bilateral limb splitting, landmarks, and COM."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .constants import (
    CONSTITUTIONAL_FLAGS,
    VITRUVIAN_RATIOS,
    LayerMesh,
    MorphogenesisInputBundle,
    PoseState,
)
from .morphogenesis_io import (
    build_ellipsoid_mesh,
    build_swept_tube_mesh,
    compute_signed_volume_mm3,
    compute_surface_area_mm2,
    compute_vertex_normals,
    is_watertight_manifold,
)


def make_translation(xyz_mm: tuple[float, float, float]) -> np.ndarray:
    mat = np.eye(4, dtype=np.float64)
    mat[:3, 3] = np.asarray(xyz_mm, dtype=np.float64)
    return mat


def make_rx(angle_rad: float) -> np.ndarray:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    mat = np.eye(4, dtype=np.float64)
    mat[1, 1], mat[1, 2] = c, -s
    mat[2, 1], mat[2, 2] = s, c
    return mat


def make_ry(angle_rad: float) -> np.ndarray:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    mat = np.eye(4, dtype=np.float64)
    mat[0, 0], mat[0, 2] = c, s
    mat[2, 0], mat[2, 2] = -s, c
    return mat


def make_rz(angle_rad: float) -> np.ndarray:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    mat = np.eye(4, dtype=np.float64)
    mat[0, 0], mat[0, 1] = c, -s
    mat[1, 0], mat[1, 1] = s, c
    return mat


def _make_shoulder_alignment_transform(side: str) -> np.ndarray:
    """Rigid SE(3) rotation around shoulder (+/-63, 0, 24) aligning CAD gripper limb inside upper arm."""
    sgn = -1.0 if side == "L" else 1.0
    sh = np.array([sgn * 63.0, 0.0, 24.0], dtype=np.float64)
    cad_vec = np.array([sgn * 133.0, 22.0, -2.0], dtype=np.float64) - sh
    anat_vec = np.array([sgn * 100.0, 4.0, -54.0], dtype=np.float64) - sh
    u = cad_vec / np.linalg.norm(cad_vec)
    v = anat_vec / np.linalg.norm(anat_vec)
    axis = np.cross(u, v)
    sin_a = float(np.linalg.norm(axis))
    cos_a = float(np.clip(np.dot(u, v), -1.0, 1.0))
    if sin_a < 1e-12:
        rot = np.eye(3, dtype=np.float64)
    else:
        skew = np.array(
            [
                [0.0, -axis[2], axis[1]],
                [axis[2], 0.0, -axis[0]],
                [-axis[1], axis[0], 0.0],
            ],
            dtype=np.float64,
        )
        rot = np.eye(3, dtype=np.float64) + skew + (skew @ skew) * ((1.0 - cos_a) / (sin_a * sin_a))
    mat = np.eye(4, dtype=np.float64)
    mat[:3, :3] = rot
    mat[:3, 3] = sh - rot @ sh
    return mat


_ALIGN_LIMB_L = _make_shoulder_alignment_transform("L")
_ALIGN_LIMB_R = _make_shoulder_alignment_transform("R")


def transform_points(mat4: np.ndarray, pts: np.ndarray) -> np.ndarray:
    arr = np.asarray(pts, dtype=np.float64)
    if arr.ndim == 1:
        return (mat4[:3, :3] @ arr) + mat4[:3, 3]
    return (arr @ mat4[:3, :3].T) + mat4[:3, 3][None, :]


def transform_normals(mat4: np.ndarray, normals: np.ndarray) -> np.ndarray:
    arr = np.asarray(normals, dtype=np.float64)
    rot = arr @ mat4[:3, :3].T
    norms = np.linalg.norm(rot, axis=1, keepdims=True)
    safe = np.where(norms > 1e-12, norms, 1.0)
    return rot / safe


REST_LANDMARKS_SPEC: dict[str, tuple[str, tuple[float, float, float]]] = {
    # Cranial & facial landmarks
    "cranial_vertex": ("cranial", (0.0, 0.0, 150.96)),
    "cranial_base": ("cranial", (0.0, 0.0, 79.04)),
    "cranial_center": ("cranial", (0.0, 0.0, 115.0)),
    "brow_ridge": ("cranial", (0.0, 45.0, 121.0)),
    "nasal_tip": ("cranial", (0.0, 52.0, 104.0)),
    "chin_menton": ("cranial", (0.0, 34.0, 79.04)),
    "zygoma_L": ("cranial", (-29.0, 36.0, 108.0)),
    "zygoma_R": ("cranial", (29.0, 36.0, 108.0)),
    "jaw_angle_L": ("cranial", (-25.0, 8.0, 88.0)),
    "jaw_angle_R": ("cranial", (25.0, 8.0, 88.0)),
    "mastoid_L": ("cranial", (-34.0, -14.0, 88.0)),
    "mastoid_R": ("cranial", (34.0, -14.0, 88.0)),
    # Cervical & thoracic landmarks
    "c7_vertebra": ("collar", (0.0, -16.0, 64.0)),
    "collar_center": ("collar", (0.0, 0.0, 64.0)),
    "sternum_manubrium": ("thorax", (0.0, 29.0, 46.0)),
    "xiphoid": ("thorax", (0.0, 31.0, -18.0)),
    "thorax_com": ("thorax", (0.0, 0.0, 0.0)),
    "clavicle_L": ("thorax", (-12.0, 28.0, 48.0)),
    "clavicle_R": ("thorax", (12.0, 28.0, 48.0)),
    "acromion_L": ("thorax", (-68.0, 4.0, 38.0)),
    "acromion_R": ("thorax", (68.0, 4.0, 38.0)),
    "scapula_med_L": ("thorax", (-24.0, -28.0, 34.0)),
    "scapula_med_R": ("thorax", (24.0, -28.0, 34.0)),
    "scapula_inf_L": ("thorax", (-34.0, -29.0, -4.0)),
    "scapula_inf_R": ("thorax", (34.0, -29.0, -4.0)),
    # Upper limbs & hands
    "humerus_origin_L": ("limb_L", (-63.0, 0.0, 24.0)),
    "humerus_origin_R": ("limb_R", (63.0, 0.0, 24.0)),
    "biceps_origin_L": ("limb_L", (-70.0, 10.0, 18.0)),
    "biceps_origin_R": ("limb_R", (70.0, 10.0, 18.0)),
    "triceps_origin_L": ("limb_L", (-69.0, -10.0, 16.0)),
    "triceps_origin_R": ("limb_R", (69.0, -10.0, 16.0)),
    "deltoid_insertion_L": ("limb_L", (-84.0, 3.0, -14.0)),
    "deltoid_insertion_R": ("limb_R", (84.0, 3.0, -14.0)),
    "elbow_L": ("limb_L", (-100.0, 4.0, -54.0)),
    "elbow_R": ("limb_R", (100.0, 4.0, -54.0)),
    "olecranon_L": ("forearm_L", (-99.0, -8.0, -60.0)),
    "olecranon_R": ("forearm_R", (99.0, -8.0, -60.0)),
    "forearm_insertion_L": ("forearm_L", (-104.0, 14.0, -72.0)),
    "forearm_insertion_R": ("forearm_R", (104.0, 14.0, -72.0)),
    "wrist_L": ("forearm_L", (-114.0, 18.0, -138.0)),
    "wrist_R": ("forearm_R", (114.0, 18.0, -138.0)),
    "hand_palm_L": ("hand_L", (-116.0, 20.0, -158.0)),
    "hand_palm_R": ("hand_R", (116.0, 20.0, -158.0)),
    "hand_tip_L": ("hand_L", (-118.0, 22.0, -186.0)),
    "hand_tip_R": ("hand_R", (118.0, 22.0, -186.0)),
    # Spine & pelvis
    "spine_thoracic_mid": ("spine", (0.0, -24.0, 12.0)),
    "lumbar_l3": ("spine", (0.0, -14.0, -52.0)),
    "pelvic_crest_L": ("pelvis", (-54.0, 10.0, -96.0)),
    "pelvic_crest_R": ("pelvis", (54.0, 10.0, -96.0)),
    "iliac_crest_ant_L": ("pelvis", (-52.0, 22.0, -92.0)),
    "iliac_crest_ant_R": ("pelvis", (52.0, 22.0, -92.0)),
    "iliac_crest_post_L": ("pelvis", (-32.0, -26.0, -90.0)),
    "iliac_crest_post_R": ("pelvis", (32.0, -26.0, -90.0)),
    "pubic_symphysis": ("pelvis", (0.0, 26.0, -134.0)),
    "sacrum": ("pelvis", (0.0, -24.0, -106.0)),
    "hip_base": ("pelvis", (0.0, 0.0, -135.0)),
    # Lower limbs & feet
    "hip_joint_L": ("thigh_L", (-36.0, 0.0, -135.0)),
    "hip_joint_R": ("thigh_R", (36.0, 0.0, -135.0)),
    "greater_trochanter_L": ("thigh_L", (-56.0, -2.0, -138.0)),
    "greater_trochanter_R": ("thigh_R", (56.0, -2.0, -138.0)),
    "knee_L": ("shin_L", (-38.0, 6.0, -278.0)),
    "knee_R": ("shin_R", (38.0, 6.0, -278.0)),
    "patella_L": ("shin_L", (-38.0, 19.0, -275.0)),
    "patella_R": ("shin_R", (38.0, 19.0, -275.0)),
    "ankle_L": ("foot_L", (-38.0, -2.0, -400.0)),
    "ankle_R": ("foot_R", (38.0, -2.0, -400.0)),
    "heel_L": ("foot_L", (-38.0, -18.0, -422.0)),
    "heel_R": ("foot_R", (38.0, -18.0, -422.0)),
    "toe_tip_L": ("foot_L", (-40.0, 44.0, -422.0)),
    "toe_tip_R": ("foot_R", (40.0, 44.0, -422.0)),
    "sole_L": ("foot_L", (-38.0, 10.0, -424.0)),
    "sole_R": ("foot_R", (38.0, 10.0, -424.0)),
}


def compute_joint_transforms(pose: PoseState) -> dict[str, np.ndarray]:
    """Compute 4x4 homogeneous kinematic frames (mm) for the full-stature articulated body."""
    t_thorax = np.eye(4, dtype=np.float64)

    t_spine = (
        make_translation((0.0, 0.0, -20.0))
        @ make_rx(pose.spine_pitch_rad)
        @ make_ry(pose.spine_roll_rad)
        @ make_translation((0.0, 0.0, 20.0))
    )

    t_collar = (
        t_spine
        @ make_translation((0.0, 0.0, 64.0))
        @ make_rx(pose.neck_pitch_rad)
        @ make_translation((0.0, 0.0, -64.0))
    )

    t_cranial = (
        t_collar
        @ make_translation((0.0, 0.0, 115.0))
        @ make_rz(pose.cranial_yaw_rad)
        @ make_translation((0.0, 0.0, -115.0))
    )

    t_limb_r = (
        make_translation((63.0, 0.0, 24.0))
        @ make_ry(0.55 * pose.limb_curl_right_rad)
        @ make_translation((-63.0, 0.0, -24.0))
    )

    t_limb_l = (
        make_translation((-63.0, 0.0, 24.0))
        @ make_ry(-0.55 * pose.limb_curl_left_rad)
        @ make_translation((63.0, 0.0, -24.0))
    )

    # Positive limb_curl > 0 flexes the forearm anteriorly (+Y) and superiorly (+Z) toward the biceps
    t_forearm_r = (
        t_limb_r
        @ make_translation((100.0, 4.0, -54.0))
        @ make_rx(pose.limb_curl_right_rad)
        @ make_translation((-100.0, -4.0, 54.0))
    )

    t_forearm_l = (
        t_limb_l
        @ make_translation((-100.0, 4.0, -54.0))
        @ make_rx(pose.limb_curl_left_rad)
        @ make_translation((100.0, -4.0, 54.0))
    )

    t_hand_r = (
        t_forearm_r
        @ make_translation((114.0, 18.0, -138.0))
        @ make_rx(0.25 * pose.limb_curl_right_rad)
        @ make_translation((-114.0, -18.0, 138.0))
    )

    t_hand_l = (
        t_forearm_l
        @ make_translation((-114.0, 18.0, -138.0))
        @ make_rx(0.25 * pose.limb_curl_left_rad)
        @ make_translation((114.0, -18.0, 138.0))
    )

    # Pelvis counter-tilts subtly under contrapposto spine roll/pitch
    t_pelvis = (
        t_spine
        @ make_translation((0.0, 0.0, -96.0))
        @ make_rx(-0.35 * pose.spine_pitch_rad)
        @ make_ry(-0.40 * pose.spine_roll_rad)
        @ make_translation((0.0, 0.0, 96.0))
    )

    # Lower limbs: contrapposto weight shift when spine_roll or spine_pitch is active; exact neutral when zero
    roll_mag = abs(pose.spine_roll_rad)
    pitch_mag = abs(pose.spine_pitch_rad)
    if pose.spine_roll_rad <= 0.0:
        # Weight borne on right leg, left leg relaxed forward with knee flexion
        hip_pitch_r = -0.10 * pose.spine_pitch_rad
        hip_roll_r = 0.25 * pose.spine_roll_rad
        knee_flex_r = -0.15 * roll_mag

        hip_pitch_l = 0.55 * roll_mag + 0.28 * pitch_mag
        hip_roll_l = -0.18 * roll_mag
        knee_flex_l = -(0.85 * roll_mag + 0.40 * pitch_mag)
    else:
        # Weight shifted toward left leg, right leg dynamically poised
        hip_pitch_l = -0.10 * pose.spine_pitch_rad
        hip_roll_l = 0.25 * pose.spine_roll_rad
        knee_flex_l = -0.15 * roll_mag

        hip_pitch_r = 0.55 * roll_mag + 0.28 * pitch_mag
        hip_roll_r = 0.18 * roll_mag
        knee_flex_r = -(0.85 * roll_mag + 0.40 * pitch_mag)

    t_thigh_l = (
        t_pelvis
        @ make_translation((-36.0, 0.0, -135.0))
        @ make_rx(hip_pitch_l)
        @ make_ry(hip_roll_l)
        @ make_translation((36.0, 0.0, 135.0))
    )
    t_thigh_r = (
        t_pelvis
        @ make_translation((36.0, 0.0, -135.0))
        @ make_rx(hip_pitch_r)
        @ make_ry(hip_roll_r)
        @ make_translation((-36.0, 0.0, 135.0))
    )

    t_shin_l = (
        t_thigh_l
        @ make_translation((-38.0, 6.0, -278.0))
        @ make_rx(knee_flex_l)
        @ make_translation((38.0, -6.0, 278.0))
    )
    t_shin_r = (
        t_thigh_r
        @ make_translation((38.0, 6.0, -278.0))
        @ make_rx(knee_flex_r)
        @ make_translation((-38.0, -6.0, 278.0))
    )

    t_foot_l = (
        t_shin_l
        @ make_translation((-38.0, -2.0, -400.0))
        @ make_rx(-0.70 * (hip_pitch_l + knee_flex_l))
        @ make_translation((38.0, 2.0, 400.0))
    )
    t_foot_r = (
        t_shin_r
        @ make_translation((38.0, -2.0, -400.0))
        @ make_rx(-0.70 * (hip_pitch_r + knee_flex_r))
        @ make_translation((-38.0, 2.0, 400.0))
    )

    return {
        "thorax": t_thorax,
        "spine": t_spine,
        "collar": t_collar,
        "cranial": t_cranial,
        "limb_L": t_limb_l,
        "limb_R": t_limb_r,
        "forearm_L": t_forearm_l,
        "forearm_R": t_forearm_r,
        "hand_L": t_hand_l,
        "hand_R": t_hand_r,
        "pelvis": t_pelvis,
        "thigh_L": t_thigh_l,
        "thigh_R": t_thigh_r,
        "shin_L": t_shin_l,
        "shin_R": t_shin_r,
        "foot_L": t_foot_l,
        "foot_R": t_foot_r,
    }


def compute_posed_landmarks(joint_transforms: dict[str, np.ndarray]) -> dict[str, list[float]]:
    """Transform all classical osteological landmarks into posed world coordinates (mm)."""
    landmarks: dict[str, list[float]] = {}
    for name, (frame_name, rest_xyz) in REST_LANDMARKS_SPEC.items():
        pt = transform_points(joint_transforms[frame_name], np.asarray(rest_xyz, dtype=np.float64))
        landmarks[name] = [float(pt[0]), float(pt[1]), float(pt[2])]
    return landmarks


def compute_mass_weighted_com_mm(
    bundle: MorphogenesisInputBundle,
    joint_transforms: dict[str, np.ndarray],
) -> tuple[list[float], float]:
    """Compute posed center of mass (mm) and total mass (kg) from URDF link inertial properties."""
    frame_map = {
        "cranial_sensor_bay": "cranial",
        "acoustic_resonator_44": "collar",
        "compliant_spine_flexures": "spine",
        "auxetic_4d_thorax_shell": "thorax",
        "tensegrity_core_struts": "thorax",
        "tensegrity_cables": "thorax",
    }

    weighted_sum = np.zeros(3, dtype=np.float64)
    total_mass = 0.0

    for link_name, info in bundle.urdf_links.items():
        mass = float(info.get("mass_kg", 0.0))
        com_mm = np.asarray(info.get("com_m", [0.0, 0.0, 0.0]), dtype=np.float64) * 1000.0
        if link_name == "soft_gripper_limbs":
            half_mass = 0.5 * mass
            for side, frame_name, align in (
                ("soft_gripper_limb_L", "limb_L", _ALIGN_LIMB_L),
                ("soft_gripper_limb_R", "limb_R", _ALIGN_LIMB_R),
            ):
                verts = bundle.split_limb_meshes_mm[side][0]
                local_com = transform_points(align, verts.mean(axis=0))
                posed_com = transform_points(joint_transforms[frame_name], local_com)
                weighted_sum += half_mass * posed_com
                total_mass += half_mass
        elif link_name in frame_map:
            posed_com = transform_points(joint_transforms[frame_map[link_name]], com_mm)
            weighted_sum += mass * posed_com
            total_mass += mass

    if total_mass <= 0.0:
        return [0.0, 0.0, 0.0], 0.0
    com = weighted_sum / total_mass
    return [float(com[0]), float(com[1]), float(com[2])], float(total_mass)


def _make_layer1_part(
    part_name: str,
    vertices_mm: np.ndarray,
    faces: np.ndarray,
    frame_mat: np.ndarray,
    source_kind: str,
    extra_metadata: dict[str, Any] | None = None,
) -> LayerMesh:
    posed_v = transform_points(frame_mat, vertices_mm)
    normals = compute_vertex_normals(posed_v, faces)
    wt = is_watertight_manifold(posed_v, faces)
    metadata: dict[str, Any] = {
        "source_kind": source_kind,
        "signed_volume_mm3": compute_signed_volume_mm3(posed_v, faces),
        "surface_area_mm2": compute_surface_area_mm2(posed_v, faces),
    }
    if extra_metadata:
        metadata.update(extra_metadata)
    return LayerMesh(
        layer_id=1,
        layer_name="layer1_osteology",
        part_name=part_name,
        material_key="mat_layer1_osteology",
        vertices_mm=posed_v,
        faces=faces.astype(np.int64),
        vertex_normals=normals,
        scalar_field=np.zeros(len(posed_v), dtype=np.float64),
        watertight=wt,
        metadata=metadata,
    )


def _osteology_armature_specs() -> list[tuple[str, str, np.ndarray, np.ndarray, np.ndarray]]:
    """Return closed swept-tube specifications (part_name, frame, centerline, rx, ry) in rest coords."""
    specs: list[tuple[str, str, np.ndarray, np.ndarray, np.ndarray]] = []

    # 1. Sculpted facial cranium & mandible (brow/zygoma, nasal bridge, jaw)
    brow_zygoma_pts = np.array(
        [
            [-29.0, 7.5, 108.0],
            [-25.5, 31.5, 108.0],
            [-14.1, 39.5, 120.0],
            [0.0, 41.5, 121.0],
            [14.1, 39.5, 120.0],
            [25.5, 31.5, 108.0],
            [29.0, 7.5, 108.0],
        ],
        dtype=np.float64,
    )
    specs.append(
        (
            "facial_brow_zygoma_arch",
            "cranial",
            brow_zygoma_pts,
            np.array([3.6, 4.2, 4.5, 4.8, 4.5, 4.2, 3.6], dtype=np.float64),
            np.array([3.2, 3.7, 4.0, 4.2, 4.0, 3.7, 3.2], dtype=np.float64),
        )
    )

    nasal_pts = np.array(
        [
            [0.0, 40.5, 121.0],
            [0.0, 45.5, 111.0],
            [0.0, 47.5, 104.0],
            [0.0, 40.5, 96.0],
        ],
        dtype=np.float64,
    )
    specs.append(
        (
            "facial_nasal_maxilla_bridge",
            "cranial",
            nasal_pts,
            np.array([4.0, 3.6, 3.2, 7.2], dtype=np.float64),
            np.array([3.4, 3.1, 2.8, 4.4], dtype=np.float64),
        )
    )

    mandible_pts = np.array(
        [
            [-28.0, -4.0, 99.0],
            [-25.0, 8.0, 88.0],
            [-15.0, 26.0, 81.5],
            [0.0, 34.0, 80.5],
            [15.0, 26.0, 81.5],
            [25.0, 8.0, 88.0],
            [28.0, -4.0, 99.0],
        ],
        dtype=np.float64,
    )
    specs.append(
        (
            "mandible_jaw_arch",
            "cranial",
            mandible_pts,
            np.array([4.0, 5.0, 5.2, 5.8, 5.2, 5.0, 4.0], dtype=np.float64),
            np.array([3.5, 4.2, 4.4, 4.8, 4.4, 4.2, 3.5], dtype=np.float64),
        )
    )

    # 2. Clavicles (S-curve from sternum manubrium to acromion) & Dorsal Scapulae
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        clav_pts = np.array(
            [
                [sgn * 10.0, 29.0, 47.0],
                [sgn * 28.0, 26.0, 49.0],
                [sgn * 48.0, 16.0, 45.0],
                [sgn * 68.0, 4.0, 38.0],
            ],
            dtype=np.float64,
        )
        r_clav = np.array([4.4, 4.0, 3.8, 4.8], dtype=np.float64)
        specs.append((f"clavicle_{side}", "thorax", clav_pts, r_clav, r_clav * 0.85))

        scap_spine_pts = np.array(
            [
                [sgn * 24.0, -28.0, 34.0],
                [sgn * 44.0, -25.0, 36.0],
                [sgn * 66.0, 2.0, 38.0],
            ],
            dtype=np.float64,
        )
        r_ss = np.array([4.0, 4.6, 5.2], dtype=np.float64)
        specs.append((f"scapula_spine_{side}", "thorax", scap_spine_pts, r_ss, r_ss * 0.75))

        scap_blade_pts = np.array(
            [
                [sgn * 26.0, -27.0, 36.0],
                [sgn * 42.0, -26.0, 18.0],
                [sgn * 34.0, -29.0, -4.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"scapula_blade_{side}",
                "thorax",
                scap_blade_pts,
                np.array([10.5, 10.0, 5.2], dtype=np.float64),
                np.array([3.4, 3.2, 2.8], dtype=np.float64),
            )
        )

    # 3. Sternum (manubrium + body + xiphoid) & 7-Pair Curved Ribcage (athletic human Y depth ~58 mm)
    sternum_pts = np.array(
        [
            [0.0, 28.0, 46.0],
            [0.0, 32.5, 26.0],
            [0.0, 33.0, 4.0],
            [0.0, 31.0, -18.0],
        ],
        dtype=np.float64,
    )
    specs.append(
        (
            "sternum_strut",
            "thorax",
            sternum_pts,
            np.array([8.8, 8.2, 7.2, 4.6], dtype=np.float64),
            np.array([4.2, 4.0, 3.8, 3.0], dtype=np.float64),
        )
    )

    rib_pairs = (
        (1, 40.0, 36.0, 44.0, 25.0),
        (2, 32.0, 26.0, 54.0, 31.0),
        (3, 22.0, 14.0, 62.0, 34.0),
        (4, 12.0, 2.0, 65.0, 34.0),
        (5, 2.0, -10.0, 63.0, 32.0),
        (6, -8.0, -20.0, 58.0, 28.0),
        (7, -18.0, -28.0, 51.0, 24.0),
    )
    for rib_idx, z_post, z_ant, x_lat, y_ant in rib_pairs:
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            ant_x = 8.0 if rib_idx <= 5 else (14.0 if rib_idx == 6 else 22.0)
            pts = np.array(
                [
                    [sgn * ant_x, y_ant, z_ant],
                    [sgn * (0.58 * x_lat), y_ant * 0.84, 0.55 * z_ant + 0.45 * z_post - 2.0],
                    [sgn * x_lat, 2.0, 0.35 * z_ant + 0.65 * z_post - 4.0],
                    [sgn * (0.62 * x_lat), -24.0, z_post - 2.0],
                    [sgn * 9.0, -24.0, z_post],
                ],
                dtype=np.float64,
            )
            r_rib = np.array([2.7, 3.2, 3.4, 3.1, 2.8], dtype=np.float64)
            specs.append((f"rib_pair_{rib_idx}_{side}", "thorax", pts, r_rib, r_rib * 0.72))

    # 4. Vertebral Column (cervical -> thoracic -> lumbar -> sacrum) & Spinous Ridge
    spine_pts = np.array(
        [
            [0.0, -24.0, -106.0],
            [0.0, -18.0, -82.0],
            [0.0, -14.0, -52.0],
            [0.0, -20.0, -16.0],
            [0.0, -24.0, 16.0],
            [0.0, -22.0, 42.0],
            [0.0, -18.0, 64.0],
        ],
        dtype=np.float64,
    )
    specs.append(
        (
            "vertebral_column_bridge",
            "spine",
            spine_pts,
            np.array([11.0, 9.8, 9.2, 8.6, 8.0, 7.2, 6.4], dtype=np.float64),
            np.array([9.5, 8.8, 8.4, 7.8, 7.2, 6.6, 5.8], dtype=np.float64),
        )
    )

    spinous_pts = spine_pts.copy()
    spinous_pts[:, 1] -= 3.5
    specs.append(
        (
            "vertebral_spinous_ridge",
            "spine",
            spinous_pts,
            np.full(7, 3.0, dtype=np.float64),
            np.full(7, 3.2, dtype=np.float64),
        )
    )

    # 5. Flared Iliac Crest Pelvic Girdle & Ischial-Pubic Arch
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        iliac_pts = np.array(
            [
                [sgn * 9.0, -24.0, -104.0],
                [sgn * 32.0, -26.0, -90.0],
                [sgn * 54.0, -4.0, -92.0],
                [sgn * 52.0, 22.0, -94.0],
                [sgn * 34.0, 26.0, -116.0],
                [sgn * 7.0, 26.0, -134.0],
            ],
            dtype=np.float64,
        )
        r_il = np.array([7.0, 8.0, 9.0, 7.5, 6.2, 5.5], dtype=np.float64)
        specs.append((f"pelvic_iliac_crest_{side}", "pelvis", iliac_pts, r_il, r_il * 0.65))

        ischial_pts = np.array(
            [
                [sgn * 10.0, -24.0, -114.0],
                [sgn * 36.0, -4.0, -135.0],
                [sgn * 24.0, 12.0, -142.0],
                [sgn * 6.0, 26.0, -134.0],
            ],
            dtype=np.float64,
        )
        r_is = np.array([6.5, 8.2, 6.0, 5.2], dtype=np.float64)
        specs.append((f"pelvic_ischial_arch_{side}", "pelvis", ischial_pts, r_is, r_is * 0.85))

    # 6. Upper Limbs: Humerus, Paired Radius/Ulna, and Sculpted Palm + 5 Digits
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        hum_pts = np.array(
            [
                [sgn * 63.0, 0.0, 24.0],
                [sgn * 82.0, 2.0, -15.0],
                [sgn * 100.0, 4.0, -54.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"humerus_{side}",
                f"limb_{side}",
                hum_pts,
                np.array([7.5, 5.8, 7.2], dtype=np.float64),
                np.array([7.0, 5.5, 6.6], dtype=np.float64),
            )
        )

        radius_pts = np.array(
            [
                [sgn * 103.0, 6.0, -56.0],
                [sgn * 110.0, 12.0, -96.0],
                [sgn * 114.0, 18.0, -138.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"forearm_radius_{side}",
                f"forearm_{side}",
                radius_pts,
                np.array([4.8, 4.2, 5.0], dtype=np.float64),
                np.array([4.4, 3.8, 4.2], dtype=np.float64),
            )
        )

        ulna_pts = np.array(
            [
                [sgn * 98.0, -6.0, -56.0],
                [sgn * 104.0, 6.0, -98.0],
                [sgn * 110.0, 14.0, -138.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"forearm_ulna_{side}",
                f"forearm_{side}",
                ulna_pts,
                np.array([5.5, 4.2, 3.8], dtype=np.float64),
                np.array([5.0, 3.8, 3.5], dtype=np.float64),
            )
        )

        palm_pts = np.array(
            [
                [sgn * 114.0, 18.0, -138.0],
                [sgn * 115.5, 19.5, -152.0],
                [sgn * 117.0, 20.5, -166.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"hand_metacarpal_palm_{side}",
                f"hand_{side}",
                palm_pts,
                np.array([7.5, 9.5, 9.8], dtype=np.float64),
                np.array([4.0, 4.2, 3.8], dtype=np.float64),
            )
        )

        digit_defs = (
            ("thumb", 4.0, 6.0, -146.0, 10.0, -172.0, 2.4),
            ("index", 2.0, 3.0, -164.0, 4.0, -184.0, 2.0),
            ("middle", 0.0, 0.5, -165.0, 0.5, -188.0, 2.1),
            ("ring", -2.5, -2.5, -164.0, -3.5, -184.0, 1.9),
            ("pinky", -5.0, -5.5, -162.0, -7.0, -178.0, 1.7),
        )
        for d_name, dy0, dy1, z0, dy2, z2, dr in digit_defs:
            d_pts = np.array(
                [
                    [sgn * 115.5, 19.0 + dy0, z0],
                    [sgn * 117.0, 20.5 + dy1, 0.5 * (z0 + z2)],
                    [sgn * 118.0, 21.5 + dy2, z2],
                ],
                dtype=np.float64,
            )
            r_d = np.array([dr * 1.15, dr, dr * 0.8], dtype=np.float64)
            specs.append((f"hand_digit_{d_name}_{side}", f"hand_{side}", d_pts, r_d, r_d * 0.9))

    # 7. Lower Limbs: Femur, Tibia/Fibula, Sculpted Foot Arch + Forefoot
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        fem_neck_pts = np.array(
            [
                [sgn * 36.0, 0.0, -135.0],
                [sgn * 46.0, -1.0, -136.5],
                [sgn * 56.0, -2.0, -138.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"femur_neck_{side}",
                f"thigh_{side}",
                fem_neck_pts,
                np.array([7.5, 6.5, 8.2], dtype=np.float64),
                np.array([7.2, 6.2, 7.8], dtype=np.float64),
            )
        )

        femur_pts = np.array(
            [
                [sgn * 54.0, -2.0, -138.0],
                [sgn * 45.0, 3.0, -208.0],
                [sgn * 38.0, 6.0, -278.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"femur_{side}",
                f"thigh_{side}",
                femur_pts,
                np.array([9.2, 7.6, 10.5], dtype=np.float64),
                np.array([8.8, 7.4, 9.6], dtype=np.float64),
            )
        )

        tibia_pts = np.array(
            [
                [sgn * 37.0, 6.0, -280.0],
                [sgn * 37.5, 3.0, -340.0],
                [sgn * 38.0, -2.0, -400.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"tibia_{side}",
                f"shin_{side}",
                tibia_pts,
                np.array([9.5, 6.8, 7.8], dtype=np.float64),
                np.array([9.0, 6.4, 7.2], dtype=np.float64),
            )
        )

        fibula_pts = np.array(
            [
                [sgn * 46.0, 0.0, -286.0],
                [sgn * 45.0, -2.0, -342.0],
                [sgn * 44.0, -4.0, -402.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"fibula_{side}",
                f"shin_{side}",
                fibula_pts,
                np.array([4.2, 3.2, 4.0], dtype=np.float64),
                np.array([4.0, 3.0, 3.8], dtype=np.float64),
            )
        )

        foot_arch_pts = np.array(
            [
                [sgn * 38.0, -18.0, -417.0],
                [sgn * 38.0, -2.0, -405.0],
                [sgn * 38.5, 16.0, -415.0],
                [sgn * 39.5, 34.0, -419.5],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"foot_tarsal_arch_{side}",
                f"foot_{side}",
                foot_arch_pts,
                np.array([7.5, 8.5, 10.0, 11.2], dtype=np.float64),
                np.array([6.2, 7.2, 6.0, 4.5], dtype=np.float64),
            )
        )

        forefoot_pts = np.array(
            [
                [sgn * 39.0, 28.0, -419.5],
                [sgn * 39.5, 36.0, -420.5],
                [sgn * 40.0, 44.0, -421.0],
            ],
            dtype=np.float64,
        )
        specs.append(
            (
                f"foot_toe_plate_{side}",
                f"foot_{side}",
                forefoot_pts,
                np.array([11.5, 11.0, 9.2], dtype=np.float64),
                np.array([4.2, 3.6, 2.8], dtype=np.float64),
            )
        )

    return specs


def compute_vitruvian_metrics(
    landmarks_mm: dict[str, list[float]],
    com_mm: list[float],
    total_mass_kg: float,
) -> dict[str, Any]:
    """Compute full-stature Vitruvian proportional ratios and plumb-line projection metrics."""
    p_top = np.asarray(landmarks_mm["cranial_vertex"], dtype=np.float64)
    p_bot = np.asarray(landmarks_mm["cranial_base"], dtype=np.float64)
    p_hip = np.asarray(landmarks_mm["hip_base"], dtype=np.float64)
    p_sole_l = np.asarray(landmarks_mm["sole_L"], dtype=np.float64)
    p_sole_r = np.asarray(landmarks_mm["sole_R"], dtype=np.float64)
    p_sole_mid = 0.5 * (p_sole_l + p_sole_r)
    p_acr_l = np.asarray(landmarks_mm["acromion_L"], dtype=np.float64)
    p_acr_r = np.asarray(landmarks_mm["acromion_R"], dtype=np.float64)
    p_sternum = np.asarray(landmarks_mm["sternum_manubrium"], dtype=np.float64)

    head_height_mm = float(np.linalg.norm(p_top - p_bot))
    torso_head_height_mm = float(np.linalg.norm(p_top - p_hip))
    full_stature_mm = float(p_top[2] - min(p_sole_l[2], p_sole_r[2]))
    biacromial_span_mm = float(np.linalg.norm(p_acr_r - p_acr_l))
    estimated_stature_mm = head_height_mm / float(VITRUVIAN_RATIOS["cranial_to_stature"])

    ground_z = float(min(p_sole_l[2], p_sole_r[2]))
    plumb_line_base = [float(com_mm[0]), float(com_mm[1]), ground_z]
    plumb_offset_radial_mm = float(math.hypot(com_mm[0] - p_sole_mid[0], com_mm[1] - p_sole_mid[1]))

    return {
        "head_height_mm": head_height_mm,
        "torso_head_height_mm": torso_head_height_mm,
        "torso_head_to_head_ratio": torso_head_height_mm / max(head_height_mm, 1e-6),
        "full_stature_mm": full_stature_mm,
        "full_stature_to_head_ratio": full_stature_mm / max(head_height_mm, 1e-6),
        "biacromial_span_mm": biacromial_span_mm,
        "shoulder_to_head_ratio": biacromial_span_mm / max(head_height_mm, 1e-6),
        "estimated_stature_mm": estimated_stature_mm,
        "shoulder_to_estimated_stature": biacromial_span_mm / max(estimated_stature_mm, 1e-6),
        "sternum_to_crown_mm": float(np.linalg.norm(p_top - p_sternum)),
        "total_urdf_mass_kg": total_mass_kg,
        "overall_com_mm": com_mm,
        "plumb_line_base_mm": plumb_line_base,
        "plumb_offset_radial_mm": plumb_offset_radial_mm,
        "canonical_golden_ratio": float(VITRUVIAN_RATIOS["golden_ratio"]),
    }


def build_layer1_osteology(
    bundle: MorphogenesisInputBundle,
    pose: PoseState,
) -> dict[str, Any]:
    """Build posed full-stature Layer 1 osteology meshes, joint transforms, landmarks, and COM."""
    joint_transforms = compute_joint_transforms(pose)
    landmarks_mm = compute_posed_landmarks(joint_transforms)
    com_mm, total_mass_kg = compute_mass_weighted_com_mm(bundle, joint_transforms)
    ground_z = float(min(landmarks_mm["sole_L"][2], landmarks_mm["sole_R"][2]))
    landmarks_mm["overall_com"] = list(com_mm)
    landmarks_mm["plumb_line_base"] = [float(com_mm[0]), float(com_mm[1]), ground_z]

    meshes: list[LayerMesh] = []

    # Seat internal CAD chassis links cleanly inside anatomical skull, neck, and ribcage cavities
    # (raw URDF inertial mass & COM remain untouched in compute_mass_weighted_com_mm).
    cad_fit_specs: dict[str, tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = {
        "cranial_sensor_bay": ((0.0, 0.0, 115.0), (0.84, 0.78, 0.88), (0.0, -3.0, 0.0)),
        "acoustic_resonator_44": ((0.0, 0.0, 64.0), (0.36, 0.36, 0.55), (0.0, 0.0, -6.0)),
        "compliant_spine_flexures": ((0.0, 0.0, 0.0), (1.0, 0.70, 1.0), (0.0, 0.0, 0.0)),
        "auxetic_4d_thorax_shell": ((0.0, 0.0, 0.0), (0.66, 0.38, 0.80), (0.0, 6.0, 0.0)),
        "tensegrity_core_struts": ((0.0, 0.0, 0.0), (0.66, 0.38, 0.80), (0.0, 6.0, 0.0)),
        "tensegrity_cables": ((0.0, 0.0, 0.0), (0.66, 0.38, 0.80), (0.0, 6.0, 0.0)),
    }

    upstream_frame_map = {
        "cranial_sensor_bay": "cranial",
        "acoustic_resonator_44": "collar",
        "compliant_spine_flexures": "spine",
        "auxetic_4d_thorax_shell": "thorax",
        "tensegrity_core_struts": "thorax",
        "tensegrity_cables": "thorax",
    }
    for link_name, frame_name in upstream_frame_map.items():
        verts, faces = bundle.link_meshes_mm[link_name]
        piv, scale_xyz, shift_xyz = cad_fit_specs[link_name]
        piv_arr = np.asarray(piv, dtype=np.float64)
        scale_arr = np.asarray(scale_xyz, dtype=np.float64)
        shift_arr = np.asarray(shift_xyz, dtype=np.float64)
        fitted_verts = (verts - piv_arr) * scale_arr + piv_arr + shift_arr
        meshes.append(
            _make_layer1_part(
                part_name=link_name,
                vertices_mm=fitted_verts,
                faces=faces,
                frame_mat=joint_transforms[frame_name],
                source_kind=bundle.source_mode,
                extra_metadata={
                    "cad_fit_pivot_mm": list(piv),
                    "cad_fit_scale": list(scale_xyz),
                    "cad_fit_translate_mm": list(shift_xyz),
                },
            )
        )

    for limb_name, frame_name, align_mat in (
        ("soft_gripper_limb_L", "limb_L", _ALIGN_LIMB_L),
        ("soft_gripper_limb_R", "limb_R", _ALIGN_LIMB_R),
    ):
        verts, faces = bundle.split_limb_meshes_mm[limb_name]
        meshes.append(
            _make_layer1_part(
                part_name=limb_name,
                vertices_mm=verts,
                faces=faces,
                frame_mat=joint_transforms[frame_name] @ align_mat,
                source_kind=f"{bundle.source_mode}_split_aligned",
            )
        )

    for part_name, frame_name, pts, rx, ry in _osteology_armature_specs():
        verts, faces = build_swept_tube_mesh(pts, rx_mm=rx, ry_mm=ry, n_theta=14, cap_extension_mm=0.6)
        meshes.append(
            _make_layer1_part(
                part_name=part_name,
                vertices_mm=verts,
                faces=faces,
                frame_mat=joint_transforms[frame_name],
                source_kind="classical_osteology_armature",
            )
        )

    # Sculpted bilateral patellae (kneecaps)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        pat_v, pat_f = build_ellipsoid_mesh((sgn * 38.0, 17.0, -275.0), (8.2, 4.8, 9.0), n_lat=10, n_lon=14)
        meshes.append(
            _make_layer1_part(
                part_name=f"patella_{side}",
                vertices_mm=pat_v,
                faces=pat_f,
                frame_mat=joint_transforms[f"shin_{side}"],
                source_kind="classical_osteology_armature",
            )
        )

    vitruvian_metrics = compute_vitruvian_metrics(landmarks_mm, com_mm, total_mass_kg)
    all_watertight = all(m.watertight for m in meshes)

    return {
        "layer_id": 1,
        "layer_name": "layer1_osteology",
        "pose": pose,
        "joint_transforms": joint_transforms,
        "landmarks_mm": landmarks_mm,
        "meshes": meshes,
        "metrics": {
            "part_count": len(meshes),
            "total_vertices": int(sum(len(m.vertices_mm) for m in meshes)),
            "total_triangles": int(sum(len(m.faces) for m in meshes)),
            "all_watertight": all_watertight,
            **vitruvian_metrics,
        },
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
    }
