"""Independent Gate 2 empirical challenge and regression tests for zoe-atelier-cgi."""

from __future__ import annotations

import ast
import base64
import copy
import json
import math
import re
import struct
from pathlib import Path

import numpy as np
import pytest

from zoe_atelier_cgi import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    JOINT_LIMITS_RAD,
    PoseState,
    check_no_em_dash_or_ai_branding,
    is_watertight_manifold,
    seal_report,
    verify_report_seal,
)
from zoe_atelier_cgi.layer1_osteology import build_layer1_osteology
from zoe_atelier_cgi.layer2_ecorche import build_layer2_ecorche
from zoe_atelier_cgi.layer4_drapery import assemble_all_layers

ATELIER_ROOT: Path = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR: Path = ATELIER_ROOT / "artifacts"
VIEWER_DIR: Path = ATELIER_ROOT / "viewer"

_ALLOWED_BLENDER_MODULES: frozenset[str] = frozenset(
    {
        "__future__",
        "argparse",
        "bpy",
        "bmesh",
        "json",
        "math",
        "mathutils",
        "pathlib",
        "sys",
        "blender_studio_scene",
    }
)


# ---------------------------------------------------------------------------
# 1. Boundary & Adversarial Input Probes
# ---------------------------------------------------------------------------


def test_pose_state_extreme_joint_corners_and_loads_accepted() -> None:
    pos_corner = PoseState(
        name="pos_corner",
        spine_pitch_rad=0.75,
        spine_roll_rad=0.60,
        neck_pitch_rad=0.55,
        cranial_yaw_rad=0.95,
        limb_curl_right_rad=0.85,
        limb_curl_left_rad=0.85,
        auxetic_phi=1.0,
        gravity_m_s2=(0.0, 0.0, 0.0),
        acceleration_m_s2=(5.0, -4.0, 6.0),
    )
    neg_corner = PoseState(
        name="neg_corner",
        spine_pitch_rad=-0.75,
        spine_roll_rad=-0.60,
        neck_pitch_rad=-0.55,
        cranial_yaw_rad=-0.95,
        limb_curl_right_rad=-0.85,
        limb_curl_left_rad=-0.85,
        auxetic_phi=0.0,
        gravity_m_s2=(0.0, 0.0, -9.81),
        acceleration_m_s2=(0.0, 0.0, 0.0),
    )
    for attr, (lo, hi) in JOINT_LIMITS_RAD.items():
        assert math.isclose(getattr(neg_corner, attr), lo, abs_tol=1e-12)
        assert math.isclose(getattr(pos_corner, attr), hi, abs_tol=1e-12)


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"spine_pitch_rad": 0.75 + 1e-6},
        {"spine_pitch_rad": -0.75 - 1e-6},
        {"spine_roll_rad": 0.60 + 1e-6},
        {"spine_roll_rad": -0.60 - 1e-6},
        {"neck_pitch_rad": 0.55 + 1e-6},
        {"neck_pitch_rad": -0.55 - 1e-6},
        {"cranial_yaw_rad": 0.95 + 1e-6},
        {"cranial_yaw_rad": -0.95 - 1e-6},
        {"limb_curl_right_rad": 0.85 + 1e-6},
        {"limb_curl_left_rad": -0.85 - 1e-6},
        {"auxetic_phi": -1e-6},
        {"auxetic_phi": 1.0 + 1e-6},
        {"spine_pitch_rad": float("nan")},
        {"spine_roll_rad": float("-inf")},
        {"neck_pitch_rad": float("inf")},
        {"cranial_yaw_rad": False},
        {"auxetic_phi": True},
        {"gravity_m_s2": (0.0, True, -9.81)},
        {"acceleration_m_s2": (5.0, float("inf"), 0.0)},
        {"gravity_m_s2": "0,0,0"},
        {"name": ""},
    ],
)
def test_pose_state_rejects_adversarial_inputs(bad_kwargs: dict) -> None:
    with pytest.raises(ValueError):
        PoseState(**bad_kwargs)


