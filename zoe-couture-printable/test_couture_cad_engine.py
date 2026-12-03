"""Verification tests for Maison Zoe v4.0 Sculptor, Smart-Glasses Lip Piercings & Translation Earrings CAD Engine."""

from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import zipfile

import numpy as np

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
    build_oris_lip_piercing_suite,
    build_pelvic_girdle_module,
    build_titanium_spine_corset,
    verify_watertight_manifold,
)

ALL_BUILDERS = [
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
    build_oris_lip_piercing_suite,
    build_auris_translation_earrings,
]


def test_all_13_sculptor_pieces_are_watertight_positive_2_manifolds():
    for fn in ALL_BUILDERS:
        mesh, meta = fn()
        audit = verify_watertight_manifold(mesh)
        assert audit["watertight"] is True, f"{mesh.name} not watertight: {audit}"
        assert audit["oriented_positive"] is True, f"{mesh.name} negative volume: {audit}"
        assert audit["boundary_edges"] == 0
        assert audit["non_manifold_edges"] == 0
        assert audit["volume_cm3"] > 0.5
        assert audit["body_triangles"] > 0
        assert audit["wearable_triangles"] > 0
        assert "paired_wearable_system" in meta
        rep = meta["repairability"]
        assert rep["score"] == "10/10"
        assert rep["swap_time_sec"] <= 90


def test_all_26_body_and_interlocking_wearable_subcomponents_are_individually_watertight():
    """Proves all 13 Body Parts and all 13 Interlocking Wearables print separately as closed 2-manifolds."""
    for fn in ALL_BUILDERS:
        mesh, _ = fn()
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

        max_dock_mm = float(np.linalg.norm(mesh.dock_vec, axis=1).max())
        assert max_dock_mm >= 8.0, f"{mesh.name} missing wearable dock displacement vector"


def test_oris_15_placements_and_auris_earrings_specs():
    mesh_lip, meta_lip = build_oris_lip_piercing_suite()
    assert meta_lip["piece_id"] == "MZ-07-ORIS-PIERCINGS"
    assert meta_lip["open_free_download"] is True
    assert len(meta_lip["supported_15_placements"]) == 15
    for expected in ("Medusa", "Jestrum", "Monroe", "Madonna", "Labret", "Vertical Labret", "Ashley",
                     "Snake Bites", "Spider Bites", "Shark Bites", "Dolphin Bites", "Angel Bites",
                     "Dahlia Bites", "Canine Bites", "Cyber Bites"):
        assert expected in meta_lip["supported_15_placements"]

    mesh_ear, meta_ear = build_auris_translation_earrings()
    assert meta_ear["piece_id"] == "MZ-08-AURIS-EARRINGS"
    assert meta_ear["open_free_download"] is True
    audit_ear = verify_watertight_manifold(mesh_ear)
    assert max(audit_ear["bbox_mm"]) <= 120.0

    plan_md = pathlib.Path(__file__).resolve().parent / "MAISON_ZOE_SMART_GLASSES_IMPLEMENTATION_PLAN.md"
    assert plan_md.exists()
    txt = plan_md.read_text(encoding="utf-8")
    assert "ASTM F136" in txt and "SPECS" in txt and "Auracast" in txt
    assert "\u2014" not in txt


def test_full_human_anatomy_dimensions_and_proportionality():
    mesh, meta = build_full_human_anatomy_chassis()
    audit = verify_watertight_manifold(mesh)
    bx, by, bz = audit["bbox_mm"]
    assert 400.0 <= bz <= 440.0
    assert 120.0 <= bx <= 180.0
    assert meta["piece_id"] == "MZ-A0-ANATOMY-FULL"


def test_1to1_anatomical_zones_fit_industrial_dmls_envelopes():
    for fn, max_dim in (
        (build_cranial_cervical_module, 265.0),
        (build_titanium_spine_corset, 340.0),
        (build_pelvic_girdle_module, 360.0),
        (build_arm_dmanus5_module, 340.0),
        (build_lower_limb_foot_module, 340.0),
        (build_dorsal_spinal_harness, 340.0),
        (build_cervical_clavicle_yoke, 400.0),
        (build_oris_lip_piercing_suite, 160.0),
        (build_auris_translation_earrings, 120.0),
    ):
        mesh, _ = fn()
        audit = verify_watertight_manifold(mesh)
        assert max(audit["bbox_mm"]) <= max_dim, f"{mesh.name} exceeds DMLS envelope: {audit['bbox_mm']}"


def test_export_pipeline_stl_multiobject_3mf_glb_and_sha384_receipts(tmp_path: pathlib.Path):
    manifest = build_all_printable_couture(tmp_path)
    assert manifest["schema"] == "nuclide.maison_zoe_printable_couture/v2"
    assert manifest["version"] == "4.0.0"
    assert len(manifest["pieces"]) == 13
    assert "\u2014" not in json.dumps(manifest)

    for piece in manifest["pieces"]:
        for ext, max_bytes in (
            ("stl", 2_000_000),
            ("3mf", 1_500_000),
            ("obj", 2_500_000),
            ("scad", 50_000),
            ("glb", 920_000),
        ):
            info = piece["files"][ext]
            fp = tmp_path / info["filename"]
            assert fp.exists()
            raw = fp.read_bytes()
            assert len(raw) == info["bytes"]
            assert len(raw) < max_bytes, f"{fp.name} ({len(raw)} B) exceeds ceiling {max_bytes}"
            assert hashlib.sha384(raw).hexdigest() == info["sha384"]

        stl_raw = (tmp_path / piece["files"]["stl"]["filename"]).read_bytes()
        n_tris = struct.unpack_from("<I", stl_raw, 80)[0]
        assert n_tris == piece["audit"]["triangles"]
        assert len(stl_raw) == 84 + 50 * n_tris

        with zipfile.ZipFile(tmp_path / piece["files"]["3mf"]["filename"], "r") as zf:
            assert "3D/3dmodel.model" in zf.namelist()
            xml_txt = zf.read("3D/3dmodel.model").decode("utf-8")
            assert 'object id="1"' in xml_txt and 'object id="2"' in xml_txt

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
