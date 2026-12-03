"""Comprehensive pytest suite (>= 20 tests) for M28 D'Manus-5 CAD & Gentleness Metrology."""

from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile

import pytest

MODULE_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

import cad_dmanus5 as cad
import gentleness_metrology as gm


@pytest.fixture(scope="module")
def suite_report() -> dict:
    """Build full CAD + RK4 gentleness metrology suite once and return sealed report."""
    return gm.run_gentleness_metrology_suite(MODULE_DIR)


@pytest.fixture(scope="module")
def cad_manifest(suite_report: dict) -> dict:
    manifest_path = MODULE_DIR / "artifacts" / "dmanus5_cad_manifest.json"
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def test_01_kinematic_16dof_five_finger_topology(cad_manifest: dict) -> None:
    kin = cad_manifest["dfam_and_hardware"]["kinematics"]
    assert kin["total_fingers"] == 5
    assert kin["thumb_dof"] == 4
    assert kin["four_fingers_dof"] == 12
    assert kin["independent_actuated_dof"] == 16
    assert kin["coupled_dip_joints"] == 4
    assert kin["total_anatomical_joints"] == 20
    assert len(kin["actuated_joint_names"]) == 16


def test_02_combined_assembly_watertight_2_manifold(cad_manifest: dict) -> None:
    audit = cad_manifest["combined_manifold_audit"]
    assert audit["watertight"] is True
    assert audit["oriented_positive"] is True
    assert audit["boundary_edges"] == 0
    assert audit["non_manifold_edges"] == 0
    assert audit["duplicate_directed_edges"] == 0
    assert audit["volume_cm3"] > 50.0
    assert audit["triangles"] > 4000


def test_03_all_22_individual_links_watertight(cad_manifest: dict) -> None:
    assert cad_manifest["per_link_count"] == 22
    assert cad_manifest["all_links_watertight"] is True
    for link_audit in cad_manifest["per_link_audits"]:
        assert link_audit["watertight"] is True, f"Link not watertight: {link_audit}"
        assert link_audit["boundary_edges"] == 0
        assert link_audit["non_manifold_edges"] == 0
        assert link_audit["duplicate_directed_edges"] == 0
        assert link_audit["oriented_positive"] is True


def test_04_dmls_ti6al4v_dfam_constraints(cad_manifest: dict) -> None:
    dfam = cad_manifest["dfam_and_hardware"]
    assert "Ti-6Al-4V" in dfam["alloy"]
    assert dfam["min_wall_mm"] >= 1.60
    assert dfam["min_wall_mm"] >= dfam["dmls_min_wall_floor_mm"] >= 0.80
    assert dfam["min_overhang_angle_deg"] >= 45.0
    assert dfam["powder_drain_port_diam_mm"] >= 2.00
    assert dfam["powder_drain_port_count"] >= 10


def test_05_h7_ceramic_bearings_and_tungsten_tendons(cad_manifest: dict) -> None:
    dfam = cad_manifest["dfam_and_hardware"]
    bores = dfam["bearing_bores_iso_h7"]
    assert "MR63ZZ" in bores and "MR52ZZ" in bores
    assert "6H7" in bores["MR63ZZ"]["iso_tolerance_class"]
    assert "5H7" in bores["MR52ZZ"]["iso_tolerance_class"]
    assert dfam["tendon_routing"]["cable_diam_mm"] == pytest.approx(0.60)
    assert dfam["tendon_routing"]["channel_diam_mm"] > dfam["tendon_routing"]["cable_diam_mm"]


def test_06_single_tool_torx_t5_modular_repairability(cad_manifest: dict) -> None:
    rep = cad_manifest["dfam_and_hardware"]["modular_repairability"]
    assert "Torx T5" in rep["standard"]
    assert "M3" in rep["standard"]
    assert rep["permanent_adhesives_count"] == 0
    assert rep["per_finger_drop_in_cartridges"] == 5
    assert 0.0 < rep["verified_finger_swap_time_sec"] < 60.0


