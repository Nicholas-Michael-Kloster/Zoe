"""Verification tests for Maison Zoe v2 Full Modular Human Anatomy & Haute-Couture CAD Engine."""

from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import zipfile

from couture_cad_engine import (
    CONSTITUTIONAL_INVARIANTS,
    build_all_printable_couture,
    build_architectural_split_ring,
    build_arm_dmanus5_module,
    build_cranial_cervical_module,
    build_full_human_anatomy_chassis,
    build_4d_auxetic_collar,
    build_kinetic_cuff,
    build_lower_limb_foot_module,
    build_pelvic_girdle_module,
    build_cervical_clavicle_yoke,
    build_dorsal_spinal_harness,
    build_titanium_spine_corset,
    verify_watertight_manifold,
)


def test_all_9_modular_pieces_are_watertight_positive_2_manifolds():
    builders = [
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
    ]
    for fn in builders:
        mesh, meta = fn()
        audit = verify_watertight_manifold(mesh)
        assert audit["watertight"] is True, f"{mesh.name} not watertight: {audit}"
        assert audit["oriented_positive"] is True, f"{mesh.name} negative volume: {audit}"
        assert audit["boundary_edges"] == 0
        assert audit["non_manifold_edges"] == 0
        assert audit["volume_cm3"] > 0.5
        assert "repairability" in meta
        rep = meta["repairability"]
        assert rep["score"] == "10/10"
        assert rep["swap_time_sec"] <= 90
        assert len(rep["expansion_bays"]) > 10


def test_full_human_anatomy_dimensions_and_proportionality():
    mesh, meta = build_full_human_anatomy_chassis()
    audit = verify_watertight_manifold(mesh)
    bx, by, bz = audit["bbox_mm"]
    # 1:4 Vitruvian stature (~420 mm tall -> scales 4x cleanly to 1,680 mm 1:1!)
    assert 400.0 <= bz <= 440.0
    assert 110.0 <= bx <= 160.0
    assert meta["piece_id"] == "MZ-A0-ANATOMY-FULL"


def test_1to1_anatomical_zones_fit_industrial_dmls_envelopes():
    for fn, max_dim in (
        (build_cranial_cervical_module, 260.0),
        (build_titanium_spine_corset, 320.0),
        (build_pelvic_girdle_module, 300.0),
        (build_arm_dmanus5_module, 340.0),
        (build_lower_limb_foot_module, 340.0),
        (build_dorsal_spinal_harness, 340.0),
        (build_cervical_clavicle_yoke, 360.0),
    ):
        mesh, _ = fn()
        audit = verify_watertight_manifold(mesh)
        assert max(audit["bbox_mm"]) <= max_dim, f"{mesh.name} exceeds EOS M300 plate: {audit['bbox_mm']}"


def test_export_pipeline_stl_3mf_glb_and_sha384_receipts(tmp_path: pathlib.Path):
    manifest = build_all_printable_couture(tmp_path)
    assert manifest["schema"] == "nuclide.maison_zoe_printable_couture/v2"
    assert len(manifest["pieces"]) == 11
    assert "\u2014" not in json.dumps(manifest)

    for piece in manifest["pieces"]:
        for ext in ("stl", "3mf", "obj", "scad", "glb"):
            info = piece["files"][ext]
            fp = tmp_path / info["filename"]
            assert fp.exists()
            raw = fp.read_bytes()
            assert len(raw) == info["bytes"]
            assert len(raw) < 950_000, f"{fp.name} exceeds compact web/GitHub binary ceiling"
            assert hashlib.sha384(raw).hexdigest() == info["sha384"]

        stl_raw = (tmp_path / piece["files"]["stl"]["filename"]).read_bytes()
        n_tris = struct.unpack_from("<I", stl_raw, 80)[0]
        assert n_tris == piece["audit"]["triangles"]
        assert len(stl_raw) == 84 + 50 * n_tris

        with zipfile.ZipFile(tmp_path / piece["files"]["3mf"]["filename"], "r") as zf:
            assert "3D/3dmodel.model" in zf.namelist()

        glb_raw = (tmp_path / piece["files"]["glb"]["filename"]).read_bytes()
        assert glb_raw[:4] == b"glTF"


def test_constitutional_and_modular_repairability_invariants():
    assert CONSTITUTIONAL_INVARIANTS["advisory_only"] is True
    assert CONSTITUTIONAL_INVARIANTS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_INVARIANTS["cure_claim"] is False
    assert CONSTITUTIONAL_INVARIANTS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_INVARIANTS["sentience_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["l5_agi_qualified"] is False
    assert "Torx T5" in CONSTITUTIONAL_INVARIANTS["modular_repairability_standard"]
