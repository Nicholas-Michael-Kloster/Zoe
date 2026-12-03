"""Shared contracts, constitutional invariants, Vitruvian ratios, pose presets, and typed dataclasses."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

import numpy as np

CONTRACT_ID: str = "zoe-atelier-cgi/v1"
UPSTREAM_CONTRACT_ID: str = "zoe-morphogenesis/v1"

DEFAULT_MORPHOGENESIS_DIR: Path = Path("/media/cowboy/research/zoe-monorepo/zoe-morphogenesis")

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
                "role": "4-layer anatomical sculpting, biomechanics, soft-tissue volume conservation, 3D/4D manifolds, and multi-format geometry",
            }
        ),
        "support": MappingProxyType(
            {
                "sister": "Zoe",
                "coord": (0, 0),
                "glyph": "ruby",
                "role": "Central Creative Intelligence synthesis, constitutional compliance, and studio orchestration",
            }
        ),
        "verifier": MappingProxyType(
            {
                "sister": "Mono",
                "coord": (2, -1),
                "glyph": "sm124",
                "role": "Watertightness and clearance verification, CNSA 2.0 SHA-256/SHA-384/SHA3-384 sealing, CSP/privacy/ToS compliance",
            }
        ),
        "plates": MappingProxyType(
            {
                "sister": "Gemma",
                "coord": (0, -1),
                "glyph": "gem3",
                "role": "Studio visual plates, Da Vinci sepia/clay/ecorche/draped compositions, SVG vectors, and presentation parity",
            }
        ),
    }
)

VITRUVIAN_RATIOS: MappingProxyType[str, float] = MappingProxyType(
    {
        "golden_ratio": (1.0 + math.sqrt(5.0)) / 2.0,
        "cranial_to_stature": 0.125,
        "shoulder_width_to_stature": 0.25,
        "foot_to_stature": 1.0 / 6.0,
        "hand_to_stature": 0.10,
    }
)

JOINT_LIMITS_RAD: MappingProxyType[str, tuple[float, float]] = MappingProxyType(
    {
        "spine_pitch_rad": (-0.75, 0.75),
        "spine_roll_rad": (-0.60, 0.60),
        "neck_pitch_rad": (-0.55, 0.55),
        "cranial_yaw_rad": (-0.95, 0.95),
        "limb_curl_right_rad": (-0.85, 0.85),
        "limb_curl_left_rad": (-0.85, 0.85),
        "auxetic_phi": (0.0, 1.0),
    }
)

MATERIAL_PALETTES: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "mat_layer1_osteology": MappingProxyType(
            {
                "name": "Aged Ivory Osteology",
                "rgba": (0.878, 0.824, 0.714, 1.0),
                "roughness": 0.55,
                "metallic": 0.05,
                "subsurface": 0.05,
            }
        ),
        "mat_layer2_ecorche": MappingProxyType(
            {
                "name": "Sanguine Myology Ecorche",
                "rgba": (0.678, 0.220, 0.192, 1.0),
                "roughness": 0.48,
                "metallic": 0.0,
                "subsurface": 0.22,
            }
        ),
        "mat_layer3_surface": MappingProxyType(
            {
                "name": "Archival Terracotta Alabaster",
                "rgba": (0.835, 0.725, 0.635, 1.0),
                "roughness": 0.42,
                "metallic": 0.0,
                "subsurface": 0.18,
            }
        ),
        "mat_layer4_drapery": MappingProxyType(
            {
                "name": "Renaissance Linen Mantle",
                "rgba": (0.914, 0.875, 0.796, 1.0),
                "roughness": 0.82,
                "metallic": 0.0,
                "subsurface": 0.08,
            }
        ),
    }
)

DOROTHY_MNI152_FALLBACK: MappingProxyType[str, Any] = MappingProxyType(
    {
        "bounds_mm": {
            "x": [-68.503, 68.503],
            "y": [-104.864, 69.471],
            "z": [-48.393, 80.04],
        },
        "center_of_mass_mm": [0.0, -18.751, 15.168],
        "cortex_vertices": 81924,
        "full_span_mm": [137.006, 174.335, 130.539],
        "source": "dorothy_mni152_fallback",
        "span_mm": [137.006, 174.335, 128.433],
        "template": "ICBM152 / AAL-116 / CIT168 (MNI152 stereotaxic millimeters)",
        "total_vertices": 120320,
        "unit": "mm",
    }
)

POSE_PRESETS: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "vitruvian_neutral": MappingProxyType(
            {
                "name": "vitruvian_neutral",
                "spine_pitch_rad": 0.0,
                "spine_roll_rad": 0.0,
                "neck_pitch_rad": 0.0,
                "cranial_yaw_rad": 0.0,
                "limb_curl_right_rad": 0.0,
                "limb_curl_left_rad": 0.0,
                "auxetic_phi": 0.7385,
                "gravity_m_s2": (0.0, 0.0, -9.81),
                "acceleration_m_s2": (0.0, 0.0, 0.0),
            }
        ),
        "contrapposto_flex": MappingProxyType(
            {
                "name": "contrapposto_flex",
                "spine_pitch_rad": 0.22,
                "spine_roll_rad": -0.16,
                "neck_pitch_rad": 0.14,
                "cranial_yaw_rad": 0.18,
                "limb_curl_right_rad": 0.62,
                "limb_curl_left_rad": -0.18,
                "auxetic_phi": 0.7385,
                "gravity_m_s2": (0.0, 0.0, -9.81),
                "acceleration_m_s2": (0.8, 0.0, 1.4),
            }
        ),
        "dynamic_reach": MappingProxyType(
            {
                "name": "dynamic_reach",
                "spine_pitch_rad": 0.38,
                "spine_roll_rad": 0.12,
                "neck_pitch_rad": -0.18,
                "cranial_yaw_rad": -0.25,
                "limb_curl_right_rad": 0.78,
                "limb_curl_left_rad": 0.45,
                "auxetic_phi": 0.85,
                "gravity_m_s2": (0.0, 0.0, -9.81),
                "acceleration_m_s2": (2.5, 1.2, 3.2),
            }
        ),
    }
)


def _validate_finite_float(value: Any, field_name: str, bounds: tuple[float, float] | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)):
        raise ValueError(f"{field_name} must be a real numeric scalar, got {type(value).__name__}")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{field_name} must be finite, got {fval!r}")
    if bounds is not None:
        lo, hi = bounds
        if fval < lo or fval > hi:
            raise ValueError(f"{field_name}={fval} is outside allowed limits [{lo}, {hi}]")
    return fval


def _validate_vec3(value: Any, field_name: str) -> tuple[float, float, float]:
    if isinstance(value, (str, bytes)) or not hasattr(value, "__len__"):
        raise ValueError(f"{field_name} must be a 3-element sequence")
    seq = list(value)
    if len(seq) != 3:
        raise ValueError(f"{field_name} must have length 3, got {len(seq)}")
    return (
        _validate_finite_float(seq[0], f"{field_name}[0]"),
        _validate_finite_float(seq[1], f"{field_name}[1]"),
        _validate_finite_float(seq[2], f"{field_name}[2]"),
    )


@dataclass(frozen=True)
class PoseState:
    """Validated articulated pose and external acceleration state."""

    name: str = "vitruvian_neutral"
    spine_pitch_rad: float = 0.0
    spine_roll_rad: float = 0.0
    neck_pitch_rad: float = 0.0
    cranial_yaw_rad: float = 0.0
    limb_curl_right_rad: float = 0.0
    limb_curl_left_rad: float = 0.0
    auxetic_phi: float = 0.7385
    gravity_m_s2: tuple[float, float, float] = (0.0, 0.0, -9.81)
    acceleration_m_s2: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("PoseState.name must be a non-empty string")
        for attr, bounds in JOINT_LIMITS_RAD.items():
            val = _validate_finite_float(getattr(self, attr), attr, bounds)
            object.__setattr__(self, attr, val)
        object.__setattr__(self, "gravity_m_s2", _validate_vec3(self.gravity_m_s2, "gravity_m_s2"))
        object.__setattr__(self, "acceleration_m_s2", _validate_vec3(self.acceleration_m_s2, "acceleration_m_s2"))

    @classmethod
    def from_preset(cls, preset_name: str) -> PoseState:
        if preset_name not in POSE_PRESETS:
            raise ValueError(f"Unknown pose preset {preset_name!r}; expected one of {sorted(POSE_PRESETS)}")
        cfg = POSE_PRESETS[preset_name]
        return cls(
            name=str(cfg["name"]),
            spine_pitch_rad=float(cfg["spine_pitch_rad"]),
            spine_roll_rad=float(cfg["spine_roll_rad"]),
            neck_pitch_rad=float(cfg["neck_pitch_rad"]),
            cranial_yaw_rad=float(cfg["cranial_yaw_rad"]),
            limb_curl_right_rad=float(cfg["limb_curl_right_rad"]),
            limb_curl_left_rad=float(cfg["limb_curl_left_rad"]),
            auxetic_phi=float(cfg["auxetic_phi"]),
            gravity_m_s2=tuple(float(v) for v in cfg["gravity_m_s2"]),
            acceleration_m_s2=tuple(float(v) for v in cfg["acceleration_m_s2"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "spine_pitch_rad": self.spine_pitch_rad,
            "spine_roll_rad": self.spine_roll_rad,
            "neck_pitch_rad": self.neck_pitch_rad,
            "cranial_yaw_rad": self.cranial_yaw_rad,
            "limb_curl_right_rad": self.limb_curl_right_rad,
            "limb_curl_left_rad": self.limb_curl_left_rad,
            "auxetic_phi": self.auxetic_phi,
            "gravity_m_s2": list(self.gravity_m_s2),
            "acceleration_m_s2": list(self.acceleration_m_s2),
        }


@dataclass
class MorphogenesisInputBundle:
    """Read-only ingested CAD/kinematic bundle from zoe-morphogenesis or fallback."""

    source_dir: Path
    upstream_contract_id: str
    dorothy_envelope: dict[str, Any]
    stage3_metrics: dict[str, Any]
    urdf_links: dict[str, dict[str, Any]]
    urdf_joints: dict[str, dict[str, Any]]
    mujoco_joints: dict[str, dict[str, Any]]
    link_meshes_mm: dict[str, tuple[np.ndarray, np.ndarray]]
    split_limb_meshes_mm: dict[str, tuple[np.ndarray, np.ndarray]]
    source_mode: Literal["morphogenesis_disk_artifacts", "deterministic_fallback"]
    upstream_report_sha256: str = ""


@dataclass
class LayerMesh:
    """Validated triangulated 3D mesh for a single anatomical or drapery part."""

    layer_id: int
    layer_name: str
    part_name: str
    material_key: str
    vertices_mm: np.ndarray
    faces: np.ndarray
    vertex_normals: np.ndarray
    scalar_field: np.ndarray | None = None
    watertight: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.layer_id not in (1, 2, 3, 4):
            raise ValueError(f"layer_id must be 1, 2, 3, or 4, got {self.layer_id!r}")
        if not self.layer_name or not self.part_name or not self.material_key:
            raise ValueError("layer_name, part_name, and material_key must be non-empty")

        verts = np.asarray(self.vertices_mm, dtype=np.float64)
        faces = np.asarray(self.faces, dtype=np.int64)
        normals = np.asarray(self.vertex_normals, dtype=np.float64)

        if verts.ndim != 2 or verts.shape[1] != 3 or verts.shape[0] < 3:
            raise ValueError(f"{self.part_name}: vertices_mm must have shape (N>=3, 3), got {verts.shape}")
        if not np.all(np.isfinite(verts)):
            raise ValueError(f"{self.part_name}: vertices_mm contains non-finite values")
        if faces.ndim != 2 or faces.shape[1] != 3 or faces.shape[0] < 1:
            raise ValueError(f"{self.part_name}: faces must have shape (M>=1, 3), got {faces.shape}")
        if np.any(faces < 0) or np.any(faces >= verts.shape[0]):
            raise ValueError(f"{self.part_name}: face index out of bounds [0, {verts.shape[0]})")
        if normals.shape != verts.shape or not np.all(np.isfinite(normals)):
            raise ValueError(f"{self.part_name}: vertex_normals must be finite with shape {verts.shape}")

        if self.scalar_field is not None:
            scalar = np.asarray(self.scalar_field, dtype=np.float64)
            if scalar.shape != (verts.shape[0],) or not np.all(np.isfinite(scalar)):
                raise ValueError(
                    f"{self.part_name}: scalar_field must be finite with shape ({verts.shape[0]},), got {scalar.shape}"
                )
            self.scalar_field = scalar

        self.vertices_mm = verts
        self.faces = faces
        self.vertex_normals = normals


@dataclass
class StudioAssembly:
    """Complete 4-layer articulated Da Vinci anatomical-to-drapery assembly for one pose."""

    contract_id: str
    pose: PoseState
    input_bundle: MorphogenesisInputBundle
    landmarks_mm: dict[str, list[float]]
    joint_transforms: dict[str, np.ndarray]
    layers: dict[int, list[LayerMesh]]
    metrics: dict[str, Any]
    constitutional_flags: dict[str, Any]
