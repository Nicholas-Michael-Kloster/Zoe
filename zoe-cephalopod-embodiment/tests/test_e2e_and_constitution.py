"""End-to-end integration, non-ellipsoid realism, CLI, plates, provenance & constitutional tests."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image
import pytest

from zoe_cephalopod import (
    BODY_DOF_SPEC,
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    BodyParams,
    build_zoe_cephalopod_body,
)
from zoe_cephalopod.cli import main as cli_main
from zoe_cephalopod.cli import run_full_suite, run_verify
from zoe_cephalopod.provenance import compute_cnsa2_digests, verify_sha256sums_manifest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def test_non_ellipsoid_sculpted_realism_and_joint_continuity() -> None:
    stage3 = build_zoe_cephalopod_body(BodyParams(stage=3))
    m = stage3.metrics
    assert m["part_count"] == 19
    assert m["kinematic_dof_count"] == len(BODY_DOF_SPEC) == 26
    assert m["all_parts_watertight"] is True
    assert m["sculpture_stats"]["is_watertight"] is True
    assert m["sculpture_stats"]["signed_volume_mm3"] > 0.0
    assert m["stature_mm"] == pytest.approx(1680.0, abs=5.0)
    assert m["min_joint_overlap_mm"] >= 2.0
    assert m["auxetic_poisson_nu_eff"] < 0.0
    assert stage3.tensegrity_state.residual_frobenius < 1e-10

    # Verify organic sculpted forms do not collapse to pure ellipsoids or cylinders
    for part_name in (
        "pelvis_thorax_mantle",
        "cranial_sensor_vault",
        "neck_binaural_collar",
        "upper_arm_L",
        "forearm_L",
        "hand_eskin_L",
        "thigh_L",
        "shin_L",
        "foot_eskin_L",
    ):
        assert m["per_part"][part_name]["std_r_norm"] > 0.03, f"{part_name} contour too uniform"


def test_e2e_full_suite_artifacts_plates_and_cnsa2_sealing(tmp_path: Path) -> None:
    report = run_full_suite(tmp_path)
    assert report["ok"] is True
    assert report["contract_id"] == CONTRACT_ID
    assert report["dof_count"] == 26
    assert report["sensory_suite"]["all_passed"] is True
    assert report["sensory_suite"]["passed_count"] == 6
    assert report["nine_brain_arbitration"]["brain_count"] == 9
    assert abs(report["nine_brain_arbitration"]["theorem15_consensus"]["brier_decomposition_residual"]) < 1e-12
    assert report["ergo_cortex_offline"]["active_tier"] == "offline_default"
    assert report["ergo_cortex_offline"]["network_calls_made"] == 0
    assert report["ergo_cortex_offline"]["cloud_cost_usd"] == 0.0
    assert report["ergo_cortex_offline"]["kevlar_negative_control_blocked"] is True
    assert report["circadian_sleep_cycle"]["post_consolidation_reset"]["new_state"] == "AWAKE_ACTIVE"

    art = tmp_path / "artifacts"
    ev = tmp_path / "evidence"

    # Binary STL + unified sculpture STL
    for stl_name in ("zoe_cephalopod_body.stl", "zoe_cephalopod_sculpture.stl"):
        stl_p = art / stl_name
        assert stl_p.is_file() and stl_p.stat().st_size > 1000

    # Binary glTF 2.0 (.glb) header & chunks
    glb_bytes = (art / "zoe_cephalopod_body.glb").read_bytes()
    magic, version, total_len = struct.unpack_from("<III", glb_bytes, 0)
    assert magic == 0x46546C67 and version == 2 and total_len == len(glb_bytes)

    # Validated 3MF OPC ZIP
    with zipfile.ZipFile(art / "zoe_cephalopod_body.3mf", "r") as zf:
        names = set(zf.namelist())
        assert {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"} <= names

    # URDF & MuJoCo MJCF XML parse cleanly and resolve all meshes
    urdf_root = ET.fromstring((art / "zoe_cephalopod_body.urdf").read_text(encoding="utf-8"))
    assert len([j for j in urdf_root.findall("./joint") if j.attrib.get("type") == "revolute"]) == 26
    for m_el in urdf_root.findall(".//mesh"):
        assert (art / m_el.attrib["filename"]).is_file()

    mj_root = ET.fromstring((art / "zoe_cephalopod_mujoco.xml").read_text(encoding="utf-8"))
    assert mj_root.find("./option").attrib["integrator"] == "RK4"
    assert len(mj_root.findall("./actuator/position")) == 26

    # Blender bpy script parses cleanly via ast.parse
    ast.parse((art / "zoe_blender_cephalopod_studio.py").read_text(encoding="utf-8"))

    # Both dark-observatory PNG plates generated and non-empty
    for png_name in ("zoe-cephalopod-embodiment.png", "zoe-9brain-nervous-system.png"):
        p_img = ev / png_name
        assert p_img.is_file() and p_img.stat().st_size > 20_000
        with Image.open(p_img) as im:
            w, h = im.size
            assert w >= 1200 and h >= 700

    # CNSA 2.0 sealed report & SHA256SUMS.cephalopod manifest
    rep_path = ev / "cephalopod-embodiment-report.json"
    assert rep_path.is_file()
    loaded = json.loads(rep_path.read_text(encoding="utf-8"))
    recomputed = compute_cnsa2_digests(loaded)
    assert loaded["provenance"]["sha256"] == recomputed["sha256"]
    assert loaded["provenance"]["sha384"] == recomputed["sha384"]
    assert loaded["provenance"]["sha3_384"] == recomputed["sha3_384"]

    chk = verify_sha256sums_manifest(tmp_path, manifest_name="SHA256SUMS.cephalopod")
    assert chk["ok"] is True and chk["checked"] >= 30


def test_cli_subcommands_and_constitutional_hygiene(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli_main(["verify", "--json"]) == 0
    v_out = json.loads(capsys.readouterr().out)
    assert v_out["ok"] is True
    assert v_out["dof_count"] == 26
    assert v_out["ergo_cloud_cost_usd"] == 0.0

    assert cli_main(["sim", "--json"]) == 0
    s_out = json.loads(capsys.readouterr().out)
    assert s_out["all_passed"] is True and s_out["passed_count"] == 6

    assert cli_main(["ergo-status", "--json"]) == 0
    e_out = json.loads(capsys.readouterr().out)
    assert e_out["profile"]["active_tier"] == "offline_default"
    assert e_out["profile"]["network_calls_made"] == 0

    assert cli_main(["build", "--out-dir", str(tmp_path), "--json"]) == 0
    b_out = json.loads(capsys.readouterr().out)
    assert b_out["ok"] is True
    assert (tmp_path / "artifacts" / "zoe_cephalopod_body.glb").is_file()

    # Constitutional invariants
    assert CONSTITUTIONAL_FLAGS["advisory_only"] is True
    assert CONSTITUTIONAL_FLAGS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_FLAGS["cure_claim"] is False
    assert CONSTITUTIONAL_FLAGS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_FLAGS["sentience_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_FLAGS["l5_agi_qualified"] is False
    assert CONSTITUTIONAL_FLAGS["ai_branding_on_zoe"] is False
    assert CONSTITUTIONAL_FLAGS["brand_identity"] == "Creative Intelligence"

    # Zero U+2014 em dashes across all source, script, test, and doc files
    bad_files: list[str] = []
    for p in PACKAGE_ROOT.rglob("*"):
        if p.is_file() and p.suffix in {".py", ".md", ".json", ".urdf", ".xml", ".scad", ".dxf", ".mtl", ".obj"}:
            if "\u2014" in p.read_text(encoding="utf-8", errors="ignore"):
                bad_files.append(str(p))
    assert not bad_files, f"U+2014 em dash detected in: {bad_files}"
