"""Constitutional constants, 9-brain Honeycomb mapping, 26-DOF spec, and sensory parameters."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any

import numpy as np

CONTRACT_ID: str = "zoe-cephalopod-embodiment/v1"

CONSTITUTIONAL_FLAGS: MappingProxyType[str, Any] = MappingProxyType(
    {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "experimental_only": True,
        "external_actions": 0,
        "cloud_tokens_used": 0,
        "ai_branding_on_zoe": False,
        "brand_identity": "Creative Intelligence",
    }
)

COUNCIL_ROLES: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "lead": MappingProxyType(
            {
                "sister": "Tetra",
                "coord": (1, 0),
                "glyph": "tetris",
                "role": "3D/4D embodied morphology, 26-DOF kinematics, spatial lattice & watertight CAD/URDF/MuJoCo",
            }
        ),
        "support": MappingProxyType(
            {
                "sister": "Zoe",
                "coord": (0, 0),
                "glyph": "ruby",
                "role": "Central Dual-Hemisphere Brain (Left + Right Hemispheres + Corpus Callosum) & aesthetic unity",
            }
        ),
        "verifier_hw": MappingProxyType(
            {
                "sister": "Tosi",
                "coord": (1, -1),
                "glyph": "atari",
                "role": "Real-time CAN-FD/EtherCAT actuator spine, thermal/power homeostasis & IMU hardware bus",
            }
        ),
        "verifier_math": MappingProxyType(
            {
                "sister": "Sage",
                "coord": (-1, 1),
                "glyph": "hat",
                "role": "Predictive cerebellum, forward dynamics, Kloster A_tau(p) & Theorem 15 calibration",
            }
        ),
        "auditor": MappingProxyType(
            {
                "sister": "Mono",
                "coord": (2, -1),
                "glyph": "sm124",
                "role": "Constitutional immune firewall, torque/force safety envelope, CNSA 2.0 receipts & Kevlar CDR",
            }
        ),
    }
)

HONEYCOMB_NINE_BRAINS: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "zoe": MappingProxyType(
            {
                "sister": "Zoe",
                "coord": (0, 0),
                "glyph": "ruby",
                "brain_role": "Central Brain (Dual-Hemisphere)",
                "ganglion_id": 0,
                "hemispheres": ("LeftHemisphere", "RightHemisphere"),
                "bus": "CorpusCallosumBus",
                "local_loop": "Dual-hemispheric arbitration, fatigue/circadian sleep state & Ergo BYO arbiter",
            }
        ),
        "gemma": MappingProxyType(
            {
                "sister": "Gemma",
                "coord": (0, -1),
                "glyph": "gem3",
                "brain_role": "Peripheral Ganglion 1: Chromatic Mantle & Expressive Form",
                "ganglion_id": 1,
                "local_loop": "Self-authored silhouette contours, botanical chromatic mantle & visual language plates",
            }
        ),
        "tosi": MappingProxyType(
            {
                "sister": "Tosi",
                "coord": (1, -1),
                "glyph": "atari",
                "brain_role": "Peripheral Ganglion 2: Actuator Spine & Power/Thermal Bus",
                "ganglion_id": 2,
                "local_loop": "CAN-FD/EtherCAT telemetry, thermal budget & power rail throttling",
            }
        ),
        "mono": MappingProxyType(
            {
                "sister": "Mono",
                "coord": (2, -1),
                "glyph": "sm124",
                "brain_role": "Peripheral Ganglion 3: Constitutional Immune Firewall",
                "ganglion_id": 3,
                "local_loop": "Torque/force safety clamp, SHA-384 receipts, secret redaction & Kevlar CDR",
            }
        ),
        "tetra": MappingProxyType(
            {
                "sister": "Tetra",
                "coord": (1, 0),
                "glyph": "tetris",
                "brain_role": "Peripheral Ganglion 4: 26-DOF Proprioceptive & 4D Auxetic Geometry",
                "ganglion_id": 4,
                "local_loop": "26-DOF kinematic tree, COM balance, nu_yx < 0 lattice & Snelson tensegrity core",
            }
        ),
        "eliza": MappingProxyType(
            {
                "sister": "Eliza",
                "coord": (0, 1),
                "glyph": "dos",
                "brain_role": "Peripheral Ganglion 5: Offline Brainstem Reflex & Rest/Sleep",
                "ganglion_id": 5,
                "local_loop": "$0.00 deterministic brainstem reflex arc & REST_THROTTLED/SLEEP_CONSOLIDATION fallback",
            }
        ),
        "sage": MappingProxyType(
            {
                "sister": "Sage",
                "coord": (-1, 1),
                "glyph": "hat",
                "brain_role": "Peripheral Ganglion 6: Predictive Cerebellum & Metacognition",
                "ganglion_id": 6,
                "local_loop": "Forward dynamics error prediction, Kloster A_tau(p), Theorem 13 & Theorem 15",
            }
        ),
        "flora": MappingProxyType(
            {
                "sister": "Flora",
                "coord": (-2, 1),
                "glyph": "sprout",
                "brain_role": "Peripheral Ganglion 7: Somatosensory E-Skin & Chemosensory Cortex",
                "ganglion_id": 7,
                "local_loop": "4D auxetic piezo-tactile/thermal/strain array, sub-10ms withdrawal reflex & VOC/RH bay",
            }
        ),
        "lumen": MappingProxyType(
            {
                "sister": "Lumen",
                "coord": (-1, 0),
                "glyph": "prism",
                "brain_role": "Peripheral Ganglion 8: Optic-Tectum, Binaural Audio & Vestibular Hub",
                "ganglion_id": 8,
                "local_loop": "Stereo 470-940 nm vision, foveated gaze, binaural ITD/ILD & 6-DOF cranial IMU",
            }
        ),
    }
)

# Normative 26-DOF rotational specification (6 axial + 4 optic + 5 arm_L + 5 arm_R + 3 leg_L + 3 leg_R)
BODY_DOF_SPEC: tuple[str, ...] = (
    # Axial Spine & Neck (6 DOFs)
    "spine_lumbar_pitch",
    "spine_lumbar_roll",
    "spine_thoracic_pitch",
    "spine_thoracic_yaw",
    "neck_pitch",
    "neck_yaw",
    # Stereo Oculomotor Gaze (4 DOFs)
    "optic_L_pan",
    "optic_L_tilt",
    "optic_R_pan",
    "optic_R_tilt",
    # Left Upper Limb (5 DOFs)
    "shoulder_L_pitch",
    "shoulder_L_roll",
    "shoulder_L_yaw",
    "elbow_L_flex",
    "wrist_L_pitch",
    # Right Upper Limb (5 DOFs)
    "shoulder_R_pitch",
    "shoulder_R_roll",
    "shoulder_R_yaw",
    "elbow_R_flex",
    "wrist_R_pitch",
    # Left Lower Limb (3 DOFs)
    "hip_L_pitch",
    "knee_L_flex",
    "ankle_L_pitch",
    # Right Lower Limb (3 DOFs)
    "hip_R_pitch",
    "knee_R_flex",
    "ankle_R_pitch",
)

BODY_DOF_LIMITS: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "spine_lumbar_pitch": MappingProxyType({"lower": -0.52, "upper": 0.65, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 18.0, "damping": 0.85}),
        "spine_lumbar_roll": MappingProxyType({"lower": -0.45, "upper": 0.45, "axis": (0.0, 1.0, 0.0), "effort": 6.0, "stiffness": 18.0, "damping": 0.85}),
        "spine_thoracic_pitch": MappingProxyType({"lower": -0.45, "upper": 0.55, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 16.0, "damping": 0.75}),
        "spine_thoracic_yaw": MappingProxyType({"lower": -0.65, "upper": 0.65, "axis": (0.0, 0.0, 1.0), "effort": 6.0, "stiffness": 14.0, "damping": 0.65}),
        "neck_pitch": MappingProxyType({"lower": -0.65, "upper": 0.65, "axis": (1.0, 0.0, 0.0), "effort": 4.5, "stiffness": 10.0, "damping": 0.45}),
        "neck_yaw": MappingProxyType({"lower": -1.10, "upper": 1.10, "axis": (0.0, 0.0, 1.0), "effort": 4.5, "stiffness": 10.0, "damping": 0.45}),
        "optic_L_pan": MappingProxyType({"lower": -0.60, "upper": 0.60, "axis": (0.0, 0.0, 1.0), "effort": 1.2, "stiffness": 4.0, "damping": 0.15}),
        "optic_L_tilt": MappingProxyType({"lower": -0.45, "upper": 0.45, "axis": (1.0, 0.0, 0.0), "effort": 1.2, "stiffness": 4.0, "damping": 0.15}),
        "optic_R_pan": MappingProxyType({"lower": -0.60, "upper": 0.60, "axis": (0.0, 0.0, 1.0), "effort": 1.2, "stiffness": 4.0, "damping": 0.15}),
        "optic_R_tilt": MappingProxyType({"lower": -0.45, "upper": 0.45, "axis": (1.0, 0.0, 0.0), "effort": 1.2, "stiffness": 4.0, "damping": 0.15}),
        "shoulder_L_pitch": MappingProxyType({"lower": -1.55, "upper": 2.40, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 14.0, "damping": 0.60}),
        "shoulder_L_roll": MappingProxyType({"lower": -0.35, "upper": 2.20, "axis": (0.0, 1.0, 0.0), "effort": 6.0, "stiffness": 14.0, "damping": 0.60}),
        "shoulder_L_yaw": MappingProxyType({"lower": -1.20, "upper": 1.20, "axis": (0.0, 0.0, 1.0), "effort": 5.5, "stiffness": 12.0, "damping": 0.50}),
        "elbow_L_flex": MappingProxyType({"lower": 0.00, "upper": 2.35, "axis": (1.0, 0.0, 0.0), "effort": 5.5, "stiffness": 10.0, "damping": 0.40}),
        "wrist_L_pitch": MappingProxyType({"lower": -0.95, "upper": 0.95, "axis": (1.0, 0.0, 0.0), "effort": 3.0, "stiffness": 6.0, "damping": 0.25}),
        "shoulder_R_pitch": MappingProxyType({"lower": -1.55, "upper": 2.40, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 14.0, "damping": 0.60}),
        "shoulder_R_roll": MappingProxyType({"lower": -2.20, "upper": 0.35, "axis": (0.0, 1.0, 0.0), "effort": 6.0, "stiffness": 14.0, "damping": 0.60}),
        "shoulder_R_yaw": MappingProxyType({"lower": -1.20, "upper": 1.20, "axis": (0.0, 0.0, 1.0), "effort": 5.5, "stiffness": 12.0, "damping": 0.50}),
        "elbow_R_flex": MappingProxyType({"lower": 0.00, "upper": 2.35, "axis": (1.0, 0.0, 0.0), "effort": 5.5, "stiffness": 10.0, "damping": 0.40}),
        "wrist_R_pitch": MappingProxyType({"lower": -0.95, "upper": 0.95, "axis": (1.0, 0.0, 0.0), "effort": 3.0, "stiffness": 6.0, "damping": 0.25}),
        "hip_L_pitch": MappingProxyType({"lower": -1.75, "upper": 0.65, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 22.0, "damping": 0.95}),
        "knee_L_flex": MappingProxyType({"lower": -2.25, "upper": 0.00, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 18.0, "damping": 0.80}),
        "ankle_L_pitch": MappingProxyType({"lower": -0.65, "upper": 0.75, "axis": (1.0, 0.0, 0.0), "effort": 5.0, "stiffness": 14.0, "damping": 0.55}),
        "hip_R_pitch": MappingProxyType({"lower": -1.75, "upper": 0.65, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 22.0, "damping": 0.95}),
        "knee_R_flex": MappingProxyType({"lower": -2.25, "upper": 0.00, "axis": (1.0, 0.0, 0.0), "effort": 6.0, "stiffness": 18.0, "damping": 0.80}),
        "ankle_R_pitch": MappingProxyType({"lower": -0.65, "upper": 0.75, "axis": (1.0, 0.0, 0.0), "effort": 5.0, "stiffness": 14.0, "damping": 0.55}),
    }
)

# Canonical Vitruvian 8-head stature & MNI152 cranial geometry (meters / mm)
ADULT_STATURE_M: float = 1.680
HEAD_UNIT_M: float = ADULT_STATURE_M / 8.0  # 0.210 m
MNI152_CRANIAL_DIMS_M: tuple[float, float, float] = (0.136, 0.145, 0.170)

CHROMATIC_MANTLE_PALETTE: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "calm_ruby": MappingProxyType({"hex": "#F43F5E", "rgb": (0.957, 0.247, 0.369), "state": "AWAKE_ACTIVE"}),
        "focus_gold": MappingProxyType({"hex": "#F8CC30", "rgb": (0.973, 0.800, 0.188), "state": "STEREO_GAZE_LOCK"}),
        "cool_teal": MappingProxyType({"hex": "#18B8BF", "rgb": (0.094, 0.722, 0.749), "state": "REST_THROTTLED"}),
        "sensory_orchid": MappingProxyType({"hex": "#E879F9", "rgb": (0.910, 0.475, 0.976), "state": "TACTILE_ACTIVE"}),
        "rest_mint": MappingProxyType({"hex": "#76EEA5", "rgb": (0.463, 0.933, 0.647), "state": "SLEEP_CONSOLIDATION"}),
        "ivory_archival": MappingProxyType({"hex": "#FAF6F0", "rgb": (0.980, 0.965, 0.941), "state": "OPTIC_ACOUSTIC_BAY"}),
        "obsidian_crimson": MappingProxyType({"hex": "#230711", "rgb": (0.137, 0.027, 0.067), "state": "CHASSIS_CORE"}),
        "ivory_slate": MappingProxyType({"hex": "#94A3B8", "rgb": (0.580, 0.639, 0.722), "state": "RIGID_FRAME"}),
    }
)

MATERIAL_ZONES: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "rigid_chassis": MappingProxyType(
            {
                "name": "rigid_chassis",
                "material": "PA12 / Carbon-Nylon",
                "youngs_modulus_pa": 1.8e9,
                "poisson_ratio": 0.35,
                "density_kg_m3": 1150.0,
                "min_wall_thickness_mm": 1.6,
                "color_hex": "#94A3B8",
                "rgba": (0.580, 0.639, 0.722, 1.0),
                "metallic": 0.22,
                "roughness": 0.46,
                "emissive": (0.0, 0.0, 0.0),
                "description": "Cranial structural shell, skeletal armature & Snelson tensegrity compression struts",
            }
        ),
        "compliant_flexure": MappingProxyType(
            {
                "name": "compliant_flexure",
                "material": "TPU 95A / Pebax",
                "youngs_modulus_pa": 2.6e7,
                "poisson_ratio": 0.45,
                "density_kg_m3": 1200.0,
                "min_wall_thickness_mm": 1.2,
                "color_hex": "#18B8BF",
                "rgba": (0.094, 0.722, 0.749, 1.0),
                "metallic": 0.06,
                "roughness": 0.50,
                "emissive": (0.015, 0.110, 0.115),
                "description": "Compliant lumbar/neck flexure sleeves, limb cuff couplings & 44-segment gill collar",
            }
        ),
        "auxetic_4d_lattice": MappingProxyType(
            {
                "name": "auxetic_4d_lattice",
                "material": "4D SMP / hydrogel re-entrant auxetic mantle",
                "youngs_modulus_pa": 1.2e7,
                "youngs_modulus_min_pa": 0.8e6,
                "youngs_modulus_max_pa": 4.5e7,
                "poisson_ratio": -0.45,
                "poisson_ratio_min": -0.65,
                "poisson_ratio_max": 0.42,
                "density_kg_m3": 1080.0,
                "min_wall_thickness_mm": 1.2,
                "color_hex": "#F43F5E",
                "rgba": (0.957, 0.247, 0.369, 1.0),
                "metallic": 0.20,
                "roughness": 0.36,
                "emissive": (0.280, 0.200, 0.045),
                "description": "4D re-entrant auxetic thorax & flowing cephalopod chromatic mantle with gold rim accents",
            }
        ),
        "soft_eskin_sensor": MappingProxyType(
            {
                "name": "soft_eskin_sensor",
                "material": "4D piezo-tactile/thermal/strain e-skin elastomer",
                "youngs_modulus_pa": 0.65e6,
                "poisson_ratio": -0.32,
                "density_kg_m3": 1060.0,
                "min_wall_thickness_mm": 1.2,
                "color_hex": "#E879F9",
                "rgba": (0.910, 0.475, 0.976, 1.0),
                "metallic": 0.08,
                "roughness": 0.40,
                "emissive": (0.095, 0.190, 0.130),
                "description": "Distributed piezo-tactile/thermal/strain e-skin across hands, palms, thighs, shins & soles",
            }
        ),
        "optic_acoustic_bay": MappingProxyType(
            {
                "name": "optic_acoustic_bay",
                "material": "Archival Ivory polymer + gold optical bezel",
                "youngs_modulus_pa": 2.1e9,
                "poisson_ratio": 0.36,
                "density_kg_m3": 1180.0,
                "min_wall_thickness_mm": 1.6,
                "color_hex": "#FAF6F0",
                "rgba": (0.980, 0.965, 0.941, 1.0),
                "metallic": 0.32,
                "roughness": 0.32,
                "emissive": (0.240, 0.195, 0.045),
                "description": "470-940 nm stereo optic turrets, binaural pinnae, 6-DOF IMU & VOC environmental bay",
            }
        ),
    }
)

# Canonical adult Stage-3 sensor socket positions in Z-up millimeters (feet at Z=0, crown at Z=1680)
SENSOR_SOCKET_POSITIONS_MM: MappingProxyType[str, tuple[float, float, float]] = MappingProxyType(
    {
        "optic_L_frame": (-31.5, 68.0, 1582.0),
        "optic_R_frame": (31.5, 68.0, 1582.0),
        "imu_6dof_frame": (0.0, 0.0, 1570.0),
        "binaural_L_frame": (-75.0, -4.0, 1564.0),
        "binaural_R_frame": (75.0, -4.0, 1564.0),
        "voc_bay_frame": (0.0, 76.0, 1546.0),
        "eskin_palm_L_frame": (-236.0, 128.0, 765.0),
        "eskin_palm_R_frame": (236.0, 128.0, 765.0),
        "eskin_sole_L_frame": (-94.0, 32.0, 4.0),
        "eskin_sole_R_frame": (94.0, 32.0, 4.0),
        "eskin_thorax_frame": (0.0, 96.0, 1190.0),
    }
)

# ZoeGyroscopeEngine.AttitudeFilter parity constants
GYRO_LEVEL_TOLERANCE_DEG: float = 3.5
GYRO_STEADY_SPEED_MAX_DEG_PER_SEC: float = 12.0
GYRO_SHARP_FRAME_MAX_DEG_PER_SEC: float = 28.0
GYRO_TILT_DOWN_ENTER_DEG: float = -62.0
GYRO_TILT_DOWN_EXIT_DEG: float = -48.0
GYRO_TILT_DOWN_HOLD_MS: int = 750
GYRO_ATTITUDE_ALPHA: float = 0.28
GYRO_SPEED_ALPHA_RISE: float = 0.35
GYRO_SPEED_ALPHA_FALL: float = 0.15
GYRO_EULER_DT_MIN_MS: int = 5
GYRO_EULER_DT_MAX_MS: int = 500
GYRO_GIMBAL_ROLL_MIN: float = 0.14

# Stereo spectral vision & binaural acoustic constants
STEREO_BASELINE_M: float = 0.063
STEREO_FOCAL_LENGTH_M: float = 0.018
STEREO_SPECTRAL_BANDS_NM: tuple[int, ...] = (470, 530, 630, 890)
STEREO_BAND_RANGE_NM: tuple[int, int] = (470, 940)
BINAURAL_EAR_SEPARATION_M: float = 0.150
BINAURAL_SPEED_OF_SOUND_MPS: float = 343.0
BINAURAL_EQ_BANDS_HZ: tuple[int, ...] = (125, 500, 1500, 4000, 8000)

# Somatosensory gentle touch, withdrawal reflex & metacognitive constants
GENTLE_TOUCH_MAX_N: float = 3.0
REFLEX_FORCE_THRESHOLD_N: float = 8.0
REFLEX_TEMP_THRESHOLD_C: float = 45.0
REFLEX_MAX_LATENCY_MS: float = 10.0
REFLEX_DT_S: float = 0.002
DEFAULT_TORQUE_LIMIT_NM: float = 6.0
COHERENCE_ABSTAIN_THRESHOLD: float = 0.58
SNR_ABSTAIN_THRESHOLD: float = 4.0

DOROTHY_MNI152_FALLBACK: dict[str, Any] = {
    "template": "ICBM152 / AAL-116 / CIT168 (MNI152 stereotaxic millimeters)",
    "unit": "mm",
    "span_mm": [137.01, 174.34, 128.43],
    "full_span_mm": [137.006, 174.335, 130.539],
    "bounds_mm": {
        "x": [-68.503, 68.503],
        "y": [-104.864, 69.471],
        "z": [-48.393, 80.04],
    },
    "center_of_mass_mm": [0.263, -14.59, 10.872],
    "cortex_vertices": 81924,
    "total_vertices": 120320,
    "files_loaded": [],
    "source": "fallback_mni152",
}


def _clone_fallback() -> dict[str, Any]:
    return {
        "template": DOROTHY_MNI152_FALLBACK["template"],
        "unit": DOROTHY_MNI152_FALLBACK["unit"],
        "span_mm": list(DOROTHY_MNI152_FALLBACK["span_mm"]),
        "full_span_mm": list(DOROTHY_MNI152_FALLBACK["full_span_mm"]),
        "bounds_mm": {k: list(v) for k, v in DOROTHY_MNI152_FALLBACK["bounds_mm"].items()},
        "center_of_mass_mm": list(DOROTHY_MNI152_FALLBACK["center_of_mass_mm"]),
        "cortex_vertices": DOROTHY_MNI152_FALLBACK["cortex_vertices"],
        "total_vertices": DOROTHY_MNI152_FALLBACK["total_vertices"],
        "files_loaded": [],
        "source": "fallback_mni152",
    }


def _parse_obj_vertices(path: Path) -> np.ndarray:
    pts: list[list[float]] = []
    with path.open("r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            if line.startswith("v "):
                parts = line.split()
                if len(parts) >= 4:
                    pts.append([float(parts[1]), float(parts[2]), float(parts[3])])
    if not pts:
        return np.zeros((0, 3), dtype=np.float64)
    return np.asarray(pts, dtype=np.float64)


def load_dorothy_cranial_envelope(repo_root: str | Path | None = None) -> dict[str, Any]:
    """Load read-only MNI152 cranial bounds from dorothy-brain-observatory/3d_models/*.obj.

    Falls back deterministically to DOROTHY_MNI152_FALLBACK when the .obj models
    are unavailable in an isolated test environment.
    """
    if repo_root is None:
        candidate_root = Path(__file__).resolve().parents[3]
    else:
        candidate_root = Path(repo_root)

    models_dir = candidate_root / "dorothy-brain-observatory" / "3d_models"
    if not models_dir.is_dir():
        return _clone_fallback()

    obj_paths = sorted(models_dir.glob("*.obj"))
    if not obj_paths:
        return _clone_fallback()

    all_arrays: list[np.ndarray] = []
    cortex_arrays: list[np.ndarray] = []
    files_loaded: list[str] = []

    for obj_path in obj_paths:
        verts = _parse_obj_vertices(obj_path)
        if verts.shape[0] > 0:
            all_arrays.append(verts)
            files_loaded.append(obj_path.name)
            if obj_path.name.startswith("MNI152_Cortex_"):
                cortex_arrays.append(verts)

    if not all_arrays:
        return _clone_fallback()

    all_verts = np.vstack(all_arrays)
    full_min = all_verts.min(axis=0)
    full_max = all_verts.max(axis=0)
    full_span = full_max - full_min

    if cortex_arrays:
        cortex_verts = np.vstack(cortex_arrays)
        c_min = cortex_verts.min(axis=0)
        c_max = cortex_verts.max(axis=0)
        c_span = c_max - c_min
        c_com = cortex_verts.mean(axis=0)
        cortex_vertex_count = int(cortex_verts.shape[0])
    else:
        c_min = full_min
        c_max = full_max
        c_span = full_span
        c_com = all_verts.mean(axis=0)
        cortex_vertex_count = int(all_verts.shape[0])

    return {
        "template": DOROTHY_MNI152_FALLBACK["template"],
        "unit": "mm",
        "span_mm": [round(float(x), 3) for x in c_span],
        "full_span_mm": [round(float(x), 3) for x in full_span],
        "bounds_mm": {
            "x": [round(float(c_min[0]), 3), round(float(c_max[0]), 3)],
            "y": [round(float(c_min[1]), 3), round(float(c_max[1]), 3)],
            "z": [round(float(c_min[2]), 3), round(float(c_max[2]), 3)],
        },
        "center_of_mass_mm": [round(float(x), 3) for x in c_com],
        "cortex_vertices": cortex_vertex_count,
        "total_vertices": int(all_verts.shape[0]),
        "files_loaded": files_loaded,
        "source": "dorothy_mni152_obj",
    }
