"""Constitutional constants, multi-material zones, and MNI152 cranial bounds."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import Any

import numpy as np

CONTRACT_ID: str = "zoe-morphogenesis/v1"

COUNCIL_ROLES: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "lead": MappingProxyType(
            {
                "sister": "Tetra",
                "coord": (1, 0),
                "glyph": "tetris",
                "role": "3D/4D CAD morphogenesis, computational biomechanics, spatial lattice & mesh slicing",
            }
        ),
        "support": MappingProxyType(
            {
                "sister": "Zoe",
                "coord": (0, 0),
                "glyph": "ruby",
                "role": "Central coordination & Body-to-Mind Creative Intelligence synthesis",
            }
        ),
        "verifier": MappingProxyType(
            {
                "sister": "Mono",
                "coord": (2, -1),
                "glyph": "sm124",
                "role": "Formal verification, CNSA 2.0 SHA-256/SHA-384 receipts, privacy & constitutional firewall",
            }
        ),
        "calibration": MappingProxyType(
            {
                "sister": "Sage",
                "coord": (-1, 1),
                "glyph": "hat",
                "role": "SymPy symbolic derivations, Kloster A_tau(p), Theorem 13 & Theorem 15 calibration",
            }
        ),
    }
)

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

MATERIAL_ZONES: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "rigid_chassis": MappingProxyType(
            {
                "name": "rigid_chassis",
                "material": "PA12 / Carbon-Nylon",
                "youngs_modulus_pa": 1.8e9,
                "poisson_ratio": 0.35,
                "density_kg_m3": 1150.0,
                "color_hex": "#94A3B8",
                "rgba": (0.580, 0.639, 0.722, 1.0),
                "description": "Structural cranial bay and tensegrity compression struts",
            }
        ),
        "compliant_flexure": MappingProxyType(
            {
                "name": "compliant_flexure",
                "material": "TPU 95A / Pebax",
                "youngs_modulus_pa": 2.6e7,
                "poisson_ratio": 0.45,
                "density_kg_m3": 1200.0,
                "color_hex": "#18B8BF",
                "rgba": (0.094, 0.722, 0.749, 1.0),
                "description": "Compliant spine flexure hinges and elastic joint cradles",
            }
        ),
        "auxetic_4d_lattice": MappingProxyType(
            {
                "name": "auxetic_4d_lattice",
                "material": "Stimulus-responsive SMP / hydrogel lattice",
                "youngs_modulus_pa": 1.2e7,
                "youngs_modulus_min_pa": 0.8e6,
                "youngs_modulus_max_pa": 4.5e7,
                "poisson_ratio": -0.45,
                "poisson_ratio_min": -0.65,
                "poisson_ratio_max": 0.42,
                "density_kg_m3": 1080.0,
                "color_hex": "#F43F5E",
                "rgba": (0.957, 0.247, 0.369, 1.0),
                "description": "4D programmable re-entrant auxetic thorax shell and 44-segment acoustic resonator",
            }
        ),
        "soft_actuator_tendon": MappingProxyType(
            {
                "name": "soft_actuator_tendon",
                "material": "Pneumatic / tendon elastomer chamber",
                "youngs_modulus_pa": 0.45e6,
                "poisson_ratio": 0.49,
                "density_kg_m3": 1050.0,
                "color_hex": "#F8CC30",
                "rgba": (0.973, 0.800, 0.188, 1.0),
                "description": "Soft tension cables and bilateral articulated manipulator chambers",
            }
        ),
    }
)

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
        # constants.py -> zoe_morphogenesis -> src -> zoe-morphogenesis -> zoe-monorepo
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
