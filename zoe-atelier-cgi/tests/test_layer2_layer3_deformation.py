"""Milestone M2 tests: Full-stature Layer 2 multi-fascicle ecorche and Layer 3 Kuhn-MT organic surface."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from zoe_atelier_cgi import (
    PoseState,
    build_layer1_osteology,
    check_no_em_dash_or_ai_branding,
    compute_signed_volume_mm3,
    is_watertight_manifold,
)
from zoe_atelier_cgi.layer2_ecorche import MUSCLE_BELLY_SPECS, build_layer2_ecorche
from zoe_atelier_cgi.layer3_surface import build_layer3_surface

CANONICAL_14_MUSCLES: frozenset[str] = frozenset(
    {
        "pectoralis_major_L",
        "pectoralis_major_R",
        "deltoid_L",
        "deltoid_R",
        "biceps_brachii_L",
        "biceps_brachii_R",
        "triceps_brachii_L",
        "triceps_brachii_R",
        "latissimus_dorsi_L",
        "latissimus_dorsi_R",
        "rectus_abdominis",
        "erector_spinae",
        "sternocleidomastoid_L",
        "sternocleidomastoid_R",
    }
)


@pytest.mark.parametrize("preset_name", ["vitruvian_neutral", "contrapposto_flex", "dynamic_reach"])
def test_layer2_full_figure_muscles_watertight_and_volume_conserving(morphogenesis_bundle, preset_name: str) -> None:
    pose = PoseState.from_preset(preset_name)
    l1 = build_layer1_osteology(morphogenesis_bundle, pose)
    l2 = build_layer2_ecorche(morphogenesis_bundle, pose, l1)

    assert l2["layer_id"] == 2
    assert l2["layer_name"] == "layer2_ecorche"
    assert l2["metrics"]["part_count"] >= 24
    assert l2["metrics"]["all_watertight"] is True
    assert l2["metrics"]["max_unloaded_volume_rel_error"] <= 0.03
    assert l2["metrics"]["max_volume_rel_error"] <= 0.03

    actual_names = {m.part_name for m in l2["meshes"]}
    assert actual_names == {s.part_name for s in MUSCLE_BELLY_SPECS}
    assert CANONICAL_14_MUSCLES.issubset(actual_names)

    for mesh in l2["meshes"]:
        assert mesh.watertight is True
        assert mesh.material_key == "mat_layer2_ecorche"
        assert is_watertight_manifold(mesh.vertices_mm, mesh.faces) is True
        assert compute_signed_volume_mm3(mesh.vertices_mm, mesh.faces) > 0.0
        norms = np.linalg.norm(mesh.vertex_normals, axis=1)
        assert np.allclose(norms, 1.0, atol=1e-6)
        assert mesh.scalar_field is not None
        assert float(np.min(mesh.scalar_field)) >= -1.0
        assert float(np.max(mesh.scalar_field)) <= 1.0
        assert mesh.metadata["fiber_striation_amplitude"] > 0.0


def test_layer2_agonist_antagonist_opposite_strain_signs(morphogenesis_bundle, contrapposto_pose) -> None:
    l1 = build_layer1_osteology(morphogenesis_bundle, contrapposto_pose)
    l2 = build_layer2_ecorche(morphogenesis_bundle, contrapposto_pose, l1)
    states = l2["muscle_states"]

    # Right elbow flexed (limb_curl_right_rad = +0.62): biceps contracts, triceps stretches
    assert states["biceps_brachii_R"]["lambda_s"] < 1.0
    assert states["biceps_brachii_R"]["lambda_r"] > 1.0
    assert states["biceps_brachii_R"]["mean_scalar_strain"] > 0.0

    assert states["triceps_brachii_R"]["lambda_s"] > 1.0
    assert states["triceps_brachii_R"]["lambda_r"] < 1.0
    assert states["triceps_brachii_R"]["mean_scalar_strain"] < 0.0

    # Left elbow extended (limb_curl_left_rad = -0.18): triceps contracts, biceps stretches
    assert states["biceps_brachii_L"]["lambda_s"] > 1.0
    assert states["biceps_brachii_L"]["lambda_r"] < 1.0
    assert states["biceps_brachii_L"]["mean_scalar_strain"] < 0.0

    assert states["triceps_brachii_L"]["lambda_s"] < 1.0
    assert states["triceps_brachii_L"]["lambda_r"] > 1.0
    assert states["triceps_brachii_L"]["mean_scalar_strain"] > 0.0

    # Trunk flexion (spine_pitch_rad = +0.22): rectus abdominis contracts, erector spinae stretches
    assert states["rectus_abdominis"]["lambda_s"] < 1.0
    assert states["rectus_abdominis"]["lambda_r"] > 1.0
    assert states["rectus_abdominis"]["mean_scalar_strain"] > 0.0

    assert states["erector_spinae"]["lambda_s"] > 1.0
    assert states["erector_spinae"]["lambda_r"] < 1.0
    assert states["erector_spinae"]["mean_scalar_strain"] < 0.0

    # Lower-limb contrapposto knee flexion: left hamstrings vs quadriceps opposite signs
    assert states["quadriceps_femoris_L"]["lambda_s"] > 1.0
    assert states["hamstrings_L"]["lambda_s"] < 1.0

    # Trunk extension reverses torso agonist/antagonist signs
    ext_pose = PoseState(name="spine_extension", spine_pitch_rad=-0.35)
    l2_ext = build_layer2_ecorche(morphogenesis_bundle, ext_pose)
    ext_states = l2_ext["muscle_states"]
    assert ext_states["rectus_abdominis"]["lambda_r"] < 1.0
    assert ext_states["erector_spinae"]["lambda_r"] > 1.0


def test_layer2_external_load_directional_displacement(morphogenesis_bundle, neutral_pose) -> None:
    l1 = build_layer1_osteology(morphogenesis_bundle, neutral_pose)
    l2_unloaded = build_layer2_ecorche(morphogenesis_bundle, neutral_pose, l1, include_external_load=False)
    l2_gravity = build_layer2_ecorche(morphogenesis_bundle, neutral_pose, l1, include_external_load=True)

    assert l2_unloaded["metrics"]["load_l2_delta_mm"] == pytest.approx(0.0, abs=1e-12)
    assert l2_gravity["metrics"]["load_l2_delta_mm"] > 10.0

    v_unloaded = np.concatenate([m.vertices_mm for m in l2_unloaded["meshes"]], axis=0)
    v_gravity = np.concatenate([m.vertices_mm for m in l2_gravity["meshes"]], axis=0)
    delta_g = v_gravity - v_unloaded
    assert float(np.linalg.norm(delta_g)) > 0.0
    assert float(np.mean(delta_g[:, 2])) < -0.5

    accel_pose = PoseState(
        name="lateral_accel",
        gravity_m_s2=(0.0, 0.0, -9.81),
        acceleration_m_s2=(3.0, 2.0, 4.0),
    )
    l2_accel = build_layer2_ecorche(morphogenesis_bundle, accel_pose, l1, include_external_load=True)
    v_accel = np.concatenate([m.vertices_mm for m in l2_accel["meshes"]], axis=0)
    delta_a = v_accel - v_gravity
    assert float(np.mean(delta_a[:, 0])) < -0.2
    assert float(np.mean(delta_a[:, 1])) < -0.1
    assert float(np.mean(delta_a[:, 2])) < -0.2


@pytest.mark.parametrize("preset_name", ["vitruvian_neutral", "contrapposto_flex", "dynamic_reach"])
def test_layer3_seamless_kuhn_mt_envelope_and_clearance(morphogenesis_bundle, preset_name: str) -> None:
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

    assert l3["layer_id"] == 3
    assert l3["layer_name"] == "layer3_surface"
    assert l3["metrics"]["part_count"] == 1
    assert l3["metrics"]["all_watertight"] is True
    assert l3["metrics"]["min_clearance_mm"] >= 1.0

    mesh = l3["meshes"][0]
    assert mesh.part_name == "layer3_full_figure_envelope"
    assert mesh.material_key == "mat_layer3_surface"
    assert mesh.watertight is True
    assert is_watertight_manifold(mesh.vertices_mm, mesh.faces) is True
    assert compute_signed_volume_mm3(mesh.vertices_mm, mesh.faces) > 0.0
    norms = np.linalg.norm(mesh.vertex_normals, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-6)


def test_layer2_and_layer3_source_hygiene() -> None:
    root = Path(__file__).resolve().parents[1]
    targets = [
        root / "src" / "zoe_atelier_cgi" / "layer2_ecorche.py",
        root / "src" / "zoe_atelier_cgi" / "layer3_surface.py",
        root / "tests" / "test_layer2_layer3_deformation.py",
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Forbidden U+2014 em dash in {path}"
        violations = check_no_em_dash_or_ai_branding(text, _path=path.name)
        assert violations == [], f"Hygiene violation in {path}: {violations}"
