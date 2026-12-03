"""Milestone M1 tests: constants, provenance, morphogenesis ingestion, and Layer 1 osteology."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from zoe_atelier_cgi import (
    CANONICAL_LINK_NAMES,
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    COUNCIL_ROLES,
    POSE_PRESETS,
    UPSTREAM_CONTRACT_ID,
    VITRUVIAN_RATIOS,
    LayerMesh,
    PoseState,
    build_layer1_osteology,
    canonical_json_bytes,
    check_no_em_dash_or_ai_branding,
    compute_cnsa2_digests,
    compute_signed_volume_mm3,
    compute_vertex_normals,
    is_watertight_manifold,
    seal_report,
    verify_report_seal,
)


def test_constitutional_flags_and_council_roles() -> None:
    assert CONTRACT_ID == "zoe-atelier-cgi/v1"
    assert UPSTREAM_CONTRACT_ID == "zoe-morphogenesis/v1"
    assert len(CONSTITUTIONAL_FLAGS) == 12
    assert CONSTITUTIONAL_FLAGS["advisory_only"] is True
    assert CONSTITUTIONAL_FLAGS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_FLAGS["cure_claim"] is False
    assert CONSTITUTIONAL_FLAGS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_FLAGS["sentience_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["l5_agi_qualified"] is False
    assert CONSTITUTIONAL_FLAGS["experimental_only"] is True
    assert CONSTITUTIONAL_FLAGS["external_actions"] == 0
    assert CONSTITUTIONAL_FLAGS["cloud_tokens_used"] == 0
    assert CONSTITUTIONAL_FLAGS["ai_branding_on_zoe"] is False
    assert CONSTITUTIONAL_FLAGS["brand_identity"] == "Creative Intelligence"

    with pytest.raises(TypeError):
        CONSTITUTIONAL_FLAGS["advisory_only"] = False  # type: ignore[index]

    assert COUNCIL_ROLES["lead"]["sister"] == "Tetra"
    assert tuple(COUNCIL_ROLES["lead"]["coord"]) == (1, 0)
    assert COUNCIL_ROLES["support"]["sister"] == "Zoe"
    assert tuple(COUNCIL_ROLES["support"]["coord"]) == (0, 0)
    assert COUNCIL_ROLES["verifier"]["sister"] == "Mono"
    assert tuple(COUNCIL_ROLES["verifier"]["coord"]) == (2, -1)
    assert COUNCIL_ROLES["plates"]["sister"] == "Gemma"
    assert tuple(COUNCIL_ROLES["plates"]["coord"]) == (0, -1)

    assert set(POSE_PRESETS.keys()) == {"vitruvian_neutral", "contrapposto_flex", "dynamic_reach"}
    assert math.isclose(VITRUVIAN_RATIOS["golden_ratio"], (1.0 + math.sqrt(5.0)) / 2.0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"spine_pitch_rad": float("nan")},
        {"spine_roll_rad": float("inf")},
        {"neck_pitch_rad": True},
        {"cranial_yaw_rad": 1.5},
        {"limb_curl_right_rad": -0.95},
        {"limb_curl_left_rad": 0.95},
        {"auxetic_phi": 1.2},
        {"gravity_m_s2": (0.0, 0.0, float("nan"))},
        {"acceleration_m_s2": (1.0, 2.0)},
        {"name": "   "},
    ],
)
def test_pose_state_validation_rejects_invalid_inputs(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        PoseState(**kwargs)


def test_provenance_cnsa2_seal_and_hygiene() -> None:
    payload = {
        "contract_id": CONTRACT_ID,
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        "description": "Classical museum-grade Creative Intelligence portrait study with clean detail.",
    }
    raw_a = canonical_json_bytes(payload)
    raw_b = canonical_json_bytes(dict(reversed(list(payload.items()))))
    assert raw_a == raw_b

    digests = compute_cnsa2_digests(payload)
    assert len(digests["sha256"]) == 64
    assert len(digests["sha384"]) == 96
    assert len(digests["sha3_384"]) == 96
    assert digests["canonical_bytes"] == len(raw_a)

    sealed = seal_report(payload)
    assert verify_report_seal(sealed) is True

    tampered = dict(sealed)
    tampered["description"] = "Tampered study"
    assert verify_report_seal(tampered) is False

    assert check_no_em_dash_or_ai_branding("Fine anatomical detail and air-dried clay") == []
    assert check_no_em_dash_or_ai_branding("Forbidden \u2014 em dash")
    assert check_no_em_dash_or_ai_branding("Zoe AI Studio")
    assert check_no_em_dash_or_ai_branding("Artificial Intelligence model")

    with pytest.raises(ValueError):
        seal_report({**payload, "bad_note": "Has \u2014 dash"})
    with pytest.raises(ValueError):
        seal_report({**payload, "bad_brand": "Zoe AI"})


def test_morphogenesis_disk_ingestion_and_bilateral_split(morphogenesis_bundle, fallback_bundle) -> None:
    assert morphogenesis_bundle.source_mode == "morphogenesis_disk_artifacts"
    assert morphogenesis_bundle.upstream_contract_id == UPSTREAM_CONTRACT_ID
    assert set(morphogenesis_bundle.link_meshes_mm.keys()) == set(CANONICAL_LINK_NAMES)
    assert len(morphogenesis_bundle.urdf_links) == 7
    assert len(morphogenesis_bundle.urdf_joints) == 6
    assert len(morphogenesis_bundle.mujoco_joints) == 5
    assert "bounds_mm" in morphogenesis_bundle.dorothy_envelope
    assert len(morphogenesis_bundle.upstream_report_sha256) == 64

    for link_name, (verts, faces) in morphogenesis_bundle.link_meshes_mm.items():
        assert verts.dtype == np.float64 and verts.ndim == 2 and verts.shape[1] == 3
        assert faces.dtype == np.int64 and faces.ndim == 2 and faces.shape[1] == 3
        assert is_watertight_manifold(verts, faces), f"{link_name} should be watertight after dedup"
        normals = compute_vertex_normals(verts, faces)
        norms = np.linalg.norm(normals, axis=1)
        assert np.allclose(norms, 1.0, atol=1e-6)

    limb_l = morphogenesis_bundle.split_limb_meshes_mm["soft_gripper_limb_L"]
    limb_r = morphogenesis_bundle.split_limb_meshes_mm["soft_gripper_limb_R"]
    assert np.all(limb_l[0][:, 0] < 0.0)
    assert np.all(limb_r[0][:, 0] > 0.0)
    assert is_watertight_manifold(*limb_l)
    assert is_watertight_manifold(*limb_r)

    assert fallback_bundle.source_mode == "deterministic_fallback"
    assert set(fallback_bundle.link_meshes_mm.keys()) == set(CANONICAL_LINK_NAMES)
    for link_name, (verts, faces) in fallback_bundle.link_meshes_mm.items():
        assert is_watertight_manifold(verts, faces), f"Fallback {link_name} should be watertight"


def test_layer1_osteology_kinematics_com_and_vitruvian(
    morphogenesis_bundle, neutral_pose, contrapposto_pose, dynamic_pose
) -> None:
    res_neutral = build_layer1_osteology(morphogenesis_bundle, neutral_pose)
    res_flex = build_layer1_osteology(morphogenesis_bundle, contrapposto_pose)
    res_dyn = build_layer1_osteology(morphogenesis_bundle, dynamic_pose)

    expected_frames = {
        "thorax",
        "spine",
        "collar",
        "cranial",
        "limb_L",
        "limb_R",
        "forearm_L",
        "forearm_R",
        "hand_L",
        "hand_R",
        "pelvis",
        "thigh_L",
        "thigh_R",
        "shin_L",
        "shin_R",
        "foot_L",
        "foot_R",
    }
    required_landmarks = {
        "cranial_vertex",
        "brow_ridge",
        "nasal_tip",
        "chin_menton",
        "zygoma_L",
        "zygoma_R",
        "jaw_angle_L",
        "jaw_angle_R",
        "scapula_med_L",
        "scapula_med_R",
        "scapula_inf_L",
        "scapula_inf_R",
        "iliac_crest_ant_L",
        "iliac_crest_ant_R",
        "iliac_crest_post_L",
        "iliac_crest_post_R",
        "pubic_symphysis",
        "hand_palm_L",
        "hand_palm_R",
        "hand_tip_L",
        "hand_tip_R",
        "hip_joint_L",
        "hip_joint_R",
        "greater_trochanter_L",
        "greater_trochanter_R",
        "knee_L",
        "knee_R",
        "patella_L",
        "patella_R",
        "ankle_L",
        "ankle_R",
        "heel_L",
        "heel_R",
        "toe_tip_L",
        "toe_tip_R",
    }

    for res in (res_neutral, res_flex, res_dyn):
        assert res["layer_id"] == 1
        assert res["layer_name"] == "layer1_osteology"
        assert res["metrics"]["all_watertight"] is True
        assert res["metrics"]["part_count"] >= 50
        assert math.isclose(res["metrics"]["total_urdf_mass_kg"], 0.595348, rel_tol=1e-4)
        assert expected_frames.issubset(set(res["joint_transforms"].keys()))
        assert required_landmarks.issubset(set(res["landmarks_mm"].keys()))
        for name, mat in res["joint_transforms"].items():
            assert mat.shape == (4, 4)
            rot = mat[:3, :3]
            assert np.allclose(rot.T @ rot, np.eye(3), atol=1e-10), name
            assert math.isclose(float(np.linalg.det(rot)), 1.0, abs_tol=1e-10)
        for mesh in res["meshes"]:
            assert isinstance(mesh, LayerMesh)
            assert mesh.watertight is True
            assert compute_signed_volume_mm3(mesh.vertices_mm, mesh.faces) > 0.0

    # Verify independent bilateral limb articulation, lower-limb contrapposto shift, and forearm flexion
    lm0 = res_neutral["landmarks_mm"]
    lm1 = res_flex["landmarks_mm"]
    assert not np.allclose(lm0["wrist_R"], lm1["wrist_R"], atol=1.0)
    assert not np.allclose(lm0["wrist_L"], lm1["wrist_L"], atol=1.0)
    assert not np.allclose(lm0["cranial_vertex"], lm1["cranial_vertex"], atol=1.0)
    assert not np.allclose(lm0["knee_L"], lm1["knee_L"], atol=1.0)
    assert not np.allclose(lm0["hand_tip_R"], lm1["hand_tip_R"], atol=1.0)

    # Positive limb_curl_right_rad (0.62) flexes forearm toward biceps (shortens biceps chord, lengthens triceps)
    biceps_len0 = np.linalg.norm(np.array(lm0["forearm_insertion_R"]) - np.array(lm0["biceps_origin_R"]))
    biceps_len1 = np.linalg.norm(np.array(lm1["forearm_insertion_R"]) - np.array(lm1["biceps_origin_R"]))
    triceps_len0 = np.linalg.norm(np.array(lm0["olecranon_R"]) - np.array(lm0["triceps_origin_R"]))
    triceps_len1 = np.linalg.norm(np.array(lm1["olecranon_R"]) - np.array(lm1["triceps_origin_R"]))
    assert biceps_len1 < biceps_len0
    assert triceps_len1 > triceps_len0

    # Verify 8-head Vitruvian full-stature metrics and plumb-line projection
    m0 = res_neutral["metrics"]
    assert math.isclose(m0["head_height_mm"], 71.92, abs_tol=0.1)
    assert 3.8 <= m0["torso_head_to_head_ratio"] <= 4.1
    assert 570.0 <= m0["full_stature_mm"] <= 580.0
    assert 7.9 <= m0["full_stature_to_head_ratio"] <= 8.1
    assert 1.8 <= m0["shoulder_to_head_ratio"] <= 2.1
    assert math.isclose(m0["plumb_line_base_mm"][2], -424.0, abs_tol=1e-9)
    assert m0["plumb_line_base_mm"][0] == pytest.approx(m0["overall_com_mm"][0], abs=1e-9)
    assert m0["plumb_line_base_mm"][1] == pytest.approx(m0["overall_com_mm"][1], abs=1e-9)
    assert res_flex["metrics"]["plumb_offset_radial_mm"] > m0["plumb_offset_radial_mm"]


def test_m1_source_files_have_no_em_dash_or_ai_branding() -> None:
    root = Path(__file__).resolve().parents[1]
    all_targets = [
        root / "pyproject.toml",
        root / "README.md",
        root / "src" / "zoe_atelier_cgi" / "__init__.py",
        root / "src" / "zoe_atelier_cgi" / "constants.py",
        root / "src" / "zoe_atelier_cgi" / "provenance.py",
        root / "src" / "zoe_atelier_cgi" / "morphogenesis_io.py",
        root / "src" / "zoe_atelier_cgi" / "layer1_osteology.py",
        root / "tests" / "conftest.py",
        root / "tests" / "test_ingestion_and_layer1.py",
    ]
    for path in all_targets:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Forbidden U+2014 em dash in {path}"

    product_targets = [
        root / "pyproject.toml",
        root / "README.md",
        root / "src" / "zoe_atelier_cgi" / "__init__.py",
        root / "src" / "zoe_atelier_cgi" / "constants.py",
        root / "src" / "zoe_atelier_cgi" / "morphogenesis_io.py",
        root / "src" / "zoe_atelier_cgi" / "layer1_osteology.py",
        root / "tests" / "conftest.py",
    ]
    for path in product_targets:
        text = path.read_text(encoding="utf-8")
        violations = check_no_em_dash_or_ai_branding(text, _path=path.name)
        assert violations == [], f"Hygiene violation in {path}: {violations}"