def test_07_reskin_72_magnetometer_distribution(cad_manifest: dict) -> None:
    rs = cad_manifest["dfam_and_hardware"]["reskin_tactile_array"]
    assert rs["fingertip_sensors"] == 40
    assert rs["palm_sensors"] == 32
    assert rs["total_magnetometers"] == 72
    assert rs["total_flux_channels"] == 216


def test_08_euler_bernoulli_phalanx_safety_factor_ge_3(cad_manifest: dict) -> None:
    eb = cad_manifest["mechanics_verification"]["euler_bernoulli_phalanx"]
    assert eb["passes_sf_3"] is True
    assert eb["tube_safety_factor"] >= 3.0
    assert eb["clevis_safety_factor"] >= 3.0
    assert eb["governing_safety_factor"] >= 3.0
    assert 0.0 < eb["tip_elastic_deflection_mm"] < 1.0


def test_09_hertzian_bearing_and_tendon_safety_factors_ge_3(cad_manifest: dict) -> None:
    mv = cad_manifest["mechanics_verification"]
    hz = mv["hertzian_ceramic_bearings"]
    tn = mv["tungsten_micro_tendon"]
    assert hz["passes_sf_3"] is True
    assert hz["mr63zz"]["safety_factor"] >= 3.0
    assert hz["mr52zz"]["safety_factor"] >= 3.0
    assert hz["governing_safety_factor"] >= 3.0
    assert tn["passes_sf_3"] is True
    assert tn["safety_factor"] >= 3.0
    assert mv["all_safety_factors_ge_3"] is True


def test_10_sympy_negative_poisson_auxetic_proof(cad_manifest: dict) -> None:
    aux = cad_manifest["mechanics_verification"]["sympy_auxetic_pad_proof"]
    assert aux["symbolic_identity_exact"] is True
    assert aux["strictly_negative_nu_eff"] is True
    assert aux["nu_eff_design"] < 0.0
    assert aux["max_nu_across_band"] < 0.0
    assert aux["finite_diff_max_err"] < 1e-9
    assert aux["synclastic_gaussian_curvature_factor"] > 0.0


def test_11_exported_cad_and_robotics_files_under_800kb(cad_manifest: dict) -> None:
    expected = {
        "dmanus5_hand_16dof.stl",
        "dmanus5_hand_16dof.3mf",
        "dmanus5_hand_showroom.glb",
        "dmanus5_hand_parametric.scad",
        "dmanus5_hand_16dof.urdf",
        "dmanus5_hand_mujoco.xml",
    }
    artifacts = cad_manifest["artifacts"]
    assert set(artifacts.keys()) == expected
    for fname, meta in artifacts.items():
        fpath = MODULE_DIR / "artifacts" / fname
        assert fpath.is_file(), f"Missing artifact {fname}"
        raw = fpath.read_bytes()
        assert 0 < len(raw) < 800 * 1024, f"{fname} exceeded 800 KB ({len(raw)} bytes)"
        assert hashlib.sha384(raw).hexdigest() == meta["sha384"]


