"""Milestone M3b tests: multi-format 3D exporters, Blender 4.x studio scripts, and WebGL2 bundle."""

from __future__ import annotations

import ast
import base64
import json
import shutil
import struct
from pathlib import Path

import numpy as np
import pytest

from zoe_atelier_cgi import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    POSE_PRESETS,
    PoseState,
    check_no_em_dash_or_ai_branding,
    is_watertight_manifold,
    load_binary_stl,
)
from zoe_atelier_cgi.blender_scripts import generate_blender_scripts, validate_blender_script
from zoe_atelier_cgi.exporters import (
    export_all_static_artifacts,
    export_gltf_glb,
    export_layer_stls,
    export_obj_mtl,
    export_usda,
    write_viewer_bundle,
)
from zoe_atelier_cgi.layer4_drapery import assemble_all_layers


@pytest.fixture(scope="module")
def contrapposto_assembly(morphogenesis_bundle):
    return assemble_all_layers(morphogenesis_bundle, PoseState.from_preset("contrapposto_flex"))


def test_obj_mtl_and_binary_stl_exports(tmp_path: Path, contrapposto_assembly) -> None:
    obj_path = tmp_path / "zoe_atelier_4layer.obj"
    mtl_path = tmp_path / "zoe_atelier_4layer.mtl"
    obj_info = export_obj_mtl(contrapposto_assembly, obj_path, mtl_path)

    assert obj_path.is_file() and mtl_path.is_file()
    assert obj_info["vertices"] == contrapposto_assembly.metrics["total_vertices"]
    assert obj_info["triangles"] == contrapposto_assembly.metrics["total_triangles"]

    mtl_text = mtl_path.read_text(encoding="utf-8")
    for mat_key in ("mat_layer1_osteology", "mat_layer2_ecorche", "mat_layer3_surface", "mat_layer4_drapery"):
        assert f"newmtl {mat_key}" in mtl_text
    assert "\u2014" not in mtl_text

    obj_text = obj_path.read_text(encoding="utf-8")
    assert "mtllib zoe_atelier_4layer.mtl" in obj_text
    for gname in ("layer1_osteology", "layer2_ecorche", "layer3_surface", "layer4_drapery"):
        assert f"g {gname}" in obj_text
    assert "vn " in obj_text
    assert "\u2014" not in obj_text

    stl_info = export_layer_stls(contrapposto_assembly, tmp_path)
    combined_stl = Path(stl_info["combined"]["path"])
    raw = combined_stl.read_bytes()
    assert not raw[:80].lstrip().lower().startswith(b"solid")
    tri_count = struct.unpack("<I", raw[80:84])[0]
    assert tri_count == contrapposto_assembly.metrics["total_triangles"]
    assert len(raw) == 84 + tri_count * 50

    for lid in ("1", "2", "3", "4"):
        lp = Path(stl_info["layers"][lid]["path"])
        lraw = lp.read_bytes()
        assert not lraw[:80].lstrip().lower().startswith(b"solid")
        ltri = struct.unpack("<I", lraw[80:84])[0]
        assert len(lraw) == 84 + ltri * 50
        if lid == "3":
            v3, f3 = load_binary_stl(lp, dedup_decimals=4)
            assert is_watertight_manifold(v3, f3) is True


def test_gltf_glb_si_meters_yup_and_usda_exports(tmp_path: Path, contrapposto_assembly) -> None:
    gltf_path = tmp_path / "zoe_atelier_4layer.gltf"
    glb_path = tmp_path / "zoe_atelier_4layer.glb"
    g_info = export_gltf_glb(contrapposto_assembly, gltf_path, glb_path)

    assert gltf_path.is_file() and glb_path.is_file()
    assert g_info["mesh_count"] > 50

    gltf_doc = json.loads(gltf_path.read_text(encoding="utf-8"))
    assert gltf_doc["asset"]["version"] == "2.0"
    assert gltf_doc["asset"]["extras"]["contract_id"] == CONTRACT_ID
    assert gltf_doc["asset"]["extras"]["constitutional_flags"] == dict(CONSTITUTIONAL_FLAGS)
    assert len(gltf_doc["nodes"]) >= len(gltf_doc["meshes"]) + 4
    assert len(gltf_doc["materials"]) == 4
    assert any(m.get("doubleSided") is True for m in gltf_doc["materials"])

    uri = gltf_doc["buffers"][0]["uri"]
    assert uri.startswith("data:application/octet-stream;base64,")
    decoded_bin = base64.b64decode(uri.split(",", 1)[1])
    assert len(decoded_bin) == gltf_doc["buffers"][0]["byteLength"]

    # Check SI meters Y-up bounds across POSITION accessors (~[-0.43, +0.16] m in Y)
    y_mins = []
    y_maxs = []
    for acc in gltf_doc["accessors"]:
        assert "min" in acc and "max" in acc
        if acc["type"] == "VEC3" and acc["min"][1] < -0.3:
            y_mins.append(acc["min"][1])
            y_maxs.append(acc["max"][1])
    assert y_mins and min(y_mins) < -0.35 and max(y_maxs) > 0.10

    # Verify GLB binary structure
    glb_bytes = glb_path.read_bytes()
    magic, version, total_len = struct.unpack("<III", glb_bytes[:12])
    assert magic == 0x46546C67
    assert version == 2
    assert total_len == len(glb_bytes)
    assert total_len % 4 == 0
    j_len, j_type = struct.unpack("<II", glb_bytes[12:20])
    assert j_type == 0x4E4F534A
    glb_json = json.loads(glb_bytes[20 : 20 + j_len].decode("utf-8"))
    assert glb_json["asset"]["version"] == "2.0"
    b_off = 20 + j_len
    b_len, b_type = struct.unpack("<II", glb_bytes[b_off : b_off + 8])
    assert b_type == 0x004E4942
    assert b_len % 4 == 0

    # Verify OpenUSD .usda
    usda_path = tmp_path / "zoe_atelier_4layer.usda"
    u_info = export_usda(contrapposto_assembly, usda_path)
    usda_text = usda_path.read_text(encoding="utf-8")
    assert usda_text.startswith("#usda 1.0")
    assert 'upAxis = "Z"' in usda_text
    assert "metersPerUnit = 0.001" in usda_text
    assert 'defaultPrim = "ZoeAtelierStudio"' in usda_text
    assert "UsdPreviewSurface" in usda_text
    for scope in ("Layer1_Osteology", "Layer2_Ecorche", "Layer3_Surface", "Layer4_Drapery"):
        assert f'def Scope "{scope}"' in usda_text
    assert u_info["mesh_prims"] == sum(len(contrapposto_assembly.layers[i]) for i in (1, 2, 3, 4))
    assert check_no_em_dash_or_ai_branding(usda_text, _path="usda") == []


