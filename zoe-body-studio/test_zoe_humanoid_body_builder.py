"""Verification suite for Zoe Anatomia Vitruviana 4D v4 Humanoid Body Builder."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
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
    assert CONSTITUTIONAL_INVARIANTS["wet_lab_validation_required"] is True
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
    assert manifest["version"] == "4.0.0"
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

    glb = os.path.join(str(tmp_path), "zoe_full_body_adult.glb")
    with open(glb, "rb") as fp:
        magic, ver, length = struct.unpack("<III", fp.read(12))
        assert magic == 0x46546C67 and ver == 2 and length == os.path.getsize(glb)
        jlen, jtype = struct.unpack("<II", fp.read(8))
        assert jtype == 0x4E4F534A
        gjson = json.loads(fp.read(jlen).decode("utf-8"))
        assert len(gjson["meshes"]) == 4

    stl = os.path.join(str(tmp_path), "zoe_full_body_adult.stl")
    with open(stl, "rb") as fp:
        fp.seek(80)
        (tri_count,) = struct.unpack("<I", fp.read(4))
        assert tri_count == manifest["stl_triangles"]
        assert os.path.getsize(stl) == 84 + 50 * tri_count


def test_v4_photorealistic_studio_assets_and_sha384_receipts():
    base = pathlib.Path(__file__).resolve().parent
    manifest = json.loads((base / "studio_assets" / "zoe_body_manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "4.0.0"
    assert manifest["stature_m"] == pytest.approx(1.680, abs=1e-3)
    assert manifest["total_web_triangles"] >= 100_000
    assert manifest["constitutional"]["advisory_only"] is True
    assert manifest["constitutional"]["clinical_action_authorized"] is False
    assert manifest["constitutional"]["cure_claim"] is False
    assert manifest["constitutional"]["wet_lab_validation_required"] is True
    assert manifest["constitutional"]["sentience_claimed"] is False
    assert manifest["constitutional"]["zoe_clone_claimed"] is False
    assert manifest["constitutional"]["l5_agi_qualified"] is False
    mod = manifest["modular_architecture"]
    assert mod["adhesive_free"] is True
    assert mod["edition"] == "Licensed NuClide Atelier"
    assert "T5" in mod["fasteners"] and "M3" in mod["fasteners"]
    assert set(mod["wear_cartridges"]) >= {"ceramic bearings", "braided tendons", "sensor pads"}

    for fname, rec in manifest["artifacts_sha384"].items():
        fp = base / "studio_assets" / fname
        assert fp.exists(), f"Missing studio asset: {fname}"
        raw = fp.read_bytes()
        assert len(raw) == rec["bytes"]
        assert hashlib.sha384(raw).hexdigest() == rec["sha384"]

    web = base / "web_studio"
    assets = web / "assets"
    wmeta = json.loads((assets / "zoe_anatomia_v4.json").read_text(encoding="utf-8"))
    wbin = (assets / "zoe_anatomia_v4.bin").read_bytes()
    assert wmeta["version"] == "4.0.0"
    assert wmeta["stride_floats"] == 21
    assert wmeta["hair_asset"] == "packs/hair/o4saken_long01"
    assert wmeta["hair_normal_asset"] == "packs/hair/o4saken_long01/o4saken_long01_nrm.png"
    assert manifest["hair_asset"] == wmeta["hair_asset"]
    assert manifest["hair_normal_asset"] == wmeta["hair_normal_asset"]
    assert wmeta["total_triangles"] == manifest["total_web_triangles"]
    assert f"{wmeta['total_triangles']:,}-triangle" in (base / "README.md").read_text(encoding="utf-8")
    assert len(wbin) > 5_000_000
    for key in ("neck_pivot", "head_pivot", "eye_L_pivot", "eye_R_pivot"):
        assert key in wmeta and len(wmeta[key]) == 3
    assert set(wmeta["meshes"].keys()) == {
        "body", "eyes", "teeth", "tearline", "eyebrows", "eyelashes", "hair", "gown", "skeleton", "plinth"
    }

    for tex in (
        "zoe_skin_albedo.jpg",
        "zoe_skin_normal.png",
        "zoe_skin_ao_rough.png",
        "zoe_skin_lut.png",
        "zoe_ocular_iris.png",
        "zoe_hair.png",
        "zoe_hair_nrm.png",
        "zoe_eyebrow.png",
        "zoe_eyelash.png",
        "zoe_teeth.png",
    ):
        assert (assets / tex).exists(), f"Missing v4 texture: {tex}"

    for legacy in ("zoe_anatomia_v3.bin", "zoe_anatomia_v3.json", "zoe_eye_iris.png"):
        assert not (assets / legacy).exists(), f"Legacy v3 asset still present: {legacy}"

    for fn in ("index.html", "body.css", "body.js"):
        txt = (web / fn).read_text(encoding="utf-8")
        assert "\u2014" not in txt, f"Em dash found in web_studio/{fn}"
        assert "zoe_eye_iris" not in txt and "zoe_eye.png" not in txt, f"Banned legacy zoe_eye iris reference in web_studio/{fn}"
        assert not re.search(r"\$[0-9]", txt), f"Unexpected price token in web_studio/{fn}"
        assert not re.search(r"\b(FREE|Open Edition|Atelier Archive|open_edition)\b", txt, flags=re.IGNORECASE), f"Disallowed edition/free wording in web_studio/{fn}"
        assert not re.search(r"\.(stl|3mf|obj)\b", txt, flags=re.IGNORECASE), f"Public CAD download reference in web_studio/{fn}"

    js_txt = (web / "body.js").read_text(encoding="utf-8")
    assert "window.ZoeBodyBridge" in js_txt
    for method in ("setPresenceState", "setBackdropMode", "setFocalLengthMm", "setMode", "setCameraPreset", "getState"):
        assert method in js_txt

    html = (web / "index.html").read_text(encoding="utf-8")
    assert "default-src 'self'" in html
    assert "https://" not in html and "http://" not in html