def test_12_binary_stl_and_3mf_structural_validity(cad_manifest: dict) -> None:
    stl_raw = (MODULE_DIR / "artifacts" / "dmanus5_hand_16dof.stl").read_bytes()
    tri_count = struct.unpack("<I", stl_raw[80:84])[0]
    assert tri_count == cad_manifest["combined_manifold_audit"]["triangles"]
    assert len(stl_raw) == 84 + 50 * tri_count

    tmf_path = MODULE_DIR / "artifacts" / "dmanus5_hand_16dof.3mf"
    with zipfile.ZipFile(tmf_path, "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "_rels/.rels" in names
        assert "3D/3dmodel.model" in names
        model_root = ET.fromstring(zf.read("3D/3dmodel.model"))
        assert model_root.attrib["unit"] == "millimeter"


def test_13_glb_binary_gltf2_hierarchy_validity() -> None:
    glb_raw = (MODULE_DIR / "artifacts" / "dmanus5_hand_showroom.glb").read_bytes()
    magic, version, total_len = struct.unpack("<III", glb_raw[:12])
    assert magic == 0x46546C67
    assert version == 2
    assert total_len == len(glb_raw)
    json_len, json_type = struct.unpack("<II", glb_raw[12:20])
    assert json_type == 0x4E4F534A
    gltf = json.loads(glb_raw[20 : 20 + json_len].decode("utf-8"))
    assert gltf["asset"]["version"] == "2.0"
    assert len(gltf["nodes"]) == 22
    assert len(gltf["materials"]) == 3


def test_14_urdf_and_mujoco_xml_schema_validity() -> None:
    urdf_root = ET.parse(MODULE_DIR / "artifacts" / "dmanus5_hand_16dof.urdf").getroot()
    assert urdf_root.tag == "robot"
    revolutes = [j for j in urdf_root.findall("joint") if j.attrib.get("type") == "revolute"]
    mimics = [j for j in revolutes if j.find("mimic") is not None]
    assert len(revolutes) == 20
    assert len(mimics) == 4  # 20 revolute - 4 mimic = 16 independent actuated DoFs

    mj_root = ET.parse(MODULE_DIR / "artifacts" / "dmanus5_hand_mujoco.xml").getroot()
    assert mj_root.tag == "mujoco"
    opt = mj_root.find("option")
    assert opt is not None and opt.attrib.get("integrator") == "RK4"
    assert float(opt.attrib.get("timestep", "0")) == pytest.approx(0.001)
    actuators = mj_root.find("actuator").findall("position")
    equalities = mj_root.find("equality").findall("joint")
    assert len(actuators) == 16
    assert len(equalities) == 4


def test_15_six_botanical_fruits_covered_with_rk4_1ms(suite_report: dict) -> None:
    assert suite_report["integrator"]["dt_ms"] == pytest.approx(1.0)
    assert "RK4" in suite_report["integrator"]["method"]
    expected_keys = [
        "ripe_raspberry",
        "strawberry",
        "blueberry",
        "cherry_tomato",
        "ripe_peach",
        "table_grape",
    ]
    got_keys = [f["fruit_key"] for f in suite_report["fruit_benchmarks"]]
    assert got_keys == expected_keys


@pytest.mark.parametrize(
    "fruit_key",
    ["ripe_raspberry", "strawberry", "blueberry", "cherry_tomato", "ripe_peach", "table_grape"],
)
def test_16_per_fruit_dmanus5_zero_bruise_and_superior_gentleness(suite_report: dict, fruit_key: str) -> None:
    entry = next(x for x in suite_report["fruit_benchmarks"] if x["fruit_key"] == fruit_key)
    dm = entry["dmanus5"]
    rg = entry["rigid_3finger"]
    bruise_kpa = entry["sigma_bruise_kpa"]

    # D'Manus-5 stays strictly below horticultural bruise threshold with slip-free lift on every fruit
    assert dm["bruised"] is False
    assert dm["peak_contact_pressure_kpa"] < bruise_kpa
    assert dm["coulomb_slip_margin"] > 1.05
    assert dm["slip_free"] is True
    assert 0.65 <= dm["gentleness_index_g"] <= 1.0

    # D'Manus-5 achieves larger conformal contact area, lower peak contact stress, and higher Gentleness Index G
    assert dm["contact_area_mm2"] > rg["contact_area_mm2"]
    assert dm["peak_contact_pressure_kpa"] < rg["peak_contact_pressure_kpa"]
    assert dm["gentleness_index_g"] > rg["gentleness_index_g"]


def test_17_rigid_3finger_baseline_bruises_raspberry_and_strawberry(suite_report: dict) -> None:
    by_key = {x["fruit_key"]: x for x in suite_report["fruit_benchmarks"]}
    for delicate in ("ripe_raspberry", "strawberry"):
        rg = by_key[delicate]["rigid_3finger"]
        assert rg["bruised"] is True
        assert rg["peak_contact_pressure_kpa"] > by_key[delicate]["sigma_bruise_kpa"]


def test_18_negative_control_magnetometer_fault_safe_halt(suite_report: dict) -> None:
    c1 = next(c for c in suite_report["negative_abstention_controls"] if c["control_id"] == "NEG-01-MAGNETOMETER-FAULT")
    assert c1["passed"] is True
    assert c1["abstained"] is True
    assert c1["action"] == "SAFE_OPEN_HAND_HALT"
    assert c1["detection_latency_ms"] <= 2.0
    assert c1["peak_contact_pressure_kpa"] < c1["sigma_bruise_kpa"]
    assert c1["final_finger_pos_mm"] < 0.0


def test_19_negative_control_slip_instability_abstain(suite_report: dict) -> None:
    c2 = next(c for c in suite_report["negative_abstention_controls"] if c["control_id"] == "NEG-02-SLIP-INSTABILITY-ABSTAIN")
    assert c2["passed"] is True
    assert c2["abstained"] is True
    assert c2["action"] == "CONTROLLED_RELEASE_REGRASP_ABSTAIN"
    assert c2["peak_contact_pressure_kpa"] < c2["sigma_bruise_kpa"]


def test_20_negative_control_rigid_crush_overload_torque_abort(suite_report: dict) -> None:
    c3 = next(c for c in suite_report["negative_abstention_controls"] if c["control_id"] == "NEG-03-RIGID-CRUSH-OVERLOAD-ABORT")
    assert c3["passed"] is True
    assert c3["abstained"] is True
    assert c3["action"] == "TORQUE_LIMIT_ABORT"
    assert c3["peak_tendon_tension_n"] < c3["tendon_operating_ceiling_n"]
    assert c3["preserved_tendon_safety_factor"] >= 3.0


def test_21_sha384_seals_on_cad_manifest_and_evidence_report(cad_manifest: dict, suite_report: dict) -> None:
    cad_copy = {k: v for k, v in cad_manifest.items() if k != "manifest_sha384"}
    cad_canon = json.dumps(cad_copy, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha384(cad_canon).hexdigest() == cad_manifest["manifest_sha384"]

    rep_copy = {k: v for k, v in suite_report.items() if k != "report_sha384"}
    rep_canon = json.dumps(rep_copy, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha384(rep_canon).hexdigest() == suite_report["report_sha384"]


def test_22_svg_telemetry_plate_zero_cdn_and_valid_xml(suite_report: dict) -> None:
    svg_path = MODULE_DIR / "evidence" / "dmanus5_gentleness_matrix.svg"
    assert svg_path.is_file()
    raw = svg_path.read_bytes()
    assert len(raw) < 800 * 1024
    assert hashlib.sha384(raw).hexdigest() == suite_report["svg_plate"]["sha384"]
    text = raw.decode("utf-8")
    assert "https://" not in text and "http://cdn" not in text
    root = ET.fromstring(text)
    assert root.tag.endswith("svg")


def test_23_zero_em_dashes_across_all_source_and_evidence_files() -> None:
    text_exts = {".py", ".md", ".json", ".svg", ".scad", ".urdf", ".xml"}
    checked = 0
    for fp in MODULE_DIR.rglob("*"):
        if fp.is_file() and fp.suffix in text_exts and "__pycache__" not in fp.parts and ".pytest_cache" not in fp.parts:
            content = fp.read_text(encoding="utf-8")
            assert "\u2014" not in content, f"Found U+2014 em dash in {fp}"
            checked += 1
    assert checked >= 8


def test_24_constitutional_invariants_enforced(cad_manifest: dict, suite_report: dict) -> None:
    expected_flags = {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
    }
    assert cad_manifest["constitutional"] == expected_flags
    assert suite_report["constitutional"] == expected_flags
