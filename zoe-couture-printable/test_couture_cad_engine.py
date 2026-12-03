"""Manifold printability, DMLS DfAM, and SHA-384 receipt verification for Maison Zoe Printable Couture."""

from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import zipfile

import pytest

from couture_cad_engine import (
    CONSTITUTIONAL_INVARIANTS,
    build_4d_auxetic_collar,
    build_all_printable_couture,
    build_architectural_split_ring,
    build_kinetic_cuff,
    build_titanium_spine_corset,
    verify_watertight_manifold,
)


def test_constitutional_and_free_open_access_invariants():
    assert CONSTITUTIONAL_INVARIANTS["advisory_only"] is True
    assert CONSTITUTIONAL_INVARIANTS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_INVARIANTS["cure_claim"] is False
    assert CONSTITUTIONAL_INVARIANTS["sentience_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["free_open_access"] is True
    assert CONSTITUTIONAL_INVARIANTS["allocation_policy"] == "first_come_first_served"


@pytest.mark.parametrize(
    "builder,max_dim_mm",
    [
        (build_titanium_spine_corset, 340.0),
        (build_4d_auxetic_collar, 200.0),
        (build_kinetic_cuff, 90.0),
        (build_architectural_split_ring, 30.0),
    ],
)
def test_every_wearable_piece_is_watertight_2manifold_and_fits_industrial_dmls_plate(builder, max_dim_mm):
    mesh, meta = builder()
    audit = verify_watertight_manifold(mesh)
    assert audit["watertight"] is True
    assert audit["oriented_positive"] is True
    assert audit["boundary_edges"] == 0
    assert audit["non_manifold_edges"] == 0
    assert audit["volume_cm3"] > 0.5
    assert max(audit["bbox_mm"]) <= max_dim_mm
    assert meta["min_wall_mm"] >= 1.5


def test_full_stl_3mf_glb_export_and_sha384_seals(tmp_path):
    manifest = build_all_printable_couture(tmp_path)
    assert len(manifest["pieces"]) == 4
    for p in manifest["pieces"]:
        for ext in ("stl", "3mf", "glb"):
            rec = p["files"][ext]
            fp = pathlib.Path(tmp_path) / rec["filename"]
            assert fp.exists()
            raw = fp.read_bytes()
            assert len(raw) == rec["bytes"]
            assert hashlib.sha384(raw).hexdigest() == rec["sha384"]
            if ext == "stl":
                (tri_cnt,) = struct.unpack("<I", raw[80:84])
                assert tri_cnt == p["audit"]["triangles"]
                assert len(raw) == 84 + 50 * tri_cnt
            elif ext == "3mf":
                with zipfile.ZipFile(fp, "r") as zf:
                    assert "3D/3dmodel.model" in zf.namelist()
            elif ext == "glb":
                magic, ver, length = struct.unpack("<III", raw[:12])
                assert magic == 0x46546C67 and ver == 2 and length == len(raw)