def test_blender_scripts_ast_and_blender4_safety(tmp_path: Path) -> None:
    info = generate_blender_scripts(tmp_path / "blender")
    assert info["blender_installed"] is (shutil.which("blender") is not None)

    for fname in ("blender_studio_scene.py", "blender_render_plates.py"):
        script_path = tmp_path / "blender" / fname
        assert script_path.is_file()
        v = validate_blender_script(script_path)
        assert v["ast_valid"] is True
        src = script_path.read_text(encoding="utf-8")
        tree = ast.parse(src)
        imported = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        assert not (imported & {"numpy", "scipy", "PIL", "matplotlib"})
        assert "import_scene.obj" not in src

    scene_src = (tmp_path / "blender" / "blender_studio_scene.py").read_text(encoding="utf-8")
    assert "bpy.data.meshes.new" in scene_src
    assert "from_pydata" in scene_src
    assert "import_scene.gltf" in scene_src
    assert '"Specular IOR Level" in bsdf.inputs' in scene_src
    assert '"Subsurface Weight" in bsdf.inputs' in scene_src
    for col_name in ("Layer1_Osteology", "Layer2_Ecorche", "Layer3_Surface", "Layer4_Drapery"):
        assert col_name in scene_src
    assert "Key_Warm_Chiaroscuro" in scene_src


def test_viewer_bundle_schema_and_parameterization(tmp_path: Path, morphogenesis_bundle) -> None:
    viewer_dir = tmp_path / "viewer_custom"
    v_info = write_viewer_bundle(
        morphogenesis_bundle,
        viewer_dir,
        plate_url_prefix="../assets/plates/",
        portrait_path="../assets/zoe-official-portrait.jpg",
    )
    json_path = Path(v_info["json_path"])
    js_path = Path(v_info["js_path"])
    assert json_path.is_file() and js_path.is_file()

    js_text = js_path.read_text(encoding="utf-8")
    assert js_text.startswith("window.ZOE_ATELIER_DATA=")
    assert js_text.endswith(";\n")

    bundle_data = json.loads(json_path.read_text(encoding="utf-8"))
    assert bundle_data["contract_id"] == CONTRACT_ID
    assert bundle_data["portrait_path"] == "../assets/zoe-official-portrait.jpg"
    assert bundle_data["default_pose"] == "contrapposto_flex"
    assert len(bundle_data["plates"]) == 5
    assert all(p["src"].startswith("../assets/plates/") for p in bundle_data["plates"])
    assert set(bundle_data["poses"].keys()) == set(POSE_PRESETS.keys())

    for pose_name, pdata in bundle_data["poses"].items():
        assert set(pdata.keys()) == {"pose", "landmarks_mm", "com_mm", "metrics", "layers"}
        assert len(pdata["com_mm"]) == 3
        assert set(pdata["layers"].keys()) == {"1", "2", "3", "4"}
        assert pdata["metrics"]["layer3"]["all_watertight"] is True
        assert pdata["metrics"]["layer3_min_clearance_mm"] >= 1.0
        assert pdata["metrics"]["layer4_min_clearance_mm"] >= 1.5
        for lid in ("1", "2", "3", "4"):
            assert len(pdata["layers"][lid]) >= 1
            for part in pdata["layers"][lid]:
                assert len(part["positions"]) % 3 == 0
                assert len(part["normals"]) == len(part["positions"])
                assert len(part["indices"]) % 3 == 0


def test_m3b_source_hygiene() -> None:
    root = Path(__file__).resolve().parents[1]
    targets = [
        root / "src" / "zoe_atelier_cgi" / "exporters.py",
        root / "src" / "zoe_atelier_cgi" / "blender_scripts.py",
        root / "src" / "zoe_atelier_cgi" / "plates.py",
        root / "src" / "zoe_atelier_cgi" / "cli.py",
        root / "scripts" / "run_atelier_suite.py",
        root / "tests" / "test_exporters_and_blender.py",
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Forbidden U+2014 em dash in {path}"
        violations = check_no_em_dash_or_ai_branding(text, _path=path.name)
        assert violations == [], f"Hygiene violation in {path}: {violations}"