def test_auxetic_phi_and_gravity_acceleration_boundaries(morphogenesis_bundle) -> None:
    pose_zero_g = PoseState(
        name="zero_g",
        gravity_m_s2=(0.0, 0.0, 0.0),
        acceleration_m_s2=(0.0, 0.0, 0.0),
        auxetic_phi=0.0,
    )
    pose_hi_acc = PoseState(
        name="hi_acc",
        gravity_m_s2=(0.0, 0.0, 0.0),
        acceleration_m_s2=(5.0, -4.0, 6.0),
        auxetic_phi=1.0,
    )
    l1 = build_layer1_osteology(morphogenesis_bundle, pose_zero_g)
    l2_zero = build_layer2_ecorche(morphogenesis_bundle, pose_zero_g, l1)
    l2_hi = build_layer2_ecorche(morphogenesis_bundle, pose_hi_acc, l1)

    assert l2_zero["metrics"]["load_l2_delta_mm"] == pytest.approx(0.0, abs=1e-12)
    assert l2_hi["metrics"]["load_l2_delta_mm"] > 50.0

    asm_phi0 = assemble_all_layers(morphogenesis_bundle, PoseState(name="phi_0", auxetic_phi=0.0))
    asm_phi1 = assemble_all_layers(morphogenesis_bundle, PoseState(name="phi_1", auxetic_phi=1.0))

    assert asm_phi0.metrics["layer3"]["all_watertight"] is True
    assert asm_phi0.metrics["layer3"]["min_clearance_mm"] >= 1.0
    assert asm_phi0.metrics["layer4"]["min_clearance_mm"] >= 1.5
    assert asm_phi1.metrics["layer3"]["all_watertight"] is True
    assert asm_phi1.metrics["layer3"]["min_clearance_mm"] >= 1.0
    assert asm_phi1.metrics["layer4"]["min_clearance_mm"] >= 1.5

    cloth_delta = float(
        np.linalg.norm(asm_phi1.layers[4][0].vertices_mm - asm_phi0.layers[4][0].vertices_mm)
    )
    assert cloth_delta > 1.0


def test_extreme_pose_4layer_watertightness_and_clearance(morphogenesis_bundle) -> None:
    extreme_pose = PoseState(
        name="extreme_pose_probe",
        spine_pitch_rad=0.75,
        spine_roll_rad=-0.60,
        limb_curl_right_rad=0.85,
    )
    asm = assemble_all_layers(morphogenesis_bundle, extreme_pose)

    assert asm.metrics["layer1"]["all_watertight"] is True
    assert asm.metrics["layer2"]["all_watertight"] is True
    assert asm.metrics["layer2"]["max_volume_rel_error"] <= 0.03
    assert asm.metrics["layer3"]["all_watertight"] is True
    for m in asm.layers[3]:
        assert m.watertight is True
        assert is_watertight_manifold(m.vertices_mm, m.faces) is True
    assert asm.metrics["layer3"]["min_clearance_mm"] >= 1.0, (
        f"Layer 3 enclosure failed at extreme pose: min_clearance_mm={asm.metrics['layer3']['min_clearance_mm']:.4f}"
    )
    assert asm.metrics["layer4"]["min_clearance_mm"] >= 1.5, (
        f"Layer 4 cloth collision failed at extreme pose: min_clearance_mm={asm.metrics['layer4']['min_clearance_mm']:.4f}"
    )


# ---------------------------------------------------------------------------
# 2. Export Format Differential & Schema Integrity Probes
# ---------------------------------------------------------------------------


def _parse_obj_vertices_and_faces(obj_path: Path) -> tuple[np.ndarray, int]:
    verts: list[tuple[float, float, float]] = []
    face_count = 0
    for line in obj_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("v "):
            _, xs, ys, zs = line.split()
            verts.append((float(xs), float(ys), float(zs)))
        elif line.startswith("f "):
            face_count += 1
    return np.asarray(verts, dtype=np.float64), face_count


