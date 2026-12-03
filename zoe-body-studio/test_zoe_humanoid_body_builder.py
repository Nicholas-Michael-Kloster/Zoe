"""Verification suite for Zoe Anatomia Vitruviana 4D Humanoid Body Builder."""

from __future__ import annotations

import json
import os
import struct

import numpy as np
import pytest

from zoe_humanoid_body_builder import (
    ADULT_STATURE_M,
    CONSTITUTIONAL_INVARIANTS,
    build_all,
    build_zoe_body_layers,
    muscle_volume_conserving_radius,
)


def test_constitutional_invariants():
    assert CONSTITUTIONAL_INVARIANTS["advisory_only"] is True
    assert CONSTITUTIONAL_INVARIANTS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_INVARIANTS["cure_claim"] is False
    assert CONSTITUTIONAL_INVARIANTS["sentience_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["l5_agi_qualified"] is False


def test_vitruvian_8_head_stature_and_4d_growth_monotonicity():
    seed_layers, seed_sum = build_zoe_body_layers(growth_t=0.0)
    mid_layers, mid_sum = build_zoe_body_layers(growth_t=0.5)
    adult_layers, adult_sum = build_zoe_body_layers(growth_t=1.0)

    assert seed_sum["stature_m"] == pytest.approx(ADULT_STATURE_M * 0.25, abs=1e-3)
    assert seed_sum["stature_m"] < mid_sum["stature_m"] < adult_sum["stature_m"]
    assert adult_sum["stature_m"] == pytest.approx(ADULT_STATURE_M, abs=1e-3)
    assert adult_sum["vitruvian_head_ratio"] == pytest.approx(8.0, abs=1e-3)
    assert adult_sum["mni152_cranial_mm"] == [136.0, 145.0, 170.0]
    assert len(adult_layers) == 4


def test_muscle_volume_conservation_exact_invariant():
    r0, l0 = 0.025, 0.290
    for frac in (0.72, 0.85, 1.0, 1.15, 1.28):
        l_act = l0 * frac
        r_act = muscle_volume_conserving_radius(r0, l0, l_act)
        vol_ratio = (r_act ** 2 * l_act) / (r0 ** 2 * l0)
        assert vol_ratio == pytest.approx(1.0, abs=1e-6)


def test_all_four_layers_finite_valid_indices_and_positive_surface_area():
    layers, summary = build_zoe_body_layers(growth_t=1.0, arm_flex_deg=45.0)
    assert summary["biceps_volume_ratio"] == pytest.approx(1.0, abs=1e-4)
    for layer in layers:
        assert np.isfinite(layer.vertices).all()
        assert np.isfinite(layer.normals).all()
        assert layer.faces.min() >= 0
        assert layer.faces.max() < layer.vertices.shape[0]
        v0 = layer.vertices[layer.faces[:, 0]]
        v1 = layer.vertices[layer.faces[:, 1]]
        v2 = layer.vertices[layer.faces[:, 2]]
        area = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=-1).sum()
        assert area > 0.05, f"Layer {layer.name} area unexpectedly tiny: {area}"


def test_full_export_glb_stl_obj_blender_and_studio_plate(tmp_path):
    manifest = build_all(str(tmp_path))
    arts = manifest["artifacts_sha384"]
    for fname, min_b in (
        ("zoe_full_body_adult.glb", 10_000),
        ("zoe_full_body_adult.stl", 10_000),
        ("zoe_full_body_layers.obj", 10_000),
        ("zoe_full_body_layers.mtl", 150),
        ("zoe_blender_atelier_import.py", 500),
        ("zoe_vitruvian_anatomy_plate.png", 10_000),
    ):
        assert fname in arts
        assert arts[fname]["bytes"] > min_b
        assert len(arts[fname]["sha384"]) == 96

    # Verify binary glTF 2.0 header magic & valid JSON chunk
    glb = os.path.join(str(tmp_path), "zoe_full_body_adult.glb")
    with open(glb, "rb") as fp:
        magic, ver, length = struct.unpack("<III", fp.read(12))
        assert magic == 0x46546C67 and ver == 2 and length == os.path.getsize(glb)
        jlen, jtype = struct.unpack("<II", fp.read(8))
        assert jtype == 0x4E4F534A
        gjson = json.loads(fp.read(jlen).decode("utf-8"))
        assert len(gjson["meshes"]) == 4

    # Verify binary STL triangle count matches exact byte length
    stl = os.path.join(str(tmp_path), "zoe_full_body_adult.stl")
    with open(stl, "rb") as fp:
        fp.seek(80)
        (tri_count,) = struct.unpack("<I", fp.read(4))
        assert tri_count == manifest["stl_triangles"]
        assert os.path.getsize(stl) == 84 + 50 * tri_count


def test_v3_photorealistic_studio_assets_and_sha384_receipts():
    import hashlib
    import pathlib

    base = pathlib.Path(__file__).resolve().parent
    manifest = json.loads((base / "studio_assets" / "zoe_body_manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "3.0.0"
    assert manifest["stature_m"] == pytest.approx(1.680, abs=1e-3)
    assert manifest["total_web_triangles"] >= 60_000
    assert manifest["constitutional"]["advisory_only"] is True
    assert manifest["constitutional"]["clinical_action_authorized"] is False
    assert manifest["constitutional"]["sentience_claimed"] is False

    for fname, rec in manifest["artifacts_sha384"].items():
        fp = base / "studio_assets" / fname
        assert fp.exists(), f"Missing studio asset: {fname}"
        raw = fp.read_bytes()
        assert len(raw) == rec["bytes"]
        assert hashlib.sha384(raw).hexdigest() == rec["sha384"]

    # Verify zero-CDN strict-CSP web studio bundle integrity & zero em dashes
    web = base / "web_studio"
    wmeta = json.loads((web / "assets" / "zoe_anatomia_v3.json").read_text(encoding="utf-8"))
    wbin = (web / "assets" / "zoe_anatomia_v3.bin").read_bytes()
    assert len(wbin) > 2_000_000
    assert set(wmeta["meshes"].keys()) >= {"body", "eyes", "eyebrows", "eyelashes", "hair", "gown", "skeleton", "plinth"}
    for fn in ("index.html", "body.css", "body.js"):
        txt = (web / fn).read_text(encoding="utf-8")
        assert "\u2014" not in txt, f"Em dash found in web_studio/{fn}"
    html = (web / "index.html").read_text(encoding="utf-8")
    assert "default-src 'self'" in html
    assert "https://" not in html and "http://" not in html
