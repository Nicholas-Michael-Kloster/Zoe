"""Comprehensive Verification Suite for Maison Zoe Carbon v5.0.0 CAD, ISO 10303-21 STEP, FEA & C99 Firmware."""

from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import subprocess
import zipfile

import numpy as np

from carbon_v5_assemblies import (
    build_bazuband_semg_cuff,
    build_bench_fixtures_lip_rig,
    build_dhm01_haath_phool_hub,
    build_mz09_ocular_prosthesis,
    build_prl01_dual_track_perioral_suite,
    build_smart_glasses_bridge_pod,
    build_ucc01_and_4d_cuffs_kit,
)
from couture_cad_engine import (
    CONSTITUTIONAL_INVARIANTS,
    SolidMesh,
    build_4d_auxetic_collar,
    build_all_printable_couture,
    build_architectural_split_ring,
    build_arm_dmanus5_module,
    build_auris_translation_earrings,
    build_cervical_clavicle_yoke,
    build_cranial_cervical_module,
    build_dorsal_spinal_harness,
    build_full_human_anatomy_chassis,
    build_kinetic_cuff,
    build_lower_limb_foot_module,
    build_pelvic_girdle_module,
    build_titanium_spine_corset,
    verify_watertight_manifold,
)
from couture_engineering_suite import build_all_engineering_deliverables

ENGINE_DIR = pathlib.Path(__file__).resolve().parent

ALL_19_BUILDERS = [
    build_full_human_anatomy_chassis,
    build_cranial_cervical_module,
    build_titanium_spine_corset,
    build_pelvic_girdle_module,
    build_arm_dmanus5_module,
    build_lower_limb_foot_module,
    build_4d_auxetic_collar,
    build_kinetic_cuff,
    build_architectural_split_ring,
    build_dorsal_spinal_harness,
    build_cervical_clavicle_yoke,
    build_prl01_dual_track_perioral_suite,
    build_auris_translation_earrings,
    build_ucc01_and_4d_cuffs_kit,
    build_smart_glasses_bridge_pod,
    build_bench_fixtures_lip_rig,
    build_dhm01_haath_phool_hub,
    build_bazuband_semg_cuff,
    build_mz09_ocular_prosthesis,
]


def test_all_19_carbon_assemblies_and_38_submanifolds_are_watertight():
    seen_ids = set()
    for fn in ALL_19_BUILDERS:
        mesh, meta = fn()
        seen_ids.add(meta["piece_id"])
        audit = verify_watertight_manifold(mesh)
        assert audit["watertight"] is True, f"{mesh.name} not watertight: {audit}"
        assert audit["oriented_positive"] is True, f"{mesh.name} negative volume: {audit}"
        assert audit["boundary_edges"] == 0
        assert audit["non_manifold_edges"] == 0
        assert audit["body_triangles"] > 0
        assert audit["wearable_triangles"] > 0
        assert meta.get("open_free_download", True) is True

        # Preserve pinned flagship triangle counts on MZ-01 & MZ-A4
        if meta["piece_id"] == "MZ-01-CORSET":
            assert audit["triangles"] == 27480
        elif meta["piece_id"] == "MZ-A4-ARM-HAND":
            assert audit["triangles"] == 28142

        # Verify independent Body (Object 1) & Wearable (Object 2) closed 2-manifolds
        assert mesh.roles is not None and mesh.dock_vec is not None
        tri_role = mesh.roles[mesh.faces].mean(axis=1)
        for label, mask in (("body", tri_role < 0.25), ("wearable", tri_role >= 0.25)):
            sub_f = mesh.faces[mask]
            assert len(sub_f) > 0, f"{mesh.name} missing {label} submesh"
            used = np.unique(sub_f)
            remap = np.zeros(len(mesh.vertices), dtype=np.uint32)
            remap[used] = np.arange(len(used), dtype=np.uint32)
            sub_mesh = SolidMesh(
                name=f"{mesh.name}_{label}",
                vertices=mesh.vertices[used],
                faces=remap[sub_f],
            )
            sub_audit = verify_watertight_manifold(sub_mesh)
            assert sub_audit["watertight"] is True, f"{sub_mesh.name} not watertight: {sub_audit}"
            assert sub_audit["oriented_positive"] is True, f"{sub_mesh.name} negative volume: {sub_audit}"

        assert float(np.linalg.norm(mesh.dock_vec, axis=1).max()) >= 8.0

    assert len(seen_ids) == 19
    for req_id in (
        "MZ-01-CORSET",
        "MZ-A4-ARM-HAND",
        "MZ-05-SPINAL-HARNESS",
        "PRL-01-PERIORAL-SUITE",
        "MZ-08-AURIS-EARRINGS",
        "UCC-01-DUAL-TRACK-KIT",
        "GLASS-POD-01",
        "JIG-MAG-RIG-LIP-01",
        "DHM-01-HAATH-PHOOL",
        "MZ-03B-BAZUBAND",
        "MZ-09-OCULAR-PROSTHESIS",
    ):
        assert req_id in seen_ids


