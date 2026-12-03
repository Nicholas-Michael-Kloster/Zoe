"""Milestone M2 tests: Layer 4 Verlet/PBD flowing Renaissance drapery collision, folds, and 4D assembly."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from zoe_atelier_cgi import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    PoseState,
    StudioAssembly,
    build_layer1_osteology,
    check_no_em_dash_or_ai_branding,
)
from zoe_atelier_cgi.layer2_ecorche import build_layer2_ecorche
from zoe_atelier_cgi.layer3_surface import build_layer3_surface
from zoe_atelier_cgi.layer4_drapery import (
    CLOTH_NU,
    CLOTH_NV,
    assemble_all_layers,
    build_layer4_drapery,
)


@pytest.mark.parametrize("preset_name", ["vitruvian_neutral", "contrapposto_flex", "dynamic_reach"])
def test_layer4_drapery_topology_collision_and_fold_energy(morphogenesis_bundle, preset_name: str) -> None:
    pose = PoseState.from_preset(preset_name)
    l1 = build_layer1_osteology(morphogenesis_bundle, pose)
    l2 = build_layer2_ecorche(morphogenesis_bundle, pose, l1)
    l3 = build_layer3_surface(
        bundle=morphogenesis_bundle,
        pose=pose,
        layer1_meshes=l1["meshes"],
        layer1_landmarks=l1["landmarks_mm"],
        joint_transforms=l1["joint_transforms"],
        layer2_meshes=l2["meshes"],
    )
    l4 = build_layer4_drapery(pose=pose, layer3_meshes=l3["meshes"], layer1_landmarks=l1["landmarks_mm"])

    assert l4["layer_id"] == 4
    assert l4["layer_name"] == "layer4_drapery"
    assert l4["metrics"]["part_count"] == 1
    assert l4["metrics"]["min_clearance_mm"] >= 1.5
    assert l4["metrics"]["mean_fold_curvature_mm"] > 0.0
    assert l4["metrics"]["fold_energy_ratio"] > 0.0

    cloth = l4["meshes"][0]
    assert cloth.part_name == "layer4_renaissance_mantle"
    assert cloth.material_key == "mat_layer4_drapery"
    assert cloth.watertight is False
    assert len(cloth.vertices_mm) == CLOTH_NU * CLOTH_NV == 2464
    assert len(cloth.faces) == 2 * (CLOTH_NU - 1) * (CLOTH_NV - 1) == 4730
    assert float(np.min(cloth.vertices_mm[:, 2])) < -200.0

    norms = np.linalg.norm(cloth.vertex_normals, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-6)
    assert cloth.scalar_field is not None
    assert float(np.min(cloth.scalar_field)) >= 0.0
    assert float(np.max(cloth.scalar_field)) <= 1.0


def test_layer4_pose_acceleration_and_auxetic_sensitivity(
    morphogenesis_bundle, neutral_pose, contrapposto_pose
) -> None:
    asm_neutral = assemble_all_layers(morphogenesis_bundle, neutral_pose)
    asm_flex = assemble_all_layers(morphogenesis_bundle, contrapposto_pose)

    assert isinstance(asm_flex, StudioAssembly)
    assert asm_flex.contract_id == CONTRACT_ID
    assert set(asm_flex.layers.keys()) == {1, 2, 3, 4}
    assert asm_flex.constitutional_flags == dict(CONSTITUTIONAL_FLAGS)

    v_neutral = asm_neutral.layers[4][0].vertices_mm
    v_flex = asm_flex.layers[4][0].vertices_mm
    pose_delta = float(np.linalg.norm(v_flex - v_neutral))
    assert pose_delta > 10.0

    # Acceleration sensitivity on identical joint angles and Layer 3
    l3_meshes = asm_neutral.layers[3]
    l1_landmarks = asm_neutral.landmarks_mm
    pose_no_acc = PoseState(name="no_acc", acceleration_m_s2=(0.0, 0.0, 0.0), auxetic_phi=0.7385)
    pose_hi_acc = PoseState(name="hi_acc", acceleration_m_s2=(3.2, 1.5, 2.8), auxetic_phi=0.7385)
    l4_no_acc = build_layer4_drapery(pose_no_acc, l3_meshes, l1_landmarks)
    l4_hi_acc = build_layer4_drapery(pose_hi_acc, l3_meshes, l1_landmarks)
    acc_delta = float(np.linalg.norm(l4_hi_acc["meshes"][0].vertices_mm - l4_no_acc["meshes"][0].vertices_mm))
    assert acc_delta > 1.0

    # 4D auxetic hem coupling sensitivity on identical pose and acceleration
    pose_lo_phi = PoseState(name="lo_phi", auxetic_phi=0.10)
    pose_hi_phi = PoseState(name="hi_phi", auxetic_phi=0.90)
    l4_lo_phi = build_layer4_drapery(pose_lo_phi, l3_meshes, l1_landmarks)
    l4_hi_phi = build_layer4_drapery(pose_hi_phi, l3_meshes, l1_landmarks)
    phi_delta = float(np.linalg.norm(l4_hi_phi["meshes"][0].vertices_mm - l4_lo_phi["meshes"][0].vertices_mm))
    assert phi_delta > 0.5


def test_layer4_source_hygiene() -> None:
    root = Path(__file__).resolve().parents[1]
    targets = [
        root / "src" / "zoe_atelier_cgi" / "layer4_drapery.py",
        root / "tests" / "test_layer4_drapery_collision.py",
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Forbidden U+2014 em dash in {path}"
        violations = check_no_em_dash_or_ai_branding(text, _path=path.name)
        assert violations == [], f"Hygiene violation in {path}: {violations}"
