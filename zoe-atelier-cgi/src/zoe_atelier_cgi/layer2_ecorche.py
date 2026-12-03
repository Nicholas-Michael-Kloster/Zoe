"""Layer 2: Full-stature Da Vinci multi-fascicle fibrous ecorche myology and volume-preserving deformation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from .constants import (
    CONSTITUTIONAL_FLAGS,
    LayerMesh,
    MorphogenesisInputBundle,
    PoseState,
)
from .layer1_osteology import compute_joint_transforms, compute_posed_landmarks, transform_points
from .morphogenesis_io import (
    build_swept_tube_mesh,
    compute_signed_volume_mm3,
    compute_surface_area_mm2,
    compute_vertex_normals,
    is_watertight_manifold,
)


@dataclass(frozen=True)
class MuscleBellySpec:
    """Anatomical origin-to-insertion specification for a curved watertight muscle belly."""

    part_name: str
    origin_frame: str
    origin_rest_mm: tuple[float, float, float]
    insertion_frame: str
    insertion_rest_mm: tuple[float, float, float]
    rx_max_mm: float
    ry_max_mm: float
    group: str
    antagonist_name: str | None = None
    mid_arch_rest_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)
    double_belly: bool = False


MUSCLE_BELLY_SPECS: tuple[MuscleBellySpec, ...] = (
    # 14 Canonical Muscles (preserving all names & agonist/antagonist pairs)
    MuscleBellySpec(
        part_name="pectoralis_major_L",
        origin_frame="thorax",
        origin_rest_mm=(-8.0, 31.0, 24.0),
        insertion_frame="limb_L",
        insertion_rest_mm=(-72.0, 6.0, 12.0),
        rx_max_mm=14.0,
        ry_max_mm=6.2,
        group="pectoral",
        antagonist_name="latissimus_dorsi_L",
        mid_arch_rest_mm=(-2.0, 6.5, 2.0),
    ),
    MuscleBellySpec(
        part_name="pectoralis_major_R",
        origin_frame="thorax",
        origin_rest_mm=(8.0, 31.0, 24.0),
        insertion_frame="limb_R",
        insertion_rest_mm=(72.0, 6.0, 12.0),
        rx_max_mm=14.0,
        ry_max_mm=6.2,
        group="pectoral",
        antagonist_name="latissimus_dorsi_R",
        mid_arch_rest_mm=(2.0, 6.5, 2.0),
    ),
    MuscleBellySpec(
        part_name="deltoid_L",
        origin_frame="thorax",
        origin_rest_mm=(-68.0, 4.0, 38.0),
        insertion_frame="limb_L",
        insertion_rest_mm=(-84.0, 3.0, -14.0),
        rx_max_mm=11.5,
        ry_max_mm=10.5,
        group="deltoid",
        mid_arch_rest_mm=(-6.0, 1.0, 3.0),
    ),
    MuscleBellySpec(
        part_name="deltoid_R",
        origin_frame="thorax",
        origin_rest_mm=(68.0, 4.0, 38.0),
        insertion_frame="limb_R",
        insertion_rest_mm=(84.0, 3.0, -14.0),
        rx_max_mm=11.5,
        ry_max_mm=10.5,
        group="deltoid",
        mid_arch_rest_mm=(6.0, 1.0, 3.0),
    ),
    MuscleBellySpec(
        part_name="biceps_brachii_L",
        origin_frame="limb_L",
        origin_rest_mm=(-70.0, 10.0, 18.0),
        insertion_frame="forearm_L",
        insertion_rest_mm=(-104.0, 14.0, -72.0),
        rx_max_mm=7.0,
        ry_max_mm=6.4,
        group="elbow_flexor",
        antagonist_name="triceps_brachii_L",
        mid_arch_rest_mm=(-1.0, 2.5, 0.0),
    ),
    MuscleBellySpec(
        part_name="biceps_brachii_R",
        origin_frame="limb_R",
        origin_rest_mm=(70.0, 10.0, 18.0),
        insertion_frame="forearm_R",
        insertion_rest_mm=(104.0, 14.0, -72.0),
        rx_max_mm=7.0,
        ry_max_mm=6.4,
        group="elbow_flexor",
        antagonist_name="triceps_brachii_R",
        mid_arch_rest_mm=(1.0, 2.5, 0.0),
    ),
    MuscleBellySpec(
        part_name="triceps_brachii_L",
        origin_frame="limb_L",
        origin_rest_mm=(-69.0, -10.0, 16.0),
        insertion_frame="forearm_L",
        insertion_rest_mm=(-99.0, -8.0, -60.0),
        rx_max_mm=7.4,
        ry_max_mm=6.6,
        group="elbow_extensor",
        antagonist_name="biceps_brachii_L",
        mid_arch_rest_mm=(-1.0, -2.5, 0.0),
    ),
    MuscleBellySpec(
        part_name="triceps_brachii_R",
        origin_frame="limb_R",
        origin_rest_mm=(69.0, -10.0, 16.0),
        insertion_frame="forearm_R",
        insertion_rest_mm=(99.0, -8.0, -60.0),
        rx_max_mm=7.4,
        ry_max_mm=6.6,
        group="elbow_extensor",
        antagonist_name="biceps_brachii_R",
        mid_arch_rest_mm=(1.0, -2.5, 0.0),
    ),
    MuscleBellySpec(
        part_name="latissimus_dorsi_L",
        origin_frame="spine",
        origin_rest_mm=(-16.0, -22.0, -48.0),
        insertion_frame="limb_L",
        insertion_rest_mm=(-64.0, -4.0, 16.0),
        rx_max_mm=11.0,
        ry_max_mm=4.6,
        group="dorsal_adductor",
        antagonist_name="pectoralis_major_L",
        mid_arch_rest_mm=(-2.5, -2.5, -1.0),
    ),
    MuscleBellySpec(
        part_name="latissimus_dorsi_R",
        origin_frame="spine",
        origin_rest_mm=(16.0, -22.0, -48.0),
        insertion_frame="limb_R",
        insertion_rest_mm=(64.0, -4.0, 16.0),
        rx_max_mm=11.0,
        ry_max_mm=4.6,
        group="dorsal_adductor",
        antagonist_name="pectoralis_major_R",
        mid_arch_rest_mm=(2.5, -2.5, -1.0),
    ),
    MuscleBellySpec(
        part_name="rectus_abdominis",
        origin_frame="thorax",
        origin_rest_mm=(0.0, 30.0, -16.0),
        insertion_frame="pelvis",
        insertion_rest_mm=(0.0, 23.0, -124.0),
        rx_max_mm=16.5,
        ry_max_mm=5.5,
        group="trunk_flexor",
        antagonist_name="erector_spinae",
        mid_arch_rest_mm=(0.0, 2.5, 0.0),
        double_belly=True,
    ),
    MuscleBellySpec(
        part_name="erector_spinae",
        origin_frame="pelvis",
        origin_rest_mm=(0.0, -23.0, -106.0),
        insertion_frame="thorax",
        insertion_rest_mm=(0.0, -23.0, 34.0),
        rx_max_mm=15.0,
        ry_max_mm=5.8,
        group="trunk_extensor",
        antagonist_name="rectus_abdominis",
        mid_arch_rest_mm=(0.0, -2.2, 0.0),
        double_belly=True,
    ),
    MuscleBellySpec(
        part_name="sternocleidomastoid_L",
        origin_frame="thorax",
        origin_rest_mm=(-7.0, 22.0, 47.0),
        insertion_frame="cranial",
        insertion_rest_mm=(-25.0, -9.0, 85.0),
        rx_max_mm=3.5,
        ry_max_mm=3.2,
        group="cervical_flexor",
        mid_arch_rest_mm=(-1.0, 1.0, 0.0),
    ),
    MuscleBellySpec(
        part_name="sternocleidomastoid_R",
        origin_frame="thorax",
        origin_rest_mm=(7.0, 22.0, 47.0),
        insertion_frame="cranial",
        insertion_rest_mm=(25.0, -9.0, 85.0),
        rx_max_mm=3.5,
        ry_max_mm=3.2,
        group="cervical_flexor",
        mid_arch_rest_mm=(1.0, 1.0, 0.0),
    ),
    # 18 Additional Full-Figure Sculpted Muscles (Total = 34 watertight bellies)
    MuscleBellySpec(
        part_name="trapezius_L",
        origin_frame="cranial",
        origin_rest_mm=(-6.0, -21.0, 82.0),
        insertion_frame="thorax",
        insertion_rest_mm=(-60.0, -1.0, 38.0),
        rx_max_mm=9.5,
        ry_max_mm=4.6,
        group="scapular_hood",
        mid_arch_rest_mm=(-4.0, -3.5, 1.5),
    ),
    MuscleBellySpec(
        part_name="trapezius_R",
        origin_frame="cranial",
        origin_rest_mm=(6.0, -21.0, 82.0),
        insertion_frame="thorax",
        insertion_rest_mm=(60.0, -1.0, 38.0),
        rx_max_mm=9.5,
        ry_max_mm=4.6,
        group="scapular_hood",
        mid_arch_rest_mm=(4.0, -3.5, 1.5),
    ),
    MuscleBellySpec(
        part_name="serratus_anterior_L",
        origin_frame="thorax",
        origin_rest_mm=(-55.0, 10.0, 12.0),
        insertion_frame="thorax",
        insertion_rest_mm=(-34.0, -29.0, -4.0),
        rx_max_mm=9.2,
        ry_max_mm=4.5,
        group="thoracic_lateral",
        mid_arch_rest_mm=(-5.0, -2.0, 0.0),
    ),
    MuscleBellySpec(
        part_name="serratus_anterior_R",
        origin_frame="thorax",
        origin_rest_mm=(55.0, 10.0, 12.0),
        insertion_frame="thorax",
        insertion_rest_mm=(34.0, -29.0, -4.0),
        rx_max_mm=9.2,
        ry_max_mm=4.5,
        group="thoracic_lateral",
        mid_arch_rest_mm=(5.0, -2.0, 0.0),
    ),
    MuscleBellySpec(
        part_name="external_oblique_L",
        origin_frame="thorax",
        origin_rest_mm=(-43.0, 11.0, -14.0),
        insertion_frame="pelvis",
        insertion_rest_mm=(-44.0, 14.0, -90.0),
        rx_max_mm=7.8,
        ry_max_mm=4.8,
        group="trunk_lateral",
        mid_arch_rest_mm=(-2.0, 1.5, 0.0),
    ),
    MuscleBellySpec(
        part_name="external_oblique_R",
        origin_frame="thorax",
        origin_rest_mm=(43.0, 11.0, -14.0),
        insertion_frame="pelvis",
        insertion_rest_mm=(44.0, 14.0, -90.0),
        rx_max_mm=7.8,
        ry_max_mm=4.8,
        group="trunk_lateral",
        mid_arch_rest_mm=(2.0, 1.5, 0.0),
    ),
    MuscleBellySpec(
        part_name="brachioradialis_L",
        origin_frame="limb_L",
        origin_rest_mm=(-100.0, 6.0, -40.0),
        insertion_frame="forearm_L",
        insertion_rest_mm=(-114.0, 18.0, -134.0),
        rx_max_mm=6.0,
        ry_max_mm=5.2,
        group="forearm_lateral",
        mid_arch_rest_mm=(-2.5, 2.0, 2.5),
    ),
    MuscleBellySpec(
        part_name="brachioradialis_R",
        origin_frame="limb_R",
        origin_rest_mm=(100.0, 6.0, -40.0),
        insertion_frame="forearm_R",
        insertion_rest_mm=(114.0, 18.0, -134.0),
        rx_max_mm=6.0,
        ry_max_mm=5.2,
        group="forearm_lateral",
        mid_arch_rest_mm=(2.5, 2.0, 2.5),
    ),
    MuscleBellySpec(
        part_name="flexor_carpi_L",
        origin_frame="limb_L",
        origin_rest_mm=(-96.0, 4.0, -54.0),
        insertion_frame="hand_L",
        insertion_rest_mm=(-113.0, 18.0, -142.0),
        rx_max_mm=5.4,
        ry_max_mm=4.8,
        group="forearm_flexor",
        mid_arch_rest_mm=(1.5, 1.8, 1.8),
    ),
    MuscleBellySpec(
        part_name="flexor_carpi_R",
        origin_frame="limb_R",
        origin_rest_mm=(96.0, 4.0, -54.0),
        insertion_frame="hand_R",
        insertion_rest_mm=(113.0, 18.0, -142.0),
        rx_max_mm=5.4,
        ry_max_mm=4.8,
        group="forearm_flexor",
        mid_arch_rest_mm=(-1.5, 1.8, 1.8),
    ),
    MuscleBellySpec(
        part_name="gluteus_maximus_L",
        origin_frame="pelvis",
        origin_rest_mm=(-18.0, -24.0, -98.0),
        insertion_frame="thigh_L",
        insertion_rest_mm=(-46.0, -12.0, -154.0),
        rx_max_mm=15.0,
        ry_max_mm=11.5,
        group="hip_extensor",
        mid_arch_rest_mm=(-4.0, -8.0, -2.0),
    ),
    MuscleBellySpec(
        part_name="gluteus_maximus_R",
        origin_frame="pelvis",
        origin_rest_mm=(18.0, -24.0, -98.0),
        insertion_frame="thigh_R",
        insertion_rest_mm=(46.0, -12.0, -154.0),
        rx_max_mm=15.0,
        ry_max_mm=11.5,
        group="hip_extensor",
        mid_arch_rest_mm=(4.0, -8.0, -2.0),
    ),
    MuscleBellySpec(
        part_name="quadriceps_femoris_L",
        origin_frame="pelvis",
        origin_rest_mm=(-42.0, 14.0, -124.0),
        insertion_frame="shin_L",
        insertion_rest_mm=(-38.0, 16.0, -270.0),
        rx_max_mm=13.5,
        ry_max_mm=10.5,
        group="knee_extensor",
        antagonist_name="hamstrings_L",
        mid_arch_rest_mm=(-1.5, 6.5, 0.0),
        double_belly=True,
    ),
    MuscleBellySpec(
        part_name="quadriceps_femoris_R",
        origin_frame="pelvis",
        origin_rest_mm=(42.0, 14.0, -124.0),
        insertion_frame="shin_R",
        insertion_rest_mm=(38.0, 16.0, -270.0),
        rx_max_mm=13.5,
        ry_max_mm=10.5,
        group="knee_extensor",
        antagonist_name="hamstrings_R",
        mid_arch_rest_mm=(1.5, 6.5, 0.0),
        double_belly=True,
    ),
    MuscleBellySpec(
        part_name="hamstrings_L",
        origin_frame="pelvis",
        origin_rest_mm=(-28.0, -18.0, -142.0),
        insertion_frame="shin_L",
        insertion_rest_mm=(-38.0, -8.0, -280.0),
        rx_max_mm=12.0,
        ry_max_mm=9.5,
        group="knee_flexor",
        antagonist_name="quadriceps_femoris_L",
        mid_arch_rest_mm=(-1.5, -5.0, 0.0),
    ),
    MuscleBellySpec(
        part_name="hamstrings_R",
        origin_frame="pelvis",
        origin_rest_mm=(28.0, -18.0, -142.0),
        insertion_frame="shin_R",
        insertion_rest_mm=(38.0, -8.0, -280.0),
        rx_max_mm=12.0,
        ry_max_mm=9.5,
        group="knee_flexor",
        antagonist_name="quadriceps_femoris_R",
        mid_arch_rest_mm=(1.5, -5.0, 0.0),
    ),
    MuscleBellySpec(
        part_name="gastrocnemius_L",
        origin_frame="thigh_L",
        origin_rest_mm=(-38.0, -4.0, -274.0),
        insertion_frame="foot_L",
        insertion_rest_mm=(-38.0, -15.0, -408.0),
        rx_max_mm=11.5,
        ry_max_mm=9.0,
        group="ankle_plantarflexor",
        antagonist_name="tibialis_anterior_L",
        mid_arch_rest_mm=(0.0, -7.0, 12.0),
        double_belly=True,
    ),
    MuscleBellySpec(
        part_name="gastrocnemius_R",
        origin_frame="thigh_R",
        origin_rest_mm=(38.0, -4.0, -274.0),
        insertion_frame="foot_R",
        insertion_rest_mm=(38.0, -15.0, -408.0),
        rx_max_mm=11.5,
        ry_max_mm=9.0,
        group="ankle_plantarflexor",
        antagonist_name="tibialis_anterior_R",
        mid_arch_rest_mm=(0.0, -7.0, 12.0),
        double_belly=True,
    ),
    MuscleBellySpec(
        part_name="tibialis_anterior_L",
        origin_frame="shin_L",
        origin_rest_mm=(-42.0, 8.0, -288.0),
        insertion_frame="foot_L",
        insertion_rest_mm=(-36.0, 13.0, -406.0),
        rx_max_mm=6.5,
        ry_max_mm=5.8,
        group="ankle_dorsiflexor",
        antagonist_name="gastrocnemius_L",
        mid_arch_rest_mm=(-2.0, 3.0, 0.0),
    ),
    MuscleBellySpec(
        part_name="tibialis_anterior_R",
        origin_frame="shin_R",
        origin_rest_mm=(42.0, 8.0, -288.0),
        insertion_frame="foot_R",
        insertion_rest_mm=(36.0, 13.0, -406.0),
        rx_max_mm=6.5,
        ry_max_mm=5.8,
        group="ankle_dorsiflexor",
        antagonist_name="gastrocnemius_R",
        mid_arch_rest_mm=(2.0, 3.0, 0.0),
    ),
)


def _fusiform_profile(s: np.ndarray, double_belly: bool = False) -> np.ndarray:
    """Smooth fusiform muscle belly taper with optional tendinous intersection sculpting."""
    sin_s = np.sin(np.pi * np.clip(s, 0.0, 1.0))
    base = 0.25 + 0.75 * np.power(np.maximum(sin_s, 0.0), 0.72)
    if double_belly:
        # Tendinous modulation for realistic anatomical belly contour (rectus / gastrocnemius / quad)
        base = base * (1.0 + 0.08 * np.sin(3.0 * np.pi * s) * sin_s)
    return base


def _generate_single_muscle_geometry(
    spec: MuscleBellySpec,
    p_orig: np.ndarray,
    p_ins: np.ndarray,
    arch_vec: np.ndarray,
    lambda_s: float,
    lambda_r: float,
    f_eff_m_s2: np.ndarray,
    include_external_load: bool,
    chi_compliance_mm: float,
    n_stations: int = 16,
    n_theta: int = 16,
    radial_correction: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    """Construct a curved watertight fusiform muscle belly with fibrous striation strain field."""
    s_vals = np.linspace(0.0, 1.0, n_stations, dtype=np.float64)
    chord = (1.0 - s_vals)[:, None] * p_orig[None, :] + s_vals[:, None] * p_ins[None, :]
    arch_offset = np.sin(np.pi * s_vals)[:, None] * arch_vec[None, :]
    unloaded_centerline = chord + arch_offset

    alpha_activation = float(np.clip(1.0 - lambda_s, 0.0, 1.0))
    load_disp = np.zeros_like(unloaded_centerline)
    if include_external_load:
        stiffness_factor = 1.0 - 0.35 * alpha_activation
        belly_profile = np.sin(np.pi * s_vals)[:, None]
        load_disp = chi_compliance_mm * belly_profile * (f_eff_m_s2[None, :] / 9.81) * stiffness_factor
        centerline = unloaded_centerline + load_disp
    else:
        centerline = unloaded_centerline

    taper = _fusiform_profile(s_vals, double_belly=spec.double_belly)
    rx = spec.rx_max_mm * lambda_r * radial_correction * taper
    ry = spec.ry_max_mm * lambda_r * radial_correction * taper

    verts, faces = build_swept_tube_mesh(
        centerline,
        rx_mm=rx,
        ry_mm=ry,
        n_theta=n_theta,
        cap_extension_mm=0.45 * lambda_s,
    )
    unloaded_verts, _ = build_swept_tube_mesh(
        unloaded_centerline,
        rx_mm=rx,
        ry_mm=ry,
        n_theta=n_theta,
        cap_extension_mm=0.45 * lambda_s,
    )

    # Signed normalized strain in [-1.0, +1.0] + zero-mean fibrous striation wave
    strain_peak = float(np.clip((1.0 - lambda_s) / 0.25, -1.0, 1.0))
    vertex_s = np.empty(len(verts), dtype=np.float64)
    vertex_theta = np.zeros(len(verts), dtype=np.float64)
    thetas = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    vertex_s[0] = 0.0
    for i, s_i in enumerate(s_vals):
        start = 1 + i * n_theta
        vertex_s[start : start + n_theta] = s_i
        vertex_theta[start : start + n_theta] = thetas
    vertex_s[-1] = 1.0

    axial_weight = 0.35 + 0.65 * np.sin(np.pi * vertex_s)
    # Zero-mean around every ring so mean_scalar_strain preserves exact contraction/stretch sign
    fibrous_wave = 0.07 * np.sin(8.0 * vertex_theta) * np.sin(np.pi * vertex_s)
    scalar_field = np.clip(strain_peak * axial_weight + fibrous_wave, -1.0, 1.0)
    max_load_disp = float(np.max(np.linalg.norm(load_disp, axis=1)))
    return verts, faces, scalar_field, unloaded_verts, max_load_disp


def _extract_joint_transforms(
    pose: PoseState,
    layer1_result_or_landmarks: dict[str, Any] | None,
) -> tuple[dict[str, np.ndarray], dict[str, list[float]]]:
    if isinstance(layer1_result_or_landmarks, dict) and "joint_transforms" in layer1_result_or_landmarks:
        jt = layer1_result_or_landmarks["joint_transforms"]
        lm = layer1_result_or_landmarks.get("landmarks_mm") or compute_posed_landmarks(jt)
        return jt, lm
    jt = compute_joint_transforms(pose)
    if isinstance(layer1_result_or_landmarks, dict):
        return jt, layer1_result_or_landmarks
    return jt, compute_posed_landmarks(jt)


def build_layer2_ecorche(
    bundle: MorphogenesisInputBundle,
    pose: PoseState,
    layer1_result_or_landmarks: dict[str, Any] | None = None,
    *,
    include_external_load: bool = True,
    chi_compliance_mm: float = 2.4,
) -> dict[str, Any]:
    """Build all 34 watertight full-stature Layer 2 ecorche muscles with volume conservation and load sag.

    Parameters
    ----------
    bundle:
        Read-only `MorphogenesisInputBundle`.
    pose:
        Validated `PoseState` specifying joint angles, gravity, and kinematic acceleration.
    layer1_result_or_landmarks:
        Optional result dict from `build_layer1_osteology` or posed landmarks dict; if omitted,
        joint transforms are computed from `pose`.
    include_external_load:
        When True, applies gravity and kinematic acceleration soft-tissue compliance sag.
    chi_compliance_mm:
        Relaxed 1g mid-belly compliance displacement in millimeters (default 2.4 mm).

    Returns
    -------
    dict[str, Any]
        Dictionary with keys ``layer_id`` (2), ``layer_name`` (``"layer2_ecorche"``), ``pose``,
        ``meshes`` (list of 34 ``LayerMesh`` objects), ``muscle_states``, ``metrics``, and
        ``constitutional_flags``.
    """
    _ = bundle
    joint_transforms, _ = _extract_joint_transforms(pose, layer1_result_or_landmarks)
    f_eff_m_s2 = np.asarray(pose.gravity_m_s2, dtype=np.float64) - np.asarray(
        pose.acceleration_m_s2, dtype=np.float64
    )

    meshes: list[LayerMesh] = []
    muscle_states: dict[str, dict[str, Any]] = {}
    load_diff_sq_sum = 0.0
    load_max_delta_mm = 0.0
    max_vol_err = 0.0
    max_unloaded_vol_err = 0.0

    for spec in MUSCLE_BELLY_SPECS:
        p_orig_0 = np.asarray(spec.origin_rest_mm, dtype=np.float64)
        p_ins_0 = np.asarray(spec.insertion_rest_mm, dtype=np.float64)
        arch_0 = np.asarray(spec.mid_arch_rest_mm, dtype=np.float64)
        l0 = float(np.linalg.norm(p_ins_0 - p_orig_0))

        p_orig = transform_points(joint_transforms[spec.origin_frame], p_orig_0)
        p_ins = transform_points(joint_transforms[spec.insertion_frame], p_ins_0)
        rot_mid = 0.5 * (
            joint_transforms[spec.origin_frame][:3, :3]
            + joint_transforms[spec.insertion_frame][:3, :3]
        )
        arch_posed = rot_mid @ arch_0
        l_posed = float(np.linalg.norm(p_ins - p_orig))

        raw_ratio = l_posed / max(l0, 1e-6)
        lambda_s = float(np.clip(raw_ratio, 0.72, 1.35))
        lambda_r = 1.0 / math.sqrt(lambda_s)
        lambda_r_geom = 1.0 / math.sqrt(max(raw_ratio, 0.25))

        rest_v, rest_f, _, _, _ = _generate_single_muscle_geometry(
            spec=spec,
            p_orig=p_orig_0,
            p_ins=p_ins_0,
            arch_vec=arch_0,
            lambda_s=1.0,
            lambda_r=1.0,
            f_eff_m_s2=np.zeros(3, dtype=np.float64),
            include_external_load=False,
            chi_compliance_mm=chi_compliance_mm,
        )
        vol_rest = compute_signed_volume_mm3(rest_v, rest_f)

        # First pass at unloaded posed state to equalize discrete curved-arc volume precisely
        _, _, _, pre_unloaded_v, _ = _generate_single_muscle_geometry(
            spec=spec,
            p_orig=p_orig,
            p_ins=p_ins,
            arch_vec=arch_posed,
            lambda_s=lambda_s,
            lambda_r=lambda_r_geom,
            f_eff_m_s2=f_eff_m_s2,
            include_external_load=False,
            chi_compliance_mm=chi_compliance_mm,
        )
        vol_pre = compute_signed_volume_mm3(pre_unloaded_v, rest_f)
        radial_corr = math.sqrt(max(vol_rest, 1e-6) / max(vol_pre, 1e-6))

        verts, faces, scalar_field, unloaded_verts, max_disp_mm = _generate_single_muscle_geometry(
            spec=spec,
            p_orig=p_orig,
            p_ins=p_ins,
            arch_vec=arch_posed,
            lambda_s=lambda_s,
            lambda_r=lambda_r_geom,
            f_eff_m_s2=f_eff_m_s2,
            include_external_load=include_external_load,
            chi_compliance_mm=chi_compliance_mm,
            radial_correction=radial_corr,
        )

        vol_unloaded = compute_signed_volume_mm3(unloaded_verts, faces)
        vol_posed = compute_signed_volume_mm3(verts, faces)
        unloaded_vol_err = abs(vol_unloaded - vol_rest) / max(abs(vol_rest), 1e-6)
        vol_err = abs(vol_posed - vol_rest) / max(abs(vol_rest), 1e-6)

        max_unloaded_vol_err = max(max_unloaded_vol_err, unloaded_vol_err)
        max_vol_err = max(max_vol_err, vol_err)

        diff = verts - unloaded_verts
        load_diff_sq_sum += float(np.sum(diff * diff))
        load_max_delta_mm = max(load_max_delta_mm, max_disp_mm)

        normals = compute_vertex_normals(verts, faces)
        wt = is_watertight_manifold(verts, faces)
        strain_peak = float(np.clip((1.0 - lambda_s) / 0.25, -1.0, 1.0))

        state = {
            "part_name": spec.part_name,
            "group": spec.group,
            "antagonist_name": spec.antagonist_name,
            "rest_length_mm": l0,
            "posed_length_mm": l_posed,
            "lambda_s": lambda_s,
            "lambda_r": lambda_r,
            "strain_peak": strain_peak,
            "mean_scalar_strain": float(np.mean(scalar_field)),
            "fiber_striation_amplitude": 0.07,
            "volume_rest_mm3": vol_rest,
            "volume_unloaded_mm3": vol_unloaded,
            "volume_posed_mm3": vol_posed,
            "unloaded_volume_rel_error": unloaded_vol_err,
            "volume_rel_error": vol_err,
            "load_displacement_max_mm": max_disp_mm,
            "surface_area_mm2": compute_surface_area_mm2(verts, faces),
        }
        muscle_states[spec.part_name] = state

        meshes.append(
            LayerMesh(
                layer_id=2,
                layer_name="layer2_ecorche",
                part_name=spec.part_name,
                material_key="mat_layer2_ecorche",
                vertices_mm=verts,
                faces=faces,
                vertex_normals=normals,
                scalar_field=scalar_field,
                watertight=wt,
                metadata=state,
            )
        )

    load_l2_delta_mm = math.sqrt(load_diff_sq_sum)
    all_watertight = all(m.watertight for m in meshes)

    return {
        "layer_id": 2,
        "layer_name": "layer2_ecorche",
        "pose": pose,
        "meshes": meshes,
        "muscle_states": muscle_states,
        "metrics": {
            "part_count": len(meshes),
            "total_vertices": int(sum(len(m.vertices_mm) for m in meshes)),
            "total_triangles": int(sum(len(m.faces) for m in meshes)),
            "all_watertight": all_watertight,
            "max_volume_rel_error": max_vol_err,
            "max_unloaded_volume_rel_error": max_unloaded_vol_err,
            "load_l2_delta_mm": load_l2_delta_mm,
            "load_max_delta_mm": load_max_delta_mm,
            "include_external_load": include_external_load,
        },
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
    }