def test_strictly_extra_oral_perioral_and_mz09_ocular_metadata():
    _, meta_prl = build_prl01_dual_track_perioral_suite()
    assert "extra-oral" in meta_prl["paired_wearable_system"].lower()
    assert "Zero Intraoral Hardware" in meta_prl["repairability"]["single_tool"]
    assert meta_prl["track_a_mass_g"] == 0.41
    assert meta_prl["track_b_mass_g"] == 0.58
    assert meta_prl["z_offset_pierced_mm"] == 0.85
    assert meta_prl["z_offset_cuff_mm"] == 1.45
    assert len(meta_prl["supported_15_placements"]) == 15

    _, meta_ucc = build_ucc01_and_4d_cuffs_kit()
    assert set(meta_ucc["sizing_matrix_mm"].keys()) == {"CUFF-S", "CUFF-M", "CUFF-L"}
    assert "22 C" in meta_ucc["paired_wearable_system"] and "35 C" in meta_ucc["paired_wearable_system"]

    _, meta_ocu = build_mz09_ocular_prosthesis()
    assert "OCU-CORE-MRI" in meta_ocu["core_variants"]
    assert "OCU-CORE-MAG" in meta_ocu["core_variants"]
    assert "REMOVE PRIOR TO MRI" in meta_ocu["core_variants"]["OCU-CORE-MAG"]


def test_step_ap214_3mf_stl_scad_obj_glb_114_file_export(tmp_path: pathlib.Path):
    manifest = build_all_printable_couture(tmp_path)
    assert manifest["schema"] == "nuclide.maison_zoe_printable_couture/v3"
    assert manifest["version"] == "5.0.0"
    assert len(manifest["pieces"]) == 19
    assert "\u2014" not in json.dumps(manifest, ensure_ascii=False)

    for piece in manifest["pieces"]:
        for ext, max_bytes in (
            ("step", 2_500_000),
            ("stl", 2_000_000),
            ("3mf", 1_500_000),
            ("obj", 2_500_000),
            ("scad", 60_000),
            ("glb", 950_000),
        ):
            info = piece["files"][ext]
            fp = tmp_path / info["filename"]
            assert fp.exists(), f"Missing {fp.name}"
            raw = fp.read_bytes()
            assert len(raw) == info["bytes"]
            assert len(raw) < max_bytes, f"{fp.name} ({len(raw)} B) exceeds {max_bytes}"
            assert hashlib.sha384(raw).hexdigest() == info["sha384"]

        step_txt = (tmp_path / piece["files"]["step"]["filename"]).read_text(encoding="utf-8")
        assert step_txt.startswith("ISO-10303-21;")
        assert "AUTOMOTIVE_DESIGN" in step_txt
        assert "CLOSED_SHELL" in step_txt and "FACETED_BREP" in step_txt
        assert step_txt.strip().endswith("END-ISO-10303-21;")
        assert "\u2014" not in step_txt

        stl_raw = (tmp_path / piece["files"]["stl"]["filename"]).read_bytes()
        n_tris = struct.unpack_from("<I", stl_raw, 80)[0]
        assert n_tris == piece["audit"]["triangles"]
        assert len(stl_raw) == 84 + 50 * n_tris

        with zipfile.ZipFile(tmp_path / piece["files"]["3mf"]["filename"], "r") as zf:
            xml_txt = zf.read("3D/3dmodel.model").decode("utf-8")
            assert 'object id="1"' in xml_txt and 'object id="2"' in xml_txt

        assert (tmp_path / piece["files"]["glb"]["filename"]).read_bytes()[:4] == b"glTF"