def test_glb_gltf_obj_stl_differential_parity() -> None:
    obj_path = ARTIFACTS_DIR / "zoe_atelier_4layer.obj"
    glb_path = ARTIFACTS_DIR / "zoe_atelier_4layer.glb"
    gltf_path = ARTIFACTS_DIR / "zoe_atelier_4layer.gltf"
    stl_path = ARTIFACTS_DIR / "zoe_atelier_4layer.stl"

    for p in (obj_path, glb_path, gltf_path, stl_path):
        assert p.is_file(), f"Missing exported artifact: {p}"

    obj_verts_mm, obj_tris = _parse_obj_vertices_and_faces(obj_path)
    obj_min_mm = np.min(obj_verts_mm, axis=0)
    obj_max_mm = np.max(obj_verts_mm, axis=0)
    expected_yup_min_m = np.array([obj_min_mm[0], obj_min_mm[2], -obj_max_mm[1]], dtype=np.float64) * 0.001
    expected_yup_max_m = np.array([obj_max_mm[0], obj_max_mm[2], -obj_min_mm[1]], dtype=np.float64) * 0.001

    glb_bytes = glb_path.read_bytes()
    magic, version, total_len = struct.unpack("<III", glb_bytes[:12])
    assert magic == 0x46546C67
    assert version == 2
    assert total_len == len(glb_bytes)
    assert total_len % 4 == 0

    j_len, j_type = struct.unpack("<II", glb_bytes[12:20])
    assert j_type == 0x4E4F534A
    assert j_len % 4 == 0
    glb_json_bytes = glb_bytes[20 : 20 + j_len]
    glb_doc = json.loads(glb_json_bytes.decode("utf-8"))

    b_off = 20 + j_len
    b_len, b_type = struct.unpack("<II", glb_bytes[b_off : b_off + 8])
    assert b_type == 0x004E4942
    assert b_len % 4 == 0
    assert b_off + 8 + b_len == total_len
    glb_bin = glb_bytes[b_off + 8 : b_off + 8 + b_len]

    gltf_doc = json.loads(gltf_path.read_text(encoding="utf-8"))
    uri = gltf_doc["buffers"][0]["uri"]
    assert uri.startswith("data:application/octet-stream;base64,")
    gltf_bin = base64.b64decode(uri.split(",", 1)[1])
    assert gltf_bin == glb_bin

    gltf_doc_cmp = copy.deepcopy(gltf_doc)
    del gltf_doc_cmp["buffers"][0]["uri"]
    assert gltf_doc_cmp == glb_doc

    pos_acc_indices = sorted(
        {
            prim["attributes"]["POSITION"]
            for mesh in glb_doc["meshes"]
            for prim in mesh["primitives"]
        }
    )
    idx_acc_indices = sorted(
        {
            prim["indices"]
            for mesh in glb_doc["meshes"]
            for prim in mesh["primitives"]
        }
    )

    glb_verts_list: list[np.ndarray] = []
    for acc_idx in pos_acc_indices:
        acc = glb_doc["accessors"][acc_idx]
        bv = glb_doc["bufferViews"][acc["bufferView"]]
        start = bv["byteOffset"] + acc.get("byteOffset", 0)
        end = start + acc["count"] * 12
        assert end <= len(glb_bin)
        arr = np.frombuffer(glb_bin[start:end], dtype="<f4").reshape(-1, 3)
        glb_verts_list.append(arr)

    glb_verts_m = np.concatenate(glb_verts_list, axis=0)
    assert len(glb_verts_m) == len(obj_verts_mm)

    glb_tri_indices_count = sum(glb_doc["accessors"][idx]["count"] for idx in idx_acc_indices)
    assert glb_tri_indices_count == 3 * obj_tris

    glb_min_m = np.min(glb_verts_m.astype(np.float64), axis=0)
    glb_max_m = np.max(glb_verts_m.astype(np.float64), axis=0)
    assert np.allclose(glb_min_m, expected_yup_min_m, atol=1e-4)
    assert np.allclose(glb_max_m, expected_yup_max_m, atol=1e-4)

    stl_bytes = stl_path.read_bytes()
    stl_tri_count = struct.unpack("<I", stl_bytes[80:84])[0]
    assert stl_tri_count == obj_tris
    assert len(stl_bytes) == 84 + stl_tri_count * 50


def test_usda_schema_scopes_units_and_hygiene() -> None:
    usda_path = ARTIFACTS_DIR / "zoe_atelier_4layer.usda"
    assert usda_path.is_file()
    text = usda_path.read_text(encoding="utf-8")

    assert text.startswith("#usda 1.0")
    assert 'upAxis = "Z"' in text
    assert "metersPerUnit = 0.001" in text
    assert 'defaultPrim = "ZoeAtelierStudio"' in text
    assert "\u2014" not in text
    assert check_no_em_dash_or_ai_branding(text, _path="zoe_atelier_4layer.usda") == []

    for scope in ("Layer1_Osteology", "Layer2_Ecorche", "Layer3_Surface", "Layer4_Drapery"):
        assert f'def Scope "{scope}"' in text

    glb_doc = json.loads((ARTIFACTS_DIR / "zoe_atelier_4layer.gltf").read_text(encoding="utf-8"))
    mesh_prims = re.findall(r'def Mesh "', text)
    assert len(mesh_prims) == len(glb_doc["meshes"])


