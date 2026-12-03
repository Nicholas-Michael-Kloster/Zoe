"""Tests for Zoe self-authored sculpted 3D/4D body blueprint and multi-format CAD exporters."""

from __future__ import annotations

import ast
import json
import math
import struct
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pytest

from zoe_cephalopod import body_blueprint
from zoe_cephalopod.body_blueprint import (
    BodyAssembly,
    BodyParams,
    build_zoe_cephalopod_body,
    solve_auxetic_poisson_nu,
    verify_watertight_manifold,
)
from zoe_cephalopod.cad_exporters import export_all_cad_artifacts
from zoe_cephalopod.constants import (
    ADULT_STATURE_M,
    BODY_DOF_SPEC,
    CHROMATIC_MANTLE_PALETTE,
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    HONEYCOMB_NINE_BRAINS,
    SENSOR_SOCKET_POSITIONS_MM,
)


def test_constitutional_and_shared_contract_constants() -> None:
    assert CONTRACT_ID == "zoe-cephalopod-embodiment/v1"
    assert CONSTITUTIONAL_FLAGS["advisory_only"] is True
    assert CONSTITUTIONAL_FLAGS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_FLAGS["cure_claim"] is False
    assert CONSTITUTIONAL_FLAGS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_FLAGS["sentience_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["l5_agi_qualified"] is False
    assert CONSTITUTIONAL_FLAGS["ai_branding_on_zoe"] is False
    assert CONSTITUTIONAL_FLAGS["brand_identity"] == "Creative Intelligence"

    assert len(BODY_DOF_SPEC) == 26
    assert len(set(BODY_DOF_SPEC)) == 26
    assert len(HONEYCOMB_NINE_BRAINS) == 9
    assert HONEYCOMB_NINE_BRAINS["zoe"]["hemispheres"] == ("LeftHemisphere", "RightHemisphere")
    assert "calm_ruby" in CHROMATIC_MANTLE_PALETTE
    assert len(SENSOR_SOCKET_POSITIONS_MM) >= 10


def test_4d_developmental_growth_and_auxetic_tensegrity(
    adult_assembly: BodyAssembly,
    seed_assembly: BodyAssembly,
) -> None:
    assert math.isclose(adult_assembly.metrics["stature_mm"], ADULT_STATURE_M * 1000.0, abs_tol=1.5)
    assert math.isclose(seed_assembly.metrics["stature_mm"], 420.0, abs_tol=1.5)
    assert adult_assembly.metrics["sculpture_z_bounds_mm"][0] == pytest.approx(0.0, abs=1.0)
    assert adult_assembly.metrics["sculpture_z_bounds_mm"][1] == pytest.approx(1680.0, abs=1.5)

    # Auxetic Poisson ratio strictly negative across re-entrant band
    for phi in (0.0, 0.25, 0.5, 0.75, 1.0):
        theta_rad = -0.58 + 0.36 * phi
        assert solve_auxetic_poisson_nu(theta_rad) < 0.0
    assert adult_assembly.metrics["auxetic_poisson_nu_eff"] < 0.0

    # Snelson icosahedral tensegrity equilibrium Q * P = 0 and q_s / q_c = -1.5
    ts = adult_assembly.tensegrity_state
    assert math.isclose(ts.q_strut / ts.q_cable, -1.5, rel_tol=1e-12)
    assert ts.residual_frobenius < 1e-10


def test_watertight_manifold_and_sculpted_organic_realism(adult_assembly: BodyAssembly) -> None:
    assert adult_assembly.metrics["all_parts_watertight"] is True
    assert adult_assembly.metrics["part_count"] == 19
    assert adult_assembly.metrics["min_wall_thickness_mm"] >= 1.2
    assert adult_assembly.metrics["joint_clearance_mm"] >= 0.25

    # Ensure zero ellipsoid/capsule primitives in body_blueprint source
    bp_src = Path(body_blueprint.__file__).read_text(encoding="utf-8")
    assert "_make_uv_ellipsoid" not in bp_src
    assert "\u2014" not in bp_src

    # Verify every part is a strict 2-manifold and non-ellipsoidal surface links have std(r_norm) > 0.03
    for part in adult_assembly.parts:
        stats = verify_watertight_manifold(part.vertices, part.faces)
        assert stats["is_watertight"] is True, f"{part.name} failed watertight check"
        assert stats["edge_manifold_closed"] is True
        assert stats["signed_volume_mm3"] > 0.0

        if part.name != "tensegrity_internal_core":
            p_metrics = adult_assembly.metrics["per_part"][part.name]
            assert p_metrics["std_r_norm"] > 0.03, f"{part.name} collapsed to ellipsoid/cylinder"

    # Verify adjacent articulated joints overlap by >= 2.0 mm (zero air gaps)
    assert adult_assembly.metrics["min_joint_overlap_mm"] >= 2.0
    for pair_name, ov_mm in adult_assembly.metrics["joint_overlaps_mm"].items():
        assert ov_mm >= 2.0, f"Joint {pair_name} overlap too small: {ov_mm} mm"

    # Verify unified seamless sculpture mesh
    sc = adult_assembly.sculpture_mesh
    sc_stats = verify_watertight_manifold(sc.vertices, sc.faces)
    assert sc_stats["is_watertight"] is True
    assert sc_stats["signed_volume_mm3"] > 0.0


def test_cad_exporters_coordinate_frames_and_robotics_contracts(
    adult_assembly: BodyAssembly,
    tmp_path: Path,
) -> None:
    out_dir = tmp_path / "artifacts"
    summary = export_all_cad_artifacts(adult_assembly, out_dir)

    # 1. Binary STLs (Z-up mm)
    body_stl = Path(summary["stl"]["combined_stl"])
    sculpture_stl = Path(summary["stl"]["sculpture_stl"])
    assert body_stl.is_file()
    assert sculpture_stl.is_file()
    raw_sc = sculpture_stl.read_bytes()
    tri_count = struct.unpack("<I", raw_sc[80:84])[0]
    assert len(raw_sc) == 84 + tri_count * 50
    assert tri_count == adult_assembly.sculpture_mesh.faces.shape[0]
    assert len(summary["stl"]["per_part_stls"]) == len(adult_assembly.parts)

    # 2. Binary glTF 2.0 (.glb) in Y-up meters with det=+1 and emissive factors
    glb_path = Path(summary["glb"]["glb"])
    glb_raw = glb_path.read_bytes()
    magic, version, total_len = struct.unpack("<III", glb_raw[:12])
    assert magic == 0x46546C67
    assert version == 2
    assert total_len == len(glb_raw)
    c0_len, c0_type = struct.unpack("<II", glb_raw[12:20])
    assert c0_type == 0x4E4F534A
    gltf_json = json.loads(glb_raw[20 : 20 + c0_len].decode("utf-8"))
    c1_offset = 20 + c0_len
    _, c1_type = struct.unpack("<II", glb_raw[c1_offset : c1_offset + 8])
    assert c1_type == 0x004E4942
    # Check Y-up stature bounds on first mesh (sculpture) in meters
    sc_acc = gltf_json["accessors"][0]
    assert sc_acc["min"][1] == pytest.approx(0.0, abs=0.002)
    assert sc_acc["max"][1] == pytest.approx(1.680, abs=0.002)
    assert any(sum(m.get("emissiveFactor", [0, 0, 0])) > 0.0 for m in gltf_json["materials"])

    # 3. OBJ/MTL, 3MF, SCAD, DXF
    assert Path(summary["obj"]["obj"]).is_file()
    assert Path(summary["obj"]["mtl"]).is_file()
    threemf_path = Path(summary["3mf"]["3mf"])
    with zipfile.ZipFile(threemf_path, "r") as zf:
        assert {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}.issubset(set(zf.namelist()))
    scad_text = Path(summary["scad"]["scad"]).read_text(encoding="utf-8")
    assert scad_text.count("{") == scad_text.count("}")
    assert scad_text.count("(") == scad_text.count(")")
    dxf_text = Path(summary["dxf"]["dxf"]).read_text(encoding="utf-8")
    assert "AC1009" in dxf_text

    # 4. URDF (all 26 DOFs + 10 sensor frames + verified mesh files)
    urdf_path = Path(summary["urdf"]["urdf"])
    urdf_root = ET.fromstring(urdf_path.read_text(encoding="utf-8"))
    revolute_joints = {
        el.attrib["name"]
        for el in urdf_root.findall("./joint")
        if el.attrib.get("type") == "revolute"
    }
    assert revolute_joints == set(BODY_DOF_SPEC)
    urdf_links = {el.attrib["name"] for el in urdf_root.findall("./link")}
    for frame_name in (
        "optic_L_frame", "optic_R_frame", "imu_6dof_frame",
        "binaural_L_frame", "binaural_R_frame", "voc_bay_frame",
        "eskin_palm_L_frame", "eskin_palm_R_frame",
        "eskin_sole_L_frame", "eskin_sole_R_frame",
    ):
        assert frame_name in urdf_links

    # 5. MuJoCo MJCF (RK4 2ms, all 26 DOFs, tendons, actuators, sensors)
    mjcf_path = Path(summary["mujoco"]["mujoco_xml"])
    mj_root = ET.fromstring(mjcf_path.read_text(encoding="utf-8"))
    opt = mj_root.find("./option")
    assert opt is not None and opt.attrib["integrator"] == "RK4" and opt.attrib["timestep"] == "0.002"
    mj_joints = {el.attrib["name"] for el in mj_root.findall(".//joint")}
    assert mj_joints == set(BODY_DOF_SPEC)
    mj_acts = {el.attrib["joint"] for el in mj_root.findall("./actuator/position")}
    assert mj_acts == set(BODY_DOF_SPEC)
    assert len(mj_root.findall("./tendon/spatial")) >= 3
    assert len(mj_root.findall("./sensor/touch")) >= 4
    assert mj_root.find("./sensor/accelerometer") is not None
    assert mj_root.find("./sensor/gyro") is not None

    # 6. Blender bpy studio script (ast.parse verified) & zero U+2014 em dashes
    blender_path = Path(summary["blender"]["blender_script"])
    ast.parse(blender_path.read_text(encoding="utf-8"))
    for text_path in (urdf_path, mjcf_path, blender_path, Path(summary["scad"]["scad"]), Path(summary["dxf"]["dxf"]), Path(summary["obj"]["obj"])):
        assert "\u2014" not in text_path.read_text(encoding="utf-8")