def test_fea_physics_kicad_bom_4d_process_and_decortique_svgs(tmp_path: pathlib.Path):
    report = build_all_engineering_deliverables(tmp_path)
    assert report["em"]["snr_at_100mm_db"] > 25.0
    assert report["em"]["ekf_400hz_rms_pierced_mm"] <= 0.40
    assert report["em"]["ekf_400hz_rms_cuff_mm"] <= 0.40
    assert report["em"]["tracking_pass_le_0p4mm"] is True

    assert report["thermal"]["rim_steady_temp_c"] < 38.0
    assert 50.0 <= report["thermal"]["mae_haptic_deflection_um"] <= 150.0
    assert report["thermal"]["smp_95pct_recovery_sec"] < 15.0
    for cuff in report["thermal"]["cuff_sizing_fea"]:
        assert 1.40 <= cuff["clamping_pressure_kpa"] < 2.50
        assert cuff["wet_shear_retention_n"] > 0.90

    assert report["ocular"]["mz09_full_mass_g"] < 2.10
    assert report["ocular"]["ocu_core_mri_3t_ferro_torque_nm"] == 0.0
    assert report["ocular"]["ocu_core_mri_conditional_safe"] is True

    for fname in (
        "decortique_ucc01_perioral_xray.svg",
        "decortique_mz09_ocular_xray.svg",
        "decortique_dmanus5_haath_phool_xray.svg",
        "decortique_mz01_mz05_spinal_xray.svg",
        "electronics_flex_pcb_schematic.svg",
        "glass_pod_01.kicad_sch",
        "ELECTRONICS_BOM_AND_SCHEMATICS.csv",
        "ELECTRONICS_BOM_AND_SCHEMATICS.md",
        "4D_PRINTING_AND_BIOMATERIALS_PROCESS_SHEET.md",
    ):
        p = tmp_path / fname
        assert p.exists()
        txt = p.read_text(encoding="utf-8")
        assert len(txt) > 300
        assert "\u2014" not in txt
        if fname.endswith(".svg"):
            assert "#F5F5F5" in txt