def test_blender_scripts_ast_socket_guards_and_imports() -> None:
    blender_dir = ARTIFACTS_DIR / "blender"
    scene_path = blender_dir / "blender_studio_scene.py"
    render_path = blender_dir / "blender_render_plates.py"
    assert scene_path.is_file() and render_path.is_file()

    for path in (scene_path, render_path):
        src = path.read_text(encoding="utf-8")
        assert "\u2014" not in src
        assert check_no_em_dash_or_ai_branding(src, _path=path.name) == []
        assert "import_scene.obj" not in src

        tree = ast.parse(src, filename=str(path))
        imported_roots: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_roots.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_roots.add(node.module.split(".")[0])
        unexpected = imported_roots - _ALLOWED_BLENDER_MODULES
        assert unexpected == set(), f"Unexpected external imports in {path.name}: {unexpected}"

    scene_src = scene_path.read_text(encoding="utf-8")
    assert '"Specular IOR Level" in bsdf.inputs' in scene_src
    assert '"Subsurface Weight" in bsdf.inputs' in scene_src
    assert '"Base Color" in bsdf.inputs' in scene_src
    assert '"Roughness" in bsdf.inputs' in scene_src
    assert '"Metallic" in bsdf.inputs' in scene_src
    assert "mesh.from_pydata" in scene_src


# ---------------------------------------------------------------------------
# 3. Determinism, Constitutional Tamper, & Free Policy Probes
# ---------------------------------------------------------------------------


def test_assemble_all_layers_bitwise_determinism(morphogenesis_bundle) -> None:
    pose = PoseState.from_preset("contrapposto_flex")
    asm_a = assemble_all_layers(morphogenesis_bundle, pose)
    asm_b = assemble_all_layers(morphogenesis_bundle, pose)

    for lid in (1, 2, 3, 4):
        parts_a = asm_a.layers[lid]
        parts_b = asm_b.layers[lid]
        assert len(parts_a) == len(parts_b)
        for pa, pb in zip(parts_a, parts_b):
            assert pa.part_name == pb.part_name
            assert np.array_equal(pa.vertices_mm, pb.vertices_mm), (
                f"Non-deterministic vertices in Layer {lid} part {pa.part_name}"
            )
            assert np.array_equal(pa.faces, pb.faces)


def test_provenance_seal_rejects_single_bit_and_field_tampering() -> None:
    payload = {
        "contract_id": CONTRACT_ID,
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        "metrics": {"layer3_min_clearance_mm": 1.25, "layer4_min_clearance_mm": 2.1},
        "note": "Creative Intelligence studio verification",
    }
    sealed = seal_report(payload)
    assert verify_report_seal(sealed) is True

    # Flip 1 character in each cryptographic digest and canonical byte length
    for digest_key in ("sha256", "sha384", "sha3_384"):
        tampered = copy.deepcopy(sealed)
        orig = tampered["provenance"][digest_key]
        flipped = ("0" if orig[0] != "0" else "1") + orig[1:]
        tampered["provenance"][digest_key] = flipped
        assert verify_report_seal(tampered) is False

    tampered_len = copy.deepcopy(sealed)
    tampered_len["provenance"]["canonical_bytes"] += 1
    assert verify_report_seal(tampered_len) is False

    # Mutate nested body metric
    tampered_metric = copy.deepcopy(sealed)
    tampered_metric["metrics"]["layer3_min_clearance_mm"] = 1.250001
    assert verify_report_seal(tampered_metric) is False

    # Mutate constitutional flag
    tampered_flag = copy.deepcopy(sealed)
    tampered_flag["constitutional_flags"]["advisory_only"] = False
    assert verify_report_seal(tampered_flag) is False

    # Remove provenance envelope
    no_prov = copy.deepcopy(sealed)
    del no_prov["provenance"]
    assert verify_report_seal(no_prov) is False


def test_viewer_and_readme_have_zero_nonzero_dollar_prices_and_hygiene() -> None:
    price_re = re.compile(r"\$[1-9][0-9,\.]*")
    for path in (
        VIEWER_DIR / "index.html",
        VIEWER_DIR / "styles.css",
        VIEWER_DIR / "viewer.js",
        ATELIER_ROOT / "README.md",
    ):
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Forbidden em dash in {path}"
        assert price_re.findall(text) == [], f"Unexpected dollar price in {path}"
        assert check_no_em_dash_or_ai_branding(text, _path=path.name) == []