def test_c99_bridge_firmware_compiles_werror_and_passes_gatt_ekf_and_stutter_gates(tmp_path: pathlib.Path):
    fw_dir = ENGINE_DIR / "firmware"
    harness_c = tmp_path / "test_fw_harness.c"
    harness_bin = tmp_path / "test_fw_harness"
    harness_c.write_text(
        r"""
#include "maison_zoe_bridge_fw.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

int main(void) {
    mz_bridge_ctx_t ctx;
    mz_bridge_init(&ctx);

    /* 1. Verify GATT 0x04 mount offset & +12% Track B cuff PWM scaling */
    assert(fabsf(mz_node_normal_offset_mm(MZ_MOUNT_PIERCED_TI_TOP) - (-0.85f)) < 1e-5f);
    assert(fabsf(mz_node_normal_offset_mm(MZ_MOUNT_CUFF_4D_SMP) - (-1.45f)) < 1e-5f);
    assert(fabsf(mz_node_pwm_scale(MZ_MOUNT_PIERCED_TI_TOP) - 1.00f) < 1e-5f);
    assert(fabsf(mz_node_pwm_scale(MZ_MOUNT_CUFF_4D_SMP) - 1.12f) < 1e-5f);
    assert(mz_gatt_write_mount_cfg(&ctx, 1U, MZ_MOUNT_CUFF_4D_SMP) == 0);
    assert(mz_gatt_write_mount_cfg(&ctx, 9U, MZ_MOUNT_CUFF_4D_SMP) < 0);

    /* 2. Simulate closed-lip isometric stutter block (> 140 ticks = 350 ms @ 400 Hz) */
    ctx.nodes[0].pos_mm.z_mm = -62.4f;
    ctx.nodes[1].pos_mm.z_mm = -63.4f;
    float ref_earth[3] = {22.0e-6f, -5.0e-6f, 41.0e-6f};
    float meas[MZ_NUM_TMR_SENSORS][3];
    for (uint8_t s = 0; s < MZ_NUM_TMR_SENSORS; ++s) {
        meas[s][0] = ref_earth[0];
        meas[s][1] = ref_earth[1];
        meas[s][2] = ref_earth[2];
        for (uint8_t n = 0; n < MZ_NUM_PERIORAL_NODES; ++n) {
            float bn[3];
            mz_biot_savart_dipole_T(ctx.tmr_pos_mm[s], ctx.nodes[n].pos_mm, ctx.nodes[n].dipole_am2, bn);
            meas[s][0] += bn[0];
            meas[s][1] += bn[1];
            meas[s][2] += bn[2];
        }
    }

    mz_speech_event_t ev = MZ_EVENT_NONE;
    uint8_t saw_plosive = 0U;
    uint8_t saw_stutter = 0U;
    for (int k = 0; k < 145; ++k) {
        ev = mz_bridge_step_400hz(&ctx, meas, ref_earth);
        if (ev & MZ_EVENT_BILABIAL_PLOSIVE) saw_plosive = 1U;
        if (ev & MZ_EVENT_STUTTER_LOCK_BLOCK) saw_stutter = 1U;
    }
    assert(saw_plosive == 1U);
    assert(saw_stutter == 1U);
    assert(ctx.coil_cmd.pwm_freq_hz == 150U);
    /* Track B (0x02) on node 1 scales 50% base duty by 1.12 -> 56% */
    assert(ctx.coil_cmd.pwm_duty_pct == 56U);

    /* 3. Open lips then close again within <400 ms -> silent double-lip-press event */
    ctx.nodes[0].pos_mm.z_mm = -58.0f;
    ctx.nodes[1].pos_mm.z_mm = -68.0f;
    for (uint8_t s = 0; s < MZ_NUM_TMR_SENSORS; ++s) {
        meas[s][0] = ref_earth[0]; meas[s][1] = ref_earth[1]; meas[s][2] = ref_earth[2];
        for (uint8_t n = 0; n < MZ_NUM_PERIORAL_NODES; ++n) {
            float bn[3];
            mz_biot_savart_dipole_T(ctx.tmr_pos_mm[s], ctx.nodes[n].pos_mm, ctx.nodes[n].dipole_am2, bn);
            meas[s][0] += bn[0]; meas[s][1] += bn[1]; meas[s][2] += bn[2];
        }
    }
    (void)mz_bridge_step_400hz(&ctx, meas, ref_earth);

    ctx.nodes[0].pos_mm.z_mm = -62.4f;
    ctx.nodes[1].pos_mm.z_mm = -63.4f;
    for (uint8_t s = 0; s < MZ_NUM_TMR_SENSORS; ++s) {
        meas[s][0] = ref_earth[0]; meas[s][1] = ref_earth[1]; meas[s][2] = ref_earth[2];
        for (uint8_t n = 0; n < MZ_NUM_PERIORAL_NODES; ++n) {
            float bn[3];
            mz_biot_savart_dipole_T(ctx.tmr_pos_mm[s], ctx.nodes[n].pos_mm, ctx.nodes[n].dipole_am2, bn);
            meas[s][0] += bn[0]; meas[s][1] += bn[1]; meas[s][2] += bn[2];
        }
    }
    uint8_t saw_dbl = 0U;
    for (int k = 0; k < 6; ++k) {
        ev = mz_bridge_step_400hz(&ctx, meas, ref_earth);
        if (ev & MZ_EVENT_DOUBLE_LIP_PRESS) saw_dbl = 1U;
    }
    assert(saw_dbl == 1U);

    /* 4. Verify 20-byte BLE 5.4 GATT frame + CRC-16-CCITT */
    uint8_t pkt[20];
    size_t n_pkt = mz_pack_gatt_telemetry_frame(&ctx, ev, pkt);
    assert(n_pkt == 20U);
    assert(pkt[0] == 0xA5U);
    uint16_t rx_crc = (uint16_t)(((uint16_t)pkt[18] << 8U) | pkt[19]);
    assert(rx_crc == mz_crc16_ccitt(pkt, 18U));
    printf("C99_FW_OK crc=0x%04X\n", rx_crc);
    return 0;
}
""",
        encoding="utf-8",
    )

    subprocess.run(
        [
            "gcc",
            "-std=c99",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            f"-I{fw_dir}",
            str(fw_dir / "maison_zoe_bridge_fw.c"),
            str(harness_c),
            "-lm",
            "-o",
            str(harness_bin),
        ],
        check=True,
    )
    res = subprocess.run([str(harness_bin)], check=True, capture_output=True, text=True)
    assert "C99_FW_OK" in res.stdout


def test_constitutional_and_no_em_dash_invariants():
    assert CONSTITUTIONAL_INVARIANTS["advisory_only"] is True
    assert CONSTITUTIONAL_INVARIANTS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_INVARIANTS["cure_claim"] is False
    assert CONSTITUTIONAL_INVARIANTS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_INVARIANTS["sentience_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["l5_agi_qualified"] is False

    for p in (
        ENGINE_DIR / "README.md",
        ENGINE_DIR / "MAISON_ZOE_SMART_GLASSES_IMPLEMENTATION_PLAN.md",
        ENGINE_DIR / "firmware" / "maison_zoe_bridge_fw.h",
        ENGINE_DIR / "firmware" / "maison_zoe_bridge_fw.c",
    ):
        assert "\u2014" not in p.read_text(encoding="utf-8"), f"Em dash found in {p.name}"
